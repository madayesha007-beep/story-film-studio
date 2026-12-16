"""Frame compositor + parallel encoder.

Every frame is a pure function of (plan, t), so chunks render independently in worker
processes and are joined with ffmpeg's concat demuxer without re-encoding."""

from __future__ import annotations

import json
import math
import os
import subprocess
import time
from multiprocessing import get_context
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import cards, draw, rig, weather
from .common import BG, FPS, GROUND, FilmError, clamp, default_workers, ease_io, ffmpeg_bin, font, proc_kwargs
from .scene import TRAIN_LEN, SceneRT
from .sets import SETS, prerender

FADE = 0.42  # fade to/from black around cards
XFADE = 0.7  # scene-to-scene crossfade
MAX_ZOOM = 1.26


class Renderer:
    def __init__(self, plan: dict, W: int, H: int, vertical: bool = False):
        self.plan, self.W, self.H, self.vertical = plan, W, H, vertical
        self.orientation = "vertical" if vertical else "landscape"
        self.base = W / 960.0 if vertical else W / 1920.0
        self.color = tuple(plan["color"])
        c2 = plan.get("color2")
        self.ink = (self.color, tuple(c2)) if c2 else self.color  # glow / heart items / key words
        self.lang = plan["language"]
        self.segs = plan["segments"]
        self.starts = [s["t0"] for s in self.segs]
        self.rts = {}
        self.vig = self._vignette()
        self.black = Image.new("RGB", (W, H), BG)
        self._vcx = {}
        self.xfade = float(plan.get("xfade", XFADE))
        self.cap_style = plan.get("captions_style") or {"position": "bottom", "mode": "sentence"}

    # ------------------------------------------------------------ helpers
    def _vignette(self):
        W, H = self.W, self.H
        ys = np.linspace(-1, 1, H)[:, None]
        xs = np.linspace(-1, 1, W)[None, :]
        r = np.sqrt((xs * (W / max(W, H))) ** 2 + (ys * (H / max(W, H))) ** 2) / 0.92
        v = 1 - 0.62 * np.clip(r, 0, 1.4) ** 2.2
        return Image.fromarray((np.clip(v, 0.2, 1) * 255).astype(np.uint8))

    def seg_at(self, t):
        import bisect

        i = max(0, bisect.bisect_right(self.starts, t) - 1)
        return i, self.segs[i]

    def rt(self, seg):
        sid = seg["scene"]["id"]
        if sid not in self.rts:
            if len(self.rts) > 6:
                self.rts.clear()
            self.rts[sid] = SceneRT(seg["scene"])
        return self.rts[sid]

    def px(self, frac):
        return int(round(self.H * frac)) if not self.vertical else int(round(self.W * frac * 1.25))

    # ------------------------------------------------------------ frame
    def frame(self, t: float) -> Image.Image:
        i, seg = self.seg_at(t)
        if seg["kind"] == "scene":
            img = self.scene_img(seg, t)
            # crossfade with neighbour scene / fade to black near cards
            prev = self.segs[i - 1] if i > 0 else None
            nxt = self.segs[i + 1] if i + 1 < len(self.segs) else None
            dt0, dt1 = t - seg["t0"], seg["t1"] - t
            XF = self.xfade
            if nxt is not None and dt1 < XF / 2 and nxt["kind"] == "scene" and nxt["scene"]["transition"] == "fade":
                u = 0.5 - dt1 / XF
                img = Image.blend(img, self.scene_img(nxt, t), ease_io(u))
            elif prev is not None and dt0 < XF / 2 and prev["kind"] == "scene" and seg["scene"]["transition"] == "fade":
                u = 0.5 + dt0 / XF
                img = Image.blend(self.scene_img(prev, t), img, ease_io(u))
            k = 1.0
            if prev is None or prev["kind"] == "card":
                k = min(k, ease_io(dt0 / FADE))
            if nxt is None or nxt["kind"] == "card":
                k = min(k, ease_io(dt1 / FADE))
            if k < 1:
                img = Image.blend(self.black, img, k)
        else:
            img = self.card_img(seg, t)
        img = Image.composite(img, self.black, self.vig)
        self.captions(img, t)
        self.watermark(img)
        return img

    # ------------------------------------------------------------ scenes
    def cam_for(self, rt, seg, t):
        zoom, cx, cy = rt.camera(t)
        sx, sy = rt.shake(t)
        if self.vertical:
            cx = self._vertical_cx(rt, seg, t) + (cx - 960.0) * 0.5
            return draw.Cam.look(self.W, self.H, self.base, zoom, cx + sx, GROUND + sy, cy_screen=0.66)
        return draw.Cam.look(self.W, self.H, self.base, zoom, cx + sx, cy + sy, 0.5)

    def _vertical_cx(self, rt, seg, t):
        sid = seg["scene"]["id"]
        if sid not in self._vcx:
            t0, t1 = seg["t0"], seg["t1"]
            ts = np.arange(t0 - 1, t1 + 1, 0.25)
            xs = []
            for tt in ts:
                vals = [rt.actor_x(a, tt) for aid, a, op in rt.visible_actors(tt) if op > 0.3 and -100 < rt.actor_x(a, tt) < 2020]
                xs.append(float(np.mean(vals)) if vals else (xs[-1] if xs else 960.0))
            xs = np.array(xs)
            k = np.exp(-0.5 * (np.arange(-12, 13) / 4.0) ** 2)
            k /= k.sum()
            sm = np.convolve(np.pad(xs, 12, mode="edge"), k, mode="valid")
            self._vcx[sid] = (ts, np.clip(sm, 480, 1440))
        ts, sm = self._vcx[sid]
        return float(np.interp(t, ts, sm))

    def scene_img(self, seg, t):
        sc = seg["scene"]
        rt = self.rt(seg)
        cam = self.cam_for(rt, seg, t)
        r = round(self.base * MAX_ZOOM, 4)
        bg = prerender(sc["set"], sc["light"], self.orientation, r)
        from .sets import REGIONS

        rx0, ry0 = REGIONS[self.orientation][:2]
        a = r / cam.s
        img = bg.transform(
            (self.W, self.H),
            Image.AFFINE,
            (a, 0, (-cam.ox / cam.s - rx0) * r, 0, a, (-cam.oy / cam.s - ry0) * r),
            resample=Image.BILINEAR,
            fillcolor=BG,
        )
        sd = SETS[sc["set"]]
        self.features(img, rt, sc, cam, t, sd)
        progress = clamp((t - seg["t0"]) / max(1e-3, seg["t1"] - seg["t0"]))
        if sc["weather"] == "sunrise":
            weather.apply(img, "sunrise", t, progress, [], sd.exterior, cam.p(0, GROUND)[1])
        self.objects(img, rt, sc, cam, t)
        self.actors(img, rt, sc, cam, t)
        wins = [(cam.p(x0, y0) + cam.p(x1, y1)) for (x0, y0, x1, y1) in sd.windows]
        wins = [(w[0], w[1], w[2], w[3]) for w in wins]
        if sc["weather"] != "sunrise":
            weather.apply(img, sc["weather"], t, progress, wins, sd.exterior, cam.p(0, GROUND)[1])
        else:
            weather._dust(img, t)
        self.lines(img, rt, sc, cam, t)
        if sc.get("palette") and self.plan.get("grade"):
            img = self.grade(img, sc["palette"])
        self.ui_cards(img, rt, sc, cam, t)
        fl, fcol = rt.flash(t)
        if fl > 0.01:
            img = Image.blend(
                img, Image.new("RGB", img.size, tuple(fcol) if fcol else (205, 215, 240)), fl * (0.42 if fcol else 0.55)
            )
        rb = rt.rack_blur(t)
        if rb > 0.01:
            img = img.filter(ImageFilter.GaussianBlur(self.W / 160 * rb))
        return img

    def grade(self, img, pal):
        """Colour = emotion: tint the shadows toward the palette background and the lights toward its glow."""
        a = np.asarray(img, np.float32)
        lum = a.mean(axis=2, keepdims=True) / 255.0
        bg = np.array(pal["bg"], np.float32)
        gl = np.array(pal["glow"], np.float32) / 255.0
        shadow = (1.0 - lum) ** 2
        out = a * (0.86 + 0.14 * gl) + bg * shadow * 1.6
        return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))

    def features(self, img, rt, sc, cam, t, sd):
        d = ImageDraw.Draw(img)
        max(1, int(cam.l(4)))
        if "clock" in sd.features:
            cx, cy, R = sd.features["clock"]
            sec = math.floor(t)
            for ang, ln, w in (
                (sec / 60 * 2 * math.pi, R * 0.8, 3),
                (t / 3600 * 2 * math.pi + 1.9, R * 0.55, 6),
                (t / 43200 * 2 * math.pi + 4.1, R * 0.4, 7),
            ):
                x1, y1 = cx + math.sin(ang) * ln, cy - math.cos(ang) * ln
                d.line([cam.p(cx, cy), cam.p(x1, y1)], fill=(120, 124, 132), width=max(1, int(cam.l(w))))
        if "monitor" in sd.features:
            x0, y0, x1, y1 = sd.features["monitor"]
            st = rt.monitor_state(t)
            if st and st[0] != "off":
                n = 90
                pts = []
                for k in range(n):
                    tau = t - 2.6 + 2.6 * k / (n - 1)
                    v = rt.ecg(tau) or 0.0
                    wx = x0 + 10 + (x1 - x0 - 20) * k / (n - 1)
                    wy = (y0 + y1) / 2 + 12 - v * (y1 - y0) * 0.38
                    pts.append(cam.p(wx, wy))
                d.line(pts, fill=(200, 236, 236), width=max(1, int(cam.l(3.2))), joint="curve")
                big = st[0] == "flatline"
                txt = "0" if big else str(int(st[1]))
                f = font("en", "bold", max(8, int(cam.l(30))))
                d.text(cam.p(x1 - 16, y0 + 10), txt, font=f, fill=(200, 236, 236), anchor="ra")
        if "door" in sd.features:
            x0, y0, x1, y1 = sd.features["door"]
            u = rt.door_open(t)
            if u > 0.01:
                warm = (int(120 * u), int(84 * u), int(46 * u))
                d.rectangle([cam.p(x0, y0), cam.p(x1, y1)], fill=tuple(c + 12 for c in warm))
            w = (x1 - x0) * max(0.08, math.cos(u * math.pi / 2 * 0.92))
            d.rectangle([cam.p(x0, y0), cam.p(x0 + w, y1)], fill=(44, 38, 34))
            kx = x0 + w * 0.85
            d.ellipse([cam.p(kx - 5, 760 - 5), cam.p(kx + 5, 760 + 5)], fill=(120, 110, 96))
        car = rt.car_x(t) if sc["cars"] else None
        if car:
            x, dirn, kind = car
            yb = sd.features.get("road", GROUND - 66)
            s = 0.62 if kind == "car" else 0.8
            if kind in ("truck", "bus"):
                self.big_vehicle(img, d, cam, x, yb, dirn, kind)
                car = None
        if car:
            body = [
                (x - 150 * s, yb - 26 * s),
                (x + 150 * s, yb - 26 * s),
                (x + 150 * s, yb - 70 * s),
                (x + 70 * s, yb - 72 * s),
                (x + 30 * s, yb - 118 * s),
                (x - 80 * s, yb - 118 * s),
                (x - 130 * s, yb - 72 * s),
                (x - 150 * s, yb - 70 * s),
            ]
            if dirn == "left":
                body = [(2 * x - px_, py) for px_, py in body]
            d.polygon([cam.p(*p) for p in body], fill=(30, 30, 34))
            for wx in (-95, 95):
                c = cam.p(x + wx * s, yb - 26 * s)
                rr = cam.l(24 * s)
                d.ellipse((c[0] - rr, c[1] - rr, c[0] + rr, c[1] + rr), fill=(16, 16, 18))
            hx = x + (150 if dirn == "right" else -150) * s
            hl = Image.new("L", img.size, 0)
            hd = ImageDraw.Draw(hl)
            beam = [
                cam.p(hx, yb - 60 * s),
                cam.p(hx + (560 if dirn == "right" else -560), yb - 120),
                cam.p(hx + (560 if dirn == "right" else -560), yb + 40),
            ]
            hd.polygon(beam, fill=70)
            hl = hl.filter(ImageFilter.GaussianBlur(cam.l(18)))
            img.paste((255, 236, 200), (0, 0), hl)
        tf = rt.train_front(t) if sc["trains"] else None
        if tf is not None:
            y0t, y1t = sd.features["track"]
            top, bot = y0t + 40, y1t
            x_end = tf + TRAIN_LEN
            d.rounded_rectangle([cam.p(tf, top), cam.p(x_end, bot)], radius=int(cam.l(30)), fill=(36, 38, 44))
            wx = tf + 60
            while wx < x_end - 80:
                d.rectangle([cam.p(wx, top + 50), cam.p(wx + 90, top + 120)], fill=(150, 128, 90))
                wx += 140
            d.rectangle([cam.p(tf, bot - 30), cam.p(x_end, bot - 18)], fill=(60, 62, 70))

    def big_vehicle(self, img, d, cam, x, yb, dirn, kind):
        s = 0.8
        L = 300 if kind == "truck" else 420
        f = 1 if dirn == "right" else -1
        if kind == "bus":
            box = [cam.p(x - L * s, yb - 210 * s), cam.p(x + L * s, yb - 20 * s)]
            d.rounded_rectangle([box[0], box[1]], radius=int(cam.l(18)), fill=(40, 36, 24))
            for k in range(7):
                wx = x - L * s + 40 * s + k * 110 * s
                d.rectangle([cam.p(wx, yb - 185 * s), cam.p(wx + 80 * s, yb - 120 * s)], fill=(120, 104, 70))
        else:  # pickup truck
            cab = [
                (x + f * 40 * s, yb - 20 * s),
                (x + f * 40 * s, yb - 150 * s),
                (x + f * 150 * s, yb - 150 * s),
                (x + f * 220 * s, yb - 90 * s),
                (x + f * L * s, yb - 80 * s),
                (x + f * L * s, yb - 20 * s),
            ]
            d.polygon([cam.p(*q) for q in cab], fill=(34, 40, 58))
            d.rectangle(
                [cam.p(min(x - L * s, x + f * 40 * s), yb - 90 * s), cam.p(max(x - L * s, x + f * 40 * s), yb - 20 * s)],
                fill=(30, 36, 52),
            )
        for wx in (-L * 0.62, L * 0.62):
            c = cam.p(x + wx * s, yb - 20 * s)
            rr = cam.l(30 * s)
            d.ellipse((c[0] - rr, c[1] - rr, c[0] + rr, c[1] + rr), fill=(14, 14, 16))
        hx = x + f * L * s
        hl = Image.new("L", img.size, 0)
        ImageDraw.Draw(hl).polygon([cam.p(hx, yb - 70 * s), cam.p(hx + f * 600, yb - 130), cam.p(hx + f * 600, yb + 40)], fill=80)
        img.paste((255, 236, 200), (0, 0), hl.filter(ImageFilter.GaussianBlur(cam.l(18))))

    def label(self, img, cam, a, pts, op):
        """Name tag over a personified concept (EGO, HABIT...), in its glow colour."""
        hx, hy = cam.p(*pts["head"])
        size = max(12, int(self.px(0.042)))
        f = font("en", "title", size)
        col = tuple(a.get("glow_color") or (255, 255, 255))
        y = hy - cam.l(rig.HEAD_R * a["scale"]) - size * 1.9
        draw.draw_text_center(img, a["label"], f, hx, y, fill=col, stroke=max(2, size // 10), stroke_fill=(6, 6, 8), opacity=op)

    def ui_cards(self, img, rt, sc, cam, t):
        for t0, t1, card in sc.get("cards") or []:
            if not (t0 <= t <= t1):
                continue
            op = min(clamp((t - t0) / 0.3), clamp((t1 - t) / 0.3))
            pop = 0.9 + 0.1 * ease_io(clamp((t - t0) / 0.3))
            cards.draw_card(self, img, rt, sc, cam, t, t0, t1, card, op, pop)

    def objects(self, img, rt, sc, cam, t):
        for _oid, o in sc["objects"].items():
            vis, x, y, lit, shake = rt.object_state(o, t)
            draw.draw_item(img, cam, o["type"], x, y, self.ink, opacity=vis, lit=lit, shake=shake, t=t)
        for dr in sc["drops"]:
            st = rt.drop_pos(dr, t)
            if st:
                item, x, y, landed = st
                draw.draw_item(img, cam, item, x, y if landed else y + draw.item_size(item)[1] * 0.5, self.ink, t=t)
        for tr in sc["transfers"]:
            st = rt.transfer_pos(tr, t)
            if st:
                item, x, y = st
                draw.draw_item(img, cam, item, x, y, self.ink, held=True, t=t)

    def actors(self, img, rt, sc, cam, t):
        vis = rt.visible_actors(t)
        geo = []
        for aid, a, op in vis:
            pts, fs, surf = rt.actor_pts(aid, t)
            geo.append((aid, a, op, pts, fs, surf))
        g = rt.glow(t)
        pal = sc.get("palette")
        for _aid, a, op, pts, fs, surf in geo:
            br = 1 + 0.06 * math.sin(2 * math.pi * t / 3.6 + a["phase"])
            if a["protagonist"]:
                ink = tuple(pal["glow"]) if pal else self.ink
                draw.glow(img, pts, cam, a["scale"], rt.markers(a, t), fs, surf, ink, g * br, op)
            elif a.get("glow_color"):
                draw.glow(img, pts, cam, a["scale"], rt.markers(a, t), fs, surf, tuple(a["glow_color"]), 0.85 * br, op)
        ss = 3 if cam.s < 0.8 else 2
        for aid, a, op, pts, fs, surf in geo:
            m, x0, y0 = draw.actor_mask(pts, cam, a["scale"], rt.markers(a, t), fs, surf, ss=ss)
            draw.paste_color(img, m, x0, y0, (255, 255, 255), op)
            if a.get("label"):
                self.label(img, cam, a, pts, op)
            item = rt.holding(a, t)
            if item and not any(tr[0] <= t <= tr[1] and tr[3] == aid for tr in sc["transfers"]):
                hx, hy = pts["haF"]
                draw.draw_item(img, cam, item, hx + 6 * fs, hy, self.ink, opacity=op, held=True, t=t, fsign=fs)

    def lines(self, img, rt, sc, cam, t):
        for t0, t1, aid, text in sc["lines"]:
            if not (t0 <= t <= t1):
                continue
            a = sc["actors"][aid]
            op = min(clamp((t - t0) / 0.25), clamp((t1 - t) / 0.25)) * rt.opacity(a, t)
            if op <= 0.01:
                continue
            pts, fs, surf = rt.actor_pts(aid, t)
            hx, hy = cam.p(*pts["head"])
            size = self.px(0.036)
            f = font(self.lang, "line", size)
            txt = f"“{text}”" if self.lang == "en" else text
            lines = draw.wrap(txt, f, self.W * 0.42, 2)
            y = hy - cam.l(rig.HEAD_R * a["scale"]) - size * 0.6 - (len(lines) - 1) * size * 1.15 - size
            y = max(size * 0.5, y)
            for li, ln in enumerate(lines):
                wdt = f.getlength(ln)
                cx = clamp(hx, wdt / 2 + self.W * 0.03, self.W - wdt / 2 - self.W * 0.03)
                draw.draw_text_center(
                    img,
                    ln,
                    f,
                    cx,
                    y + li * size * 1.15,
                    fill=(255, 255, 255),
                    stroke=max(2, size // 14),
                    stroke_fill=(8, 8, 10),
                    opacity=op,
                )

    # ------------------------------------------------------------ cards
    def card_img(self, seg, t):
        img = self.black.copy()
        weather._dust(img, t)
        u0, u1 = t - seg["t0"], seg["t1"] - t
        typ = seg["type"]
        op = min(clamp((u0 - 0.2) / 0.45), clamp((u1 - 0.05) / 0.4))
        W, H = self.W, self.H
        cy = H * (0.5 if not self.vertical else 0.45)
        if typ == "chapter":
            label = self.plan.get("labels", {}).get("chapter", "CHAPTER")
            f1 = font(self.lang, "title", self.px(0.05))
            f2 = font(self.lang, "title", self.px(0.105))
            txt1 = f"{label} {seg['number']}"
            sp = self.px(0.008)
            self._spaced(img, txt1, f1, W / 2, cy - self.px(0.1), self.ink, op, sp)
            for li, ln in enumerate(draw.wrap(seg["text"].upper(), f2, W * 0.86, 2)):
                draw.draw_text_center(img, ln, f2, W / 2, cy - self.px(0.02) + li * self.px(0.12), opacity=op)
        elif typ == "time":
            f = font(self.lang, "title", self.px(0.09))
            for li, ln in enumerate(draw.wrap(seg["text"].upper(), f, W * 0.86, 2)):
                draw.draw_text_center(img, ln, f, W / 2, cy - self.px(0.05) + li * self.px(0.1), opacity=op)
        elif typ == "title":
            f = font(self.lang, "title", self.px(0.11))
            lines = draw.wrap(seg["text"].upper(), f, W * 0.86, 2)
            y = cy - self.px(0.06) * len(lines)
            bottom = y
            for li, ln in enumerate(lines):
                bb = draw.draw_text_center(img, ln, f, W / 2, y + li * self.px(0.125), opacity=max(op, 0.011))
                if bb:
                    bottom = max(bottom, bb[3])
            lw = W * 0.12 * ease_io(clamp((u0 - 0.5) / 0.8))
            yy = bottom + self.px(0.03)
            if lw > 1 and op > 0:
                hgt = max(2, self.px(0.004))
                draw.paste_color(
                    img, Image.new("L", (int(2 * lw), hgt), 255), int(W / 2 - lw), int(yy), self.ink, op, horizontal=True
                )
        elif typ == "question":
            self.question(img, seg, t, op)
        elif typ == "word":
            col = tuple(seg.get("color") or self.color)
            f = font(self.lang, "title", self.px(0.16 if not self.vertical else 0.11))
            k = 1.0 + 0.06 * (1 - ease_io(clamp(u0 / 0.35)))
            lines = draw.wrap(seg["text"].upper(), f, W * 0.86, 2)
            for li, ln in enumerate(lines):
                draw.draw_text_center(
                    img,
                    ln,
                    f,
                    W / 2,
                    cy - self.px(0.09) * len(lines) + li * self.px(0.17) * k,
                    fill=col,
                    opacity=min(1.0, op * 1.4),
                )
        elif typ == "end":
            f1 = font("en", "bold", self.px(0.046))
            f2 = font("en", "caption", self.px(0.036))
            y = cy - self.px(0.08)
            main = self.plan.get("end_text") or "Created by KHANOO \u2014 AI Video Creation Tutorials."
            sub = self.plan.get("end_sub")
            if sub is None:
                sub = "" if self.plan.get("end_text") else "Subscribe for the next story."
            if self.plan.get("end_text"):
                f1 = font("en", "title", self.px(0.07))
            for ln in draw.wrap(main, f1, W * 0.88, 3):
                draw.draw_text_center(
                    img, ln, f1, W / 2, y, fill=self.color if self.plan.get("end_text") else (255, 255, 255), opacity=op
                )
                y += f1.size * 1.25
            y += self.px(0.02)
            if sub:
                draw.draw_text_center(img, sub, f2, W / 2, y, fill=(200, 200, 200), opacity=op)
            if self.plan.get("safety_card"):
                f3 = font("en", "caption", self.px(0.024))
                y += self.px(0.08)
                for ln in draw.wrap(
                    "If you're struggling, please reach out to someone you trust or a local helpline.", f3, W * 0.88, 3
                ):
                    draw.draw_text_center(img, ln, f3, W / 2, y, fill=(170, 170, 170), opacity=op)
                    y += f3.size * 1.3
        return img

    def _spaced(self, img, text, f, cx, y, col, op, sp):
        total = sum(f.getlength(c) for c in text) + sp * (len(text) - 1)
        x = cx - total / 2
        for ch in text:
            w = f.getlength(ch)
            draw.draw_text_center(img, ch, f, x + w / 2, y, fill=col, opacity=op)
            x += w + sp

    def question_layout(self):
        """Lines of (word, colour) for the final question; key word in the selected colour, solid."""
        q = self.plan["question"]
        words = q["text"].upper().split()
        key = q["key"].upper()
        f = font(self.lang, "title", self.px(0.11 if not self.vertical else 0.075))
        maxw = self.W * 0.88
        lines, cur = [], []
        for w in words:
            trial = " ".join([x for x, _ in cur] + [w])
            if f.getlength(trial) > maxw and cur:
                lines.append(cur)
                cur = []
            core = w.strip("?!.,")
            cur.append((w, self.ink if core == key or core == key.strip("?!.,") else (255, 255, 255)))
        if cur:
            lines.append(cur)
        return lines, f

    def question(self, img, seg, t, op):
        lines, f = self.question_layout()
        lh = f.size * 1.15
        y0 = self.H * (0.5 if not self.vertical else 0.45) - lh * len(lines) / 2
        self.key_boxes = []
        for li, ln in enumerate(lines):
            parts = []
            for wi, (w, col) in enumerate(ln):
                parts.append((w + (" " if wi < len(ln) - 1 else ""), col))
            boxes = draw.draw_rich_line(img, parts, f, self.W / 2, y0 + li * lh, opacity=op)
            for _txt, col, bb in boxes:
                if col == self.ink and bb:
                    self.key_boxes.append(bb)

    # ------------------------------------------------------------ captions
    def captions(self, img, t):
        caps = self.plan["captions"]
        lo, hi = 0, len(caps)
        while lo < hi:
            mid = (lo + hi) // 2
            if caps[mid]["t0"] <= t:
                lo = mid + 1
            else:
                hi = mid
        if lo == 0:
            return
        c = caps[lo - 1]
        if t > c["t1"] + 0.12:
            return
        op = min(clamp((t - c["t0"]) / 0.08), clamp((c["t1"] + 0.12 - t) / 0.1))
        size = self.px(0.047) if not self.vertical else int(self.W * 0.062)
        f = font(self.lang, "caption", size)
        maxw = self.W * (0.86 if not self.vertical else 0.9)
        lines = c["lines"]
        widest = max(f.getlength(l) for l in lines)
        if widest > maxw and self.vertical:  # portrait: wrap to more lines at full size (readable on a phone)
            lines = draw.wrap(" ".join(lines), f, maxw, 4)
            widest = max(f.getlength(l) for l in lines)
        if widest > maxw:
            size = int(size * maxw / widest)
            f = font(self.lang, "caption", size)
        lh = size * 1.22
        if self.cap_style.get("position") == "top":
            y = self.H * (0.1 if self.vertical else 0.07)
        else:
            base = self.H * (0.935 if not self.vertical else 0.80)  # vertical: keep the bottom 18 % free for platform UI
            y = base - lh * len(lines)
        accent = [a.lower() for a in c.get("accent") or []]
        seg = self.seg_at(t)[1]
        pal = seg.get("scene", {}).get("palette") if seg["kind"] == "scene" else None
        acol = (
            tuple(pal["glow"])
            if pal and tuple(pal["glow"]) != (255, 255, 255)
            else (self.color if not isinstance(self.color[0], tuple) else self.color[0])
        )
        for li, ln in enumerate(lines):
            if accent and any(a in ln.lower() for a in accent):
                parts = _accent_parts(ln, accent, acol)
                draw.draw_rich_line(img, parts, f, self.W / 2, y + li * lh, opacity=op, stroke=max(2, size // 13))
                continue
            draw.draw_text_center(
                img,
                ln,
                f,
                self.W / 2,
                y + li * lh,
                fill=(255, 255, 255),
                stroke=max(2, size // 13),
                stroke_fill=(6, 6, 8),
                opacity=op,
            )

    def watermark(self, img):
        ch = self.plan.get("channel")
        if not ch:
            return
        f = font("en", "bold", max(10, self.px(0.022)))
        draw.draw_text_center(
            img, ch, f, self.W - f.getlength(ch) / 2 - self.W * 0.03, self.H * 0.03, fill=(220, 220, 220), opacity=0.45
        )


def _accent_parts(line, accents, col):
    """Split a caption line into (text, colour) runs, accent phrases in colour."""
    low = line.lower()
    marks = []
    for a in accents:
        i = low.find(a)
        while i >= 0:
            marks.append((i, i + len(a)))
            i = low.find(a, i + len(a))
    marks.sort()
    parts, pos = [], 0
    for a, b in marks:
        if a < pos:
            continue
        if a > pos:
            parts.append((line[pos:a], (255, 255, 255)))
        parts.append((line[a:b], col))
        pos = b
    if pos < len(line):
        parts.append((line[pos:], (255, 255, 255)))
    return parts


# ---------------------------------------------------------------- encoding
RENDER_VERSION = "3"  # bump when frame drawing changes, so cached chunks are not reused
_R = None
_ENCODER = None


def x264_args(crf=20, preset="veryfast"):
    return ["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-profile:v", "high", "-pix_fmt", "yuv420p", "-threads", "2"]


GPU_ENCODERS = {
    "h264_nvenc": [
        "-c:v",
        "h264_nvenc",
        "-preset",
        "p5",
        "-rc",
        "vbr",
        "-cq",
        "21",
        "-b:v",
        "0",
        "-profile:v",
        "high",
        "-pix_fmt",
        "yuv420p",
    ],
    "h264_qsv": ["-c:v", "h264_qsv", "-global_quality", "22", "-profile:v", "high", "-pix_fmt", "nv12"],
    "h264_amf": [
        "-c:v",
        "h264_amf",
        "-quality",
        "quality",
        "-rc",
        "cqp",
        "-qp_i",
        "20",
        "-qp_p",
        "22",
        "-profile:v",
        "high",
        "-pix_fmt",
        "nv12",
    ],
}


def pick_encoder(log=None) -> tuple[str, list]:
    """First hardware H.264 encoder that really works here (1-frame test), else x264.
    STORY_FILM_ENCODER=x264 forces software."""
    global _ENCODER
    if _ENCODER is not None:
        return _ENCODER
    forced = os.environ.get("STORY_FILM_ENCODER", "").strip()
    _ENCODER = ("libx264", None)
    if forced in ("x264", "libx264", "cpu"):
        return _ENCODER
    try:
        r = subprocess.run(
            [ffmpeg_bin(), "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=20, **proc_kwargs()
        )
        listed = r.stdout
    except Exception:
        return _ENCODER
    for name, args in GPU_ENCODERS.items():
        if forced and forced != name:
            continue
        if name not in listed:
            continue
        try:
            t = subprocess.run(
                [
                    ffmpeg_bin(),
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=black:s=256x256:d=0.1",
                    "-frames:v",
                    "1",
                    *args,
                    "-f",
                    "null",
                    "-",
                ],
                capture_output=True,
                text=True,
                timeout=30,
                **proc_kwargs(),
            )
        except Exception:
            continue
        if t.returncode == 0:
            _ENCODER = (name, args)
            if log:
                log(f"  using the {name} hardware video encoder")
            return _ENCODER
    return _ENCODER


def _init_worker(plan_path, W, H, vertical):
    global _R
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    plan = json.loads(Path(plan_path).read_text())
    _R = Renderer(plan, W, H, vertical)


def _render_chunk(args):
    f0, f1, out_path, enc = args
    W, H = _R.W, _R.H
    tmp = Path(str(out_path) + ".part.mp4")
    cmd = [
        ffmpeg_bin(),
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(FPS),
        "-i",
        "-",
        *enc,
        "-g",
        str(FPS * 2),
        "-r",
        str(FPS),
        str(tmp),
    ]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, **proc_kwargs())
    try:
        for fi in range(f0, f1):
            p.stdin.write(_R.frame(fi / FPS).tobytes())
        p.stdin.close()
    except BrokenPipeError:
        pass
    if p.wait() != 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"ffmpeg failed on chunk {out_path}")
    os.replace(tmp, out_path)  # a chunk only exists once it is complete (safe to resume after a crash)
    return f1 - f0


def _chunk_plan(plan, f0, f1, min_s=6.0, max_s=16.0):
    """Frame ranges aligned to scene/card boundaries, so an edit touches as few chunks as possible."""
    cuts = sorted({int(round(s["t0"] * FPS)) for s in plan["segments"]} | {f0, f1})
    cuts = [c for c in cuts if f0 <= c <= f1]
    out, start = [], cuts[0]
    for c in cuts[1:]:
        if (c - start) >= min_s * FPS or c == f1:
            n = max(1, math.ceil((c - start) / (max_s * FPS)))
            edges = np.linspace(start, c, n + 1).astype(int)
            out.extend((int(edges[i]), int(edges[i + 1])) for i in range(n) if edges[i + 1] > edges[i])
            start = c
    return out


def _chunk_key(plan, a, b, W, H, vertical, enc):
    """Hash of everything drawn in frames [a, b) (frames are a pure function of plan and t): the segments and
    captions that touch the chunk, the plan-level look, size and encoder. Unchanged content -> same file name."""
    import hashlib

    t0, t1 = a / FPS, b / FPS
    pad = 1.0
    segs = [s for s in plan["segments"] if s["t1"] >= t0 - pad and s["t0"] <= t1 + pad]
    caps = [c for c in plan["captions"] if c["t1"] >= t0 - pad and c["t0"] <= t1 + pad]
    head = {
        k: plan.get(k)
        for k in (
            "color",
            "color2",
            "language",
            "question",
            "end_text",
            "end_sub",
            "channel",
            "xfade",
            "captions_style",
            "grade",
            "labels",
            "safety_card",
        )
    }
    blob = json.dumps([RENDER_VERSION, W, H, vertical, enc, a, b, head, segs, caps], sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:20]


def render_video(
    plan_path: Path,
    out_path: Path,
    W: int,
    H: int,
    vertical=False,
    t0=0.0,
    t1=None,
    workers=None,
    crf=18,
    preset="medium",
    log=print,
    progress=None,
    cancel=None,
    cache_dir=None,
    hw=False,
):
    """Render [t0, t1] of the plan to out_path. progress(done, total); cancel = threading.Event-like.

    cache_dir: keep finished chunks there, named by content hash. A restarted or re-edited render reuses every chunk
    whose content did not change. hw=True uses a working hardware H.264 encoder when there is one.
    """
    plan = json.loads(Path(plan_path).read_text())
    t1 = plan["duration"] if t1 is None else t1
    f0, f1 = int(round(t0 * FPS)), int(round(t1 * FPS))
    total = f1 - f0
    workers = workers or default_workers()
    enc_name, enc_args = pick_encoder(log) if hw else ("libx264", None)
    enc = enc_args or x264_args(crf, preset)
    if cache_dir is not None:
        parts_dir = Path(cache_dir)
        parts_dir.mkdir(parents=True, exist_ok=True)
        ranges = _chunk_plan(plan, f0, f1)
        jobs = [(a, b, parts_dir / f"{_chunk_key(plan, a, b, W, H, vertical, enc)}.mp4", enc) for a, b in ranges]
    else:
        parts_dir = out_path.parent / (out_path.stem + "_parts")
        parts_dir.mkdir(parents=True, exist_ok=True)
        for old in parts_dir.glob("*.mp4"):
            old.unlink()
        n_chunks = max(1, min(workers * 3, total // (FPS * 4) or 1))
        bounds = np.linspace(f0, f1, n_chunks + 1).astype(int)
        jobs = [
            (int(bounds[i]), int(bounds[i + 1]), parts_dir / f"part_{i:04d}.mp4", enc)
            for i in range(n_chunks)
            if bounds[i + 1] > bounds[i]
        ]
    todo = [j for j in jobs if not (cache_dir is not None and j[2].exists() and j[2].stat().st_size > 0)]
    done = sum(j[1] - j[0] for j in jobs if j not in todo)
    if cache_dir is not None and done:
        log(f"  reusing {len(jobs) - len(todo)} of {len(jobs)} finished video chunks")
    if progress and done:
        progress(done, total)
    start = time.time()
    if todo:
        ctx = get_context(os.environ.get("STORY_FILM_MP") or ("spawn" if os.name == "nt" else "fork"))
        # workers are recycled every 4 chunks so their drawing caches cannot grow over a long film
        pool = ctx.Pool(
            min(workers, len(todo)),
            initializer=_init_worker,
            initargs=(str(plan_path), W, H, vertical),
            maxtasksperchild=4,
        )
        try:
            fresh = 0
            for n in pool.imap_unordered(_render_chunk, todo):
                done += n
                fresh += n
                el = time.time() - start
                if progress:
                    progress(done, total)
                log(f"  video {done}/{total} frames  ({el:.0f}s elapsed, ~{el / max(1, fresh) * (total - done):.0f}s left)")
                if cancel is not None and cancel.is_set():
                    pool.terminate()
                    raise FilmError("cancelled")
            pool.close()
        except BaseException:
            pool.terminate()
            raise
        finally:
            pool.join()
    lst = parts_dir / "list.txt"
    lst.write_text("".join(f"file '{j[2].resolve().as_posix()}'\n" for j in jobs))
    r = subprocess.run(
        [ffmpeg_bin(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out_path)],
        capture_output=True,
        text=True,
        **proc_kwargs(),
    )
    if r.returncode != 0:
        raise FilmError("ffmpeg concat failed: " + r.stderr[-800:])
    lst.unlink(missing_ok=True)
    if cache_dir is None:
        for j in jobs:
            j[2].unlink(missing_ok=True)
        parts_dir.rmdir()
    else:  # keep only the chunks of this render
        keep = {j[2].name for j in jobs}
        for old in parts_dir.glob("*.mp4"):
            if old.name not in keep:
                old.unlink(missing_ok=True)
    return out_path


def still(plan, t, W, H, vertical=False):
    return Renderer(plan, W, H, vertical).frame(t)
