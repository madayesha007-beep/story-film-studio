"""On-screen UI cards for a beat: phone screen, social comments, scoreboard, thought bubble, counter, clock, stamp.

Drawn in screen space after the actors, with a short pop-in. Colours follow the scene palette.
"""

from __future__ import annotations

import math

from PIL import Image, ImageDraw, ImageFilter

from . import draw, rig
from .common import clamp, ease_io, font

PANEL = (16, 17, 24)
TEXT = (240, 240, 245)
DIM = (150, 154, 166)


def _accent(r, sc):
    pal = sc.get("palette")
    if pal and tuple(pal["glow"]) != (255, 255, 255):
        return tuple(pal["glow"])
    c = r.color
    return c[0] if isinstance(c[0], tuple) else c


def _protagonist_head(r, rt, sc, cam, t):
    for aid, a, _op in rt.visible_actors(t):
        if a["protagonist"]:
            pts, _, _ = rt.actor_pts(aid, t)
            hx, hy = cam.p(*pts["head"])
            return hx, hy - cam.l(rig.HEAD_R * a["scale"])
    return r.W * 0.5, r.H * 0.45


def _panel(img, box, accent, op, radius):
    """Rounded dark panel with a soft accent glow and a thin accent border."""
    x0, y0, x1, y1 = (int(v) for v in box)
    W, H = img.size
    pad = int(radius * 2)
    gx0, gy0, gx1, gy1 = max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad)
    if gx1 <= gx0 or gy1 <= gy0:
        return
    m = Image.new("L", (gx1 - gx0, gy1 - gy0), 0)
    ImageDraw.Draw(m).rounded_rectangle([x0 - gx0, y0 - gy0, x1 - gx0, y1 - gy0], radius=radius, fill=int(150 * op))
    img.paste(accent, (gx0, gy0), m.filter(ImageFilter.GaussianBlur(radius * 0.8)))
    body = Image.new("L", (gx1 - gx0, gy1 - gy0), 0)
    ImageDraw.Draw(body).rounded_rectangle([x0 - gx0, y0 - gy0, x1 - gx0, y1 - gy0], radius=radius, fill=int(240 * op))
    img.paste(PANEL, (gx0, gy0), body)
    edge = Image.new("L", (gx1 - gx0, gy1 - gy0), 0)
    ImageDraw.Draw(edge).rounded_rectangle(
        [x0 - gx0, y0 - gy0, x1 - gx0, y1 - gy0], radius=radius, outline=int(255 * op), width=max(2, radius // 8)
    )
    img.paste(accent, (gx0, gy0), edge)


def _side_box(r, rt, sc, cam, t, w_frac, h_frac, pop):
    W, H = r.W, r.H
    hx, _ = _protagonist_head(r, rt, sc, cam, t)
    w, h = W * w_frac * pop, H * h_frac * pop
    if r.vertical:
        cx, cy = W * 0.5, H * 0.3
    else:
        cx = W * (0.27 if hx > W * 0.55 else 0.75)
        cy = H * 0.42
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def draw_card(r, img, rt, sc, cam, t, t0, t1, card, op, pop):
    typ = card.get("type")
    accent = _accent(r, sc)
    u = t - t0
    px = r.px
    if typ in ("phone", "comments"):
        rows = [str(x) for x in (card.get("lines") or [])][:4]
        wf = 0.24 if not r.vertical else 0.62
        hf = (0.2 + 0.075 * len(rows) + (0.06 if card.get("count") else 0)) * (1 if not r.vertical else 0.55)
        box = _side_box(r, rt, sc, cam, t, wf, hf, pop)
        rad = int(px(0.028))
        _panel(img, box, accent, op, rad)
        x0, y0, x1, y1 = box
        f1 = font("en", "bold", px(0.03))
        f2 = font("en", "caption", px(0.024))
        d_y = y0 + px(0.035)
        title = card.get("title") or card.get("handle") or ""
        if typ == "comments" and card.get("followers"):
            title = f"{title}  ·  {card['followers']} followers"
        draw.draw_text_center(img, title, f1, (x0 + x1) / 2, d_y, fill=TEXT, opacity=op)
        d_y += px(0.06)
        for i, line in enumerate(rows):
            k = ease_io(clamp((u - 0.25 - 0.35 * i) / 0.3))
            if k <= 0:
                continue
            bx0, bx1 = x0 + px(0.02), x1 - px(0.02)
            m = Image.new("L", img.size, 0)
            ImageDraw.Draw(m).rounded_rectangle([bx0, d_y, bx1, d_y + px(0.055)], radius=int(px(0.014)), fill=int(70 * op * k))
            img.paste((90, 96, 120), (0, 0), m)
            txt = draw.wrap(line, f2, bx1 - bx0 - px(0.02), 1)[0]
            draw.draw_text_center(img, txt, f2, (bx0 + bx1) / 2, d_y + px(0.012), fill=TEXT, opacity=op * k)
            d_y += px(0.068)
        if card.get("count"):
            fc = font("en", "title", px(0.034))
            draw.draw_text_center(img, str(card["count"]).upper(), fc, (x0 + x1) / 2, d_y + px(0.006), fill=accent, opacity=op)
    elif typ == "scoreboard":
        rows = card.get("rows") or []
        hi = card.get("highlight", -1)
        box = _side_box(
            r, rt, sc, cam, t, 0.24 if not r.vertical else 0.62, (0.08 + 0.075 * len(rows)) * (1 if not r.vertical else 0.55), pop
        )
        _panel(img, box, accent, op, int(px(0.02)))
        x0, y0, x1, y1 = box
        f = font("en", "title", px(0.04))
        y = y0 + px(0.03)
        for i, row in enumerate(rows[:5]):
            pos, name = (row + ["", ""])[:2] if isinstance(row, list) else (str(row), "")
            col = accent if i == hi else TEXT
            k = ease_io(clamp((u - 0.2 * i) / 0.3))
            draw.draw_text_center(img, str(pos), f, x0 + px(0.07), y, fill=col, opacity=op * k)
            draw.draw_text_center(img, str(name).upper(), f, (x0 + x1) / 2 + px(0.04), y, fill=col, opacity=op * k)
            y += px(0.075)
    elif typ == "thought":
        hx, hy = _protagonist_head(r, rt, sc, cam, t)
        words = [str(w) for w in (card.get("words") or [])][:4]
        f = font("en", "bold", px(0.032))
        for i, w in enumerate(words):
            k = ease_io(clamp((u - 0.3 * i) / 0.4))
            ang = -math.pi / 2 + (i - (len(words) - 1) / 2) * 0.7
            rad = px(0.16) + px(0.02) * math.sin(u * 1.3 + i)
            x = hx + math.cos(ang) * rad * 1.6
            y = hy + math.sin(ang) * rad - px(0.05) - u * px(0.008)
            draw.draw_text_center(
                img, w.upper(), f, x, y, fill=accent if i == 0 else TEXT, opacity=op * k, stroke=2, stroke_fill=(6, 6, 8)
            )
        for j in range(3):  # little bubbles rising from the head
            bb = px(0.008 + 0.005 * j)
            bx, by = hx + px(0.02) * (j + 1), hy - px(0.03) * (j + 1)
            m = Image.new("L", img.size, 0)
            ImageDraw.Draw(m).ellipse([bx - bb, by - bb, bx + bb, by + bb], fill=int(200 * op))
            img.paste(TEXT, (0, 0), m)
    elif typ in ("counter", "clock", "word"):
        if typ == "counter":
            val = card.get("value", 0)
            try:
                v = int(round(float(val) * ease_io(clamp(u / 0.9))))
                txt = f"{v:,}"
            except (TypeError, ValueError):
                txt = str(val)
        else:
            txt = str(card.get("text") or card.get("value") or "")
        f = font("en", "title", px(0.12 if typ != "clock" else 0.1) * pop)
        cy = r.H * (0.2 if not r.vertical else 0.22)
        cx = r.W * 0.5
        draw.draw_text_center(img, txt.upper(), f, cx, cy, fill=accent, opacity=op, stroke=3, stroke_fill=(6, 6, 8))
        if card.get("label"):
            fl = font("en", "bold", px(0.034))
            draw.draw_text_center(
                img,
                str(card["label"]).upper(),
                fl,
                cx,
                cy + f.size * 1.15,
                fill=TEXT,
                opacity=op,
                stroke=2,
                stroke_fill=(6, 6, 8),
            )
    elif typ == "tag":
        hx, hy = _protagonist_head(r, rt, sc, cam, t)
        f = font("en", "title", px(0.045) * pop)
        txt = str(card.get("text") or "").upper()
        w = f.getlength(txt) + px(0.03)
        x0 = min(r.W - w - px(0.02), hx + px(0.06))
        y0 = max(px(0.02), hy - px(0.08))
        m = Image.new("L", img.size, 0)
        ImageDraw.Draw(m).rounded_rectangle(
            [x0, y0, x0 + w, y0 + f.size * 1.35], radius=int(px(0.01)), outline=int(255 * op), width=max(3, int(px(0.005)))
        )
        img.paste(accent, (0, 0), m)
        draw.draw_text_center(img, txt, f, x0 + w / 2, y0 + f.size * 0.12, fill=accent, opacity=op)
