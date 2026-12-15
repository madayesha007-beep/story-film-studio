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

from . import draw, rig, weather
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
            if nxt is not None and dt1 < XFADE / 2 and nxt["kind"] == "scene" and nxt["scene"]["transition"] == "fade":
                u = 0.5 - dt1 / XFADE
                img = Image.blend(img, self.scene_img(nxt, t), ease_io(u))
            elif prev is not None and dt0 < XFADE / 2 and prev["kind"] == "scene" and seg["scene"]["transition"] == "fade":
                u = 0.5 + dt0 / XFADE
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
        fl = rt.flash(t)
        if fl > 0.01:
            img = Image.blend(img, Image.new("RGB", img.size, (205, 215, 240)), fl * 0.55)
        return img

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
            x, dirn = car
            yb = sd.features.get("road", GROUND - 66)
            s = 0.62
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
        for _aid, a, op, pts, fs, surf in geo:
            if a["protagonist"]:
                br = 1 + 0.06 * math.sin(2 * math.pi * t / 3.6 + a["phase"])
                draw.glow(img, pts, cam, a["scale"], rt.markers(a, t), fs, surf, self.ink, g * br, op)
        ss = 3 if cam.s < 0.8 else 2
        for aid, a, op, pts, fs, surf in geo:
            m, x0, y0 = draw.actor_mask(pts, cam, a["scale"], rt.markers(a, t), fs, surf, ss=ss)
            draw.paste_color(img, m, x0, y0, (255, 255, 255), op)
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
        elif typ == "end":
            f1 = font("en", "bold", self.px(0.046))
            f2 = font("en", "caption", self.px(0.036))
            y = cy - self.px(0.08)
            for ln in draw.wrap("Created by KHANOO \u2014 AI Video Creation Tutorials.", f1, W * 0.88, 3):
                draw.draw_text_center(img, ln, f1, W / 2, y, opacity=op)
                y += f1.size * 1.25
            y += self.px(0.02)
            draw.draw_text_center(img, "Subscribe for the next story.", f2, W / 2, y, fill=(200, 200, 200), opacity=op)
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
        widest = max(f.getlength(l) for l in c["lines"])
        if widest > maxw:
            size = int(size * maxw / widest)
            f = font(self.lang, "caption", size)
        lh = size * 1.22
        base = self.H * (0.935 if not self.vertical else 0.84)
        y = base - lh * len(c["lines"])
        for li, ln in enumerate(c["lines"]):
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


# ---------------------------------------------------------------- encoding
_R = None


def _init_worker(plan_path, W, H, vertical):
    global _R
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    plan = json.loads(Path(plan_path).read_text())
    _R = Renderer(plan, W, H, vertical)


def _render_chunk(args):
    f0, f1, out_path, crf, preset = args
    W, H = _R.W, _R.H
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
        "-c:v",
        "libx264",
        "-preset",
        preset,
        "-crf",
        str(crf),
        "-pix_fmt",
        "yuv420p",
        "-threads",
        "2",
        "-g",
        str(FPS * 2),
        str(out_path),
    ]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, **proc_kwargs())
    for fi in range(f0, f1):
        p.stdin.write(_R.frame(fi / FPS).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError(f"ffmpeg failed on chunk {out_path}")
    return f1 - f0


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
):
    """Render [t0, t1] of the plan to out_path. progress(done, total); cancel = threading.Event-like."""
    plan = json.loads(Path(plan_path).read_text())
    t1 = plan["duration"] if t1 is None else t1
    f0, f1 = int(round(t0 * FPS)), int(round(t1 * FPS))
    total = f1 - f0
    workers = workers or default_workers()
    parts_dir = out_path.parent / (out_path.stem + "_parts")
    parts_dir.mkdir(parents=True, exist_ok=True)
    for old in parts_dir.glob("*.mp4"):
        old.unlink()
    n_chunks = max(1, min(workers * 3, total // (FPS * 4) or 1))
    bounds = np.linspace(f0, f1, n_chunks + 1).astype(int)
    jobs = [
        (int(bounds[i]), int(bounds[i + 1]), parts_dir / f"part_{i:04d}.mp4", crf, preset)
        for i in range(n_chunks)
        if bounds[i + 1] > bounds[i]
    ]
    start = time.time()
    done = 0
    ctx = get_context(os.environ.get("STORY_FILM_MP") or ("spawn" if os.name == "nt" else "fork"))
    pool = ctx.Pool(workers, initializer=_init_worker, initargs=(str(plan_path), W, H, vertical))
    try:
        for n in pool.imap_unordered(_render_chunk, jobs):
            done += n
            el = time.time() - start
            if progress:
                progress(done, total)
            log(f"  video {done}/{total} frames  ({el:.0f}s elapsed, ~{el / done * (total - done):.0f}s left)")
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
    for j in jobs:
        j[2].unlink(missing_ok=True)
    lst.unlink(missing_ok=True)
    parts_dir.rmdir()
    return out_path


def still(plan, t, W, H, vertical=False):
    return Renderer(plan, W, H, vertical).frame(t)
