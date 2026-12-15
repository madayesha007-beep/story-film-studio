"""A/B/C YouTube thumbnails in one house style:
huge two-line headline (one key word in the selected colour, black stroke), close-up of the glowing
protagonist, and a phone-UI card (voicemail / message / call / note) bottom-right."""

from __future__ import annotations

import copy
import random
from pathlib import Path

from PIL import Image, ImageDraw

from . import draw
from .common import font, font_latin
from .render import Renderer

W, H = 1280, 720
CARD_BG = (22, 22, 28)


def _prep(plan, glow_min=0.85):
    p = copy.deepcopy(plan)
    p["captions"] = []
    for s in p["segments"]:
        if s["kind"] == "scene":
            s["scene"]["lines"] = []
            s["scene"]["glow_kf"] = [[k[0], max(glow_min, k[1])] for k in s["scene"]["glow_kf"]]
    return p


def _ink(plan):
    c1 = tuple(plan["color"])
    return (c1, tuple(plan["color2"])) if plan.get("color2") else c1


def _solid(ink):
    return ink[0] if draw.is_pair(ink) else ink


def closeup(plan, scene_id, at, zoom=1.0):
    """Frame of the scene with the protagonist large, lower-left of centre (room for headline + card)."""
    p = _prep(plan)
    seg = next(s for s in p["segments"] if s["kind"] == "scene" and s["scene"]["id"] == scene_id)
    t = seg["t0"] + (seg["t1"] - seg["t0"]) * float(at)
    BW, BH = 3840, 2160
    R = Renderer(p, BW, BH)
    img = R.frame(t)
    rt = R.rt(seg)
    cam = R.cam_for(rt, seg, t)
    prot = p["protagonist"]
    if prot in seg["scene"]["actors"]:
        pts, _, _ = rt.actor_pts(prot, t)
        xs = [v[0] for v in pts.values()]
        ys = [v[1] for v in pts.values()]
        cx = (min(xs) + max(xs)) / 2
        top, bottom = min(ys) - 30, max(ys) + 12
    else:
        cx, top, bottom = 960.0, 520.0, 880.0
    # hero fills ~44% of the height, head just under the headline, a little left of centre
    wh = max(420.0, (bottom - top) / 0.44) / zoom
    ww = wh * W / H
    x0, y0 = cx - ww * 0.40, top - wh * 0.49
    a, b = cam.p(x0, y0), cam.p(x0 + ww, y0 + wh)
    w, h = b[0] - a[0], b[1] - a[1]
    ax = min(max(a[0], 0), BW - w)
    ay = min(max(a[1], 0), BH - h)
    return img.crop((int(ax), int(ay), int(ax + w), int(ay + h))).resize((W, H), Image.LANCZOS)


def _shade_top(img, frac=0.5, k=215):
    g = Image.linear_gradient("L").rotate(180).resize((img.width, int(img.height * frac)))
    g = g.point(lambda v: int(k * (v / 255) ** 1.4))
    img.paste((0, 0, 0), (0, 0), g)


def _balanced_lines(text):
    words = text.upper().split()
    if len(words) <= 2:
        return [" ".join(words)]
    best, cut = None, 1
    for i in range(1, len(words)):
        m = max(len(" ".join(words[:i])), len(" ".join(words[i:])))
        if best is None or m < best:
            best, cut = m, i
    return [" ".join(words[:cut]), " ".join(words[cut:])]


def headline(img, text, key, ink, lang="en"):
    lines = _balanced_lines(text)
    size = 150 if len(lines) == 2 else 170
    f = font(lang, "title", size)
    while max(f.getlength(l) for l in lines) > W * 0.9:
        size -= 4
        f = font(lang, "title", size)
    keys = {k.strip("?!.,").upper() for k in (key or "").split()}
    y = 22
    for ln in lines:
        ws = ln.split()
        parts = [
            (w + (" " if i < len(ws) - 1 else ""), ink if w.strip("?!.,") in keys else (255, 255, 255)) for i, w in enumerate(ws)
        ]
        draw.draw_rich_line(img, parts, f, W / 2, y, stroke=max(7, size // 15))
        y += f.size * 1.0


def _card_base(img, ink, cw, ch):
    x0, y0 = W - cw - 40, H - ch - 46
    m = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, cw - 1, ch - 1), radius=28, fill=255)
    shadow = m.resize((cw, ch))
    img.paste((0, 0, 0), (x0 + 6, y0 + 8), shadow.point(lambda v: v * 0.6))
    img.paste(CARD_BG, (x0, y0), m)
    border = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(border).rounded_rectangle((0, 0, cw - 1, ch - 1), radius=28, outline=255, width=4)
    draw.paste_color(img, border, x0, y0, ink, horizontal=True)
    return x0, y0


def _icon(img, ink, cx, cy, r, glyph):
    m = Image.new("L", (2 * r, 2 * r), 0)
    ImageDraw.Draw(m).ellipse((0, 0, 2 * r - 1, 2 * r - 1), fill=255)
    draw.paste_color(img, m, cx - r, cy - r, ink)
    d = ImageDraw.Draw(img)
    if glyph == "play":
        d.polygon([(cx - r * 0.3, cy - r * 0.45), (cx - r * 0.3, cy + r * 0.45), (cx + r * 0.5, cy)], fill=CARD_BG)
    elif glyph == "chat":
        d.rounded_rectangle((cx - r * 0.5, cy - r * 0.4, cx + r * 0.5, cy + r * 0.25), radius=int(r * 0.2), fill=CARD_BG)
        d.polygon([(cx - r * 0.25, cy + r * 0.2), (cx - r * 0.35, cy + r * 0.5), (cx, cy + r * 0.22)], fill=CARD_BG)
    elif glyph == "call":
        d.arc((cx - r * 0.5, cy - r * 0.5, cx + r * 0.5, cy + r * 0.5), 100, 260, fill=CARD_BG, width=int(r * 0.28))
    elif glyph == "note":
        d.rectangle((cx - r * 0.45, cy - r * 0.32, cx + r * 0.45, cy + r * 0.32), fill=CARD_BG)
        d.line([(cx - r * 0.45, cy - r * 0.32), (cx, cy + r * 0.05), (cx + r * 0.45, cy - r * 0.32)], fill=_solid(ink), width=3)
    else:
        d.text((cx, cy), glyph[:1].upper(), font=font_latin("bold", int(r * 1.1)), fill=CARD_BG, anchor="mm")


def card(img, spec, ink):
    """spec: {"type": "voicemail|message|call|note", "title": "Sam", "text": "...", "time": "0:47"}"""
    kind = spec.get("type", "voicemail")
    title = spec.get("title", "")
    text = spec.get("text", "")
    tm = spec.get("time", "")
    f_t = font_latin("bold", 30)
    f_b = font_latin("caption", 26)
    f_s = font_latin("caption", 22)
    d = ImageDraw.Draw(img)
    if kind == "voicemail":
        cw, ch = 480, 150
        x0, y0 = _card_base(img, ink, cw, ch)
        _icon(img, ink, x0 + 64, y0 + ch // 2, 40, "play")
        d.text((x0 + 126, y0 + 26), f"Voicemail · {title}", font=f_t, fill=(255, 255, 255))
        rng = random.Random(4)
        tw = f_s.getlength(tm) if tm else 0
        right = x0 + cw - 28 - (tw + 16 if tm else 0)
        x = x0 + 128
        while x + 6 <= right:
            h = rng.choice([10, 16, 24, 32, 40, 28, 18, 12])
            d.rounded_rectangle((x, y0 + 100 - h / 2, x + 6, y0 + 100 + h / 2), radius=3, fill=(230, 230, 230))
            x += 12
        if tm:
            d.text((x0 + cw - 26, y0 + 100), tm, font=f_s, fill=(190, 190, 190), anchor="rm")
    elif kind == "message":
        lines = draw.wrap(text, f_b, 340, 2)
        cw, ch = 500, 110 + 34 * len(lines)
        x0, y0 = _card_base(img, ink, cw, ch)
        _icon(img, ink, x0 + 60, y0 + 58, 34, title or "chat")
        d.text((x0 + 112, y0 + 24), title, font=f_t, fill=(255, 255, 255))
        if tm:
            d.text((x0 + cw - 26, y0 + 30), tm, font=f_s, fill=(170, 170, 170), anchor="ra")
        for i, ln in enumerate(lines):
            d.text((x0 + 112, y0 + 70 + i * 34), ln, font=f_b, fill=(225, 225, 225))
    elif kind == "call":
        cw, ch = 470, 150
        x0, y0 = _card_base(img, ink, cw, ch)
        _icon(img, ink, x0 + 64, y0 + ch // 2, 40, "call")
        d.text((x0 + 126, y0 + 28), text or "Incoming call", font=f_s, fill=(180, 180, 180))
        d.text((x0 + 126, y0 + 60), title, font=font_latin("bold", 40), fill=(255, 255, 255))
        if tm:
            d.text((x0 + cw - 26, y0 + 30), tm, font=f_s, fill=(170, 170, 170), anchor="ra")
    else:  # note
        lines = draw.wrap(text, font_latin("line", 30), 360, 3)
        cw, ch = 470, 70 + 40 * len(lines)
        x0, y0 = _card_base(img, ink, cw, ch)
        _icon(img, ink, x0 + 56, y0 + 50, 30, "note")
        for i, ln in enumerate(lines):
            d.text((x0 + 104, y0 + 28 + i * 40), ln, font=font_latin("line", 30), fill=(240, 240, 240))
        if title:
            d.text((x0 + cw - 26, y0 + ch - 22), f"— {title}", font=f_s, fill=(190, 190, 190), anchor="rs")


def make(plan, spec, out_path: Path):
    ink = _ink(plan)
    img = closeup(plan, spec["scene"], spec.get("at", 0.5), spec.get("zoom", 1.0))
    _shade_top(img)
    headline(img, spec["text"], spec.get("key", ""), ink, plan.get("language", "en"))
    if spec.get("card"):
        card(img, spec["card"], ink)
    img.save(out_path, quality=93)
    return img


def make_all(plan, out_dir: Path):
    """Writes out/thumbnails/A.., a phone-size comparison sheet, and out/thumbnail.jpg (= A)."""
    specs = plan.get("thumbnails") or ([plan["thumbnail"]] if plan.get("thumbnail") else [])
    if not specs:
        return []
    tdir = out_dir / "thumbnails"
    tdir.mkdir(parents=True, exist_ok=True)
    imgs = []
    for i, sp in enumerate(specs[:3]):
        name = "ABC"[i]
        im = make(plan, sp, tdir / f"{name}.jpg")
        imgs.append((name, im))
    imgs[0][1].save(out_dir / "thumbnail.jpg", quality=93)
    sheet = Image.new("RGB", (len(imgs) * 430 + 10, 290), (24, 24, 24))
    sd = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(imgs):
        sheet.paste(im.resize((420, 236), Image.LANCZOS), (10 + i * 430, 44))
        sd.text((10 + i * 430, 8), name, font=font_latin("bold", 26), fill=(255, 255, 255))
    sheet.save(tdir / "compare_phone_size.jpg", quality=90)
    return [str(tdir / f"{n}.jpg") for n, _ in imgs]
