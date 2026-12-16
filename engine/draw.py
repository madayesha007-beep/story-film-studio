"""Anti-aliased drawing: stickmen, glow, props/items and text."""

from __future__ import annotations

import math
import re
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter

from . import rig
from .common import font


class Cam:
    """World -> screen transform: sx = x*s + ox, sy = y*s + oy."""

    def __init__(self, W, H, s, ox, oy):
        self.W, self.H, self.s, self.ox, self.oy = W, H, s, ox, oy

    @classmethod
    def look(cls, W, H, base_scale, zoom, cx, cy, cy_screen=0.5):
        s = base_scale * zoom
        return cls(W, H, s, W / 2 - cx * s, H * cy_screen - cy * s)

    def p(self, x, y):
        return (x * self.s + self.ox, y * self.s + self.oy)

    def l(self, v):
        return v * self.s


def _bbox(points, pad):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (
        int(math.floor(min(xs) - pad)),
        int(math.floor(min(ys) - pad)),
        int(math.ceil(max(xs) + pad)),
        int(math.ceil(max(ys) + pad)),
    )


def _round_line(d, pts, w, fill=255):
    d.line(pts, fill=fill, width=max(1, int(round(w))), joint="curve")
    r = w / 2
    for x, y in pts:
        d.ellipse((x - r, y - r, x + r, y + r), fill=fill)


def _unit(dx, dy):
    n = math.hypot(dx, dy) or 1.0
    return dx / n, dy / n


def stick_shapes(d, P, lw, head_r, markers, fsign, ground_y, cut=0, u=None):
    """Draw a stickman (already in local supersampled coords via P(name)) onto ImageDraw d.
    lw = stroke width, u = geometric unit (base line width) for marker sizes."""
    u = u or lw
    hip, neck, head = P("hip"), P("neck"), P("head")
    upx, upy = _unit(head[0] - neck[0], head[1] - neck[1])
    fwx, fwy = (-upy * fsign, upx * fsign)
    tux, tuy = _unit(neck[0] - hip[0], neck[1] - hip[1])
    # markers drawn behind the body
    if "long_hair" in markers:
        for _k, off in ((0.0, 0.0), (0.32, 0.25)):
            a = (
                head[0] - fwx * head_r * (0.55 + off * 0.3) + upx * head_r * 0.55,
                head[1] - fwy * head_r * (0.55 + off * 0.3) + upy * head_r * 0.55,
            )
            b = (
                head[0] - fwx * head_r * (1.05 - off) - upx * head_r * (1.55 - off),
                head[1] - fwy * head_r * (1.05 - off) - upy * head_r * (1.55 - off),
            )
            mid = ((a[0] + b[0]) / 2 - fwx * head_r * 0.35, (a[1] + b[1]) / 2 - fwy * head_r * 0.35)
            _round_line(d, [a, mid, b], lw * 0.85)
    if "dress" in markers:
        waist = (hip[0] + tux * u * 3.0, hip[1] + tuy * u * 3.0)
        dn = (-tux, -tuy)
        hem_c = (hip[0] + dn[0] * u * 5.2, hip[1] + dn[1] * u * 5.2)
        side = (-dn[1], dn[0])
        hw = u * 2.7
        d.polygon(
            [waist, (hem_c[0] + side[0] * hw, hem_c[1] + side[1] * hw), (hem_c[0] - side[0] * hw, hem_c[1] - side[1] * hw)],
            fill=255,
        )
    # skeleton
    _round_line(d, [hip, neck, head], lw)
    for s in ("F", "B"):
        _round_line(d, [P("sh"), P("el" + s), P("ha" + s)], lw)
        _round_line(d, [hip, P("kn" + s), P("ft" + s)], lw)
    d.ellipse((head[0] - head_r, head[1] - head_r, head[0] + head_r, head[1] + head_r), fill=255)
    if "cane" in markers:
        hx, hy = P("haF")
        _round_line(d, [(hx, hy), (hx + fsign * u * 0.6, ground_y - lw * 0.3)], lw * 0.55)
        _round_line(d, [(hx - fsign * u * 0.9, hy - u * 0.3), (hx, hy)], lw * 0.55)
    if "tie" in markers:
        top = (neck[0] - tux * u * 0.8, neck[1] - tuy * u * 0.8)
        bot = (neck[0] - tux * u * 4.2, neck[1] - tuy * u * 4.2)
        side = (-tuy, tux)
        mid = (neck[0] - tux * u * 3.4, neck[1] - tuy * u * 3.4)
        w = u * 0.95
        d.polygon(
            [
                top,
                (mid[0] + side[0] * w + fwx * w * 0.6, mid[1] + side[1] * w + fwy * w * 0.6),
                bot,
                (mid[0] - side[0] * w + fwx * w * 0.6, mid[1] - side[1] * w + fwy * w * 0.6),
            ],
            fill=255,
        )
        _round_line(d, [top, bot], max(1.0, lw * 0.18), fill=cut)
    if "cap" in markers:
        r = head_r * 1.08
        cx, cy = head[0] + upx * head_r * 0.12, head[1] + upy * head_r * 0.12
        ang = math.degrees(math.atan2(upy, upx))
        d.pieslice((cx - r, cy - r, cx + r, cy + r), ang - 92, ang + 92, fill=255)
        b0 = (cx - fwx * r * 0.9 + upx * 1, cy - fwy * r * 0.9 + upy * 1)
        b1 = (cx + fwx * r * 1.75, cy + fwy * r * 1.75)
        _round_line(d, [b0, b1], lw * 0.55)
        _round_line(
            d,
            [(cx - fwx * r * 0.95, cy - fwy * r * 0.95), (cx + fwx * r * 0.95, cy + fwy * r * 0.95)],
            max(1.0, lw * 0.2),
            fill=cut,
        )
    if "bun" in markers:
        bc = (head[0] + upx * head_r * 0.95 - fwx * head_r * 0.55, head[1] + upy * head_r * 0.95 - fwy * head_r * 0.55)
        rb = head_r * 0.46
        d.ellipse((bc[0] - rb, bc[1] - rb, bc[0] + rb, bc[1] + rb), fill=255)
    if "bow" in markers:
        bc = (head[0] + upx * head_r * 0.85 - fwx * head_r * 0.45, head[1] + upy * head_r * 0.85 - fwy * head_r * 0.45)
        w = head_r * 0.55
        d.polygon([bc, (bc[0] - w, bc[1] - w * 0.6), (bc[0] - w, bc[1] + w * 0.6)], fill=255)
        d.polygon([bc, (bc[0] + w, bc[1] - w * 0.6), (bc[0] + w, bc[1] + w * 0.6)], fill=255)
    if "glasses" in markers:
        gc = (head[0] + fwx * head_r * 0.5 + upx * head_r * 0.12, head[1] + fwy * head_r * 0.5 + upy * head_r * 0.12)
        rg = head_r * 0.3
        d.ellipse((gc[0] - rg, gc[1] - rg, gc[0] + rg, gc[1] + rg), outline=cut, width=max(1, int(lw * 0.2)))
        _round_line(
            d,
            [(gc[0] - fwx * rg, gc[1] - fwy * rg), (head[0] - fwx * head_r * 0.35, head[1] - fwy * head_r * 0.35)],
            max(1.0, lw * 0.16),
            fill=cut,
        )
    if "beard" in markers:
        bc = (head[0] + fwx * head_r * 0.35 - upx * head_r * 0.7, head[1] + fwy * head_r * 0.35 - upy * head_r * 0.7)
        rb = head_r * 0.5
        d.ellipse((bc[0] - rb, bc[1] - rb, bc[0] + rb, bc[1] + rb), fill=255)


def actor_mask(pts, cam, scale, markers, fsign, surface, ss=3, lw_mul=1.0):
    """Supersampled anti-aliased mask of one stickman. Returns (mask L, x0, y0) in screen px."""
    scr = {k: cam.p(*v) for k, v in pts.items()}
    lw = cam.l(rig.LW * scale) * lw_mul
    hr = cam.l(rig.HEAD_R * scale)
    gy = cam.p(0, surface)[1]
    pad = hr * 2.4 + lw * 3
    x0, y0, x1, y1 = _bbox(list(scr.values()) + [(scr["haF"][0], gy)], pad)
    w, h = max(2, x1 - x0), max(2, y1 - y0)
    im = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(im)

    def P(name):
        x, y = scr[name]
        return ((x - x0) * ss, (y - y0) * ss)

    stick_shapes(d, P, lw * ss, hr * ss, markers, fsign, (gy - y0) * ss, u=lw / lw_mul * ss)
    if ss > 1:
        im = im.reduce(ss)
    return im, x0, y0


def is_pair(color):
    return isinstance(color, (tuple, list)) and len(color) == 2 and isinstance(color[0], (tuple, list))


def gradient(size, c1, c2, horizontal=False):
    """Solid two-colour gradient image (top->bottom, or left->right)."""
    w, h = max(1, int(size[0])), max(1, int(size[1]))
    lin = Image.linear_gradient("L")
    if horizontal:
        lin = lin.rotate(90, expand=True).transpose(Image.FLIP_LEFT_RIGHT)
    lin = lin.resize((w, h))
    return Image.composite(Image.new("RGB", (w, h), tuple(c2)), Image.new("RGB", (w, h), tuple(c1)), lin)


def paste_color(frame, mask, x0, y0, color, opacity=1.0, horizontal=False):
    if opacity <= 0.003:
        return
    if opacity < 0.997:
        mask = mask.point(lambda v: int(v * opacity))
    box = (x0, y0, x0 + mask.width, y0 + mask.height)
    if is_pair(color):
        frame.paste(gradient(mask.size, color[0], color[1], horizontal), box, mask)
    else:
        frame.paste(tuple(color), box, mask)


def glow(frame, pts, cam, scale, markers, fsign, surface, color, amount, opacity=1.0):
    """Coloured blurred copy of the stickman behind the white lines. amount 0..1."""
    if amount <= 0.01 or opacity <= 0.01:
        return
    ds = 0.5
    sub = Cam(cam.W, cam.H, cam.s * ds, cam.ox * ds, cam.oy * ds)
    m, x0, y0 = actor_mask(pts, sub, scale, markers, fsign, surface, ss=1, lw_mul=1.6 + 1.8 * amount)
    pad = int(sub.l(60 * (0.6 + amount)))
    big = Image.new("L", (m.width + 2 * pad, m.height + 2 * pad), 0)
    big.paste(m, (pad, pad))
    r1 = max(1.0, sub.l(7 + 6 * amount))
    r2 = max(1.0, sub.l(22 + 26 * amount))
    a = big.filter(ImageFilter.GaussianBlur(r1))
    b = big.filter(ImageFilter.GaussianBlur(r2))
    k1 = (0.12 + 0.88 * amount) * opacity
    k2 = (0.04 + 0.76 * amount) * opacity
    mix = a.point(lambda v: min(255, int(v * k1 * 1.6)))
    mix2 = b.point(lambda v: min(255, int(v * k2 * 2.4)))
    X0, Y0 = int((x0 - pad) / ds), int((y0 - pad) / ds)
    size = (int(big.width / ds), int(big.height / ds))
    box = (X0, Y0, X0 + size[0], Y0 + size[1])
    if is_pair(color):
        # two colours: wide outer halo in the second colour, inner glow in the first
        frame.paste(tuple(color[1]), box, mix2.resize(size, Image.BILINEAR))
        frame.paste(tuple(color[0]), box, mix.resize(size, Image.BILINEAR))
        return
    from PIL import ImageChops

    m2 = ImageChops.lighter(mix, mix2).resize(size, Image.BILINEAR)
    frame.paste(color, box, m2)


# ---------------------------------------------------------------- generic AA shapes
def aa_shape(frame, bbox, draw_fn, color, ss=3, opacity=1.0):
    """draw_fn(d, P, k): P maps screen coords -> local supersampled coords, k = ss."""
    x0, y0, x1, y1 = (
        int(math.floor(bbox[0])) - 2,
        int(math.floor(bbox[1])) - 2,
        int(math.ceil(bbox[2])) + 2,
        int(math.ceil(bbox[3])) + 2,
    )
    if x1 <= 0 or y1 <= 0 or x0 >= frame.width or y0 >= frame.height:
        return
    w, h = max(2, x1 - x0), max(2, y1 - y0)
    im = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(im)
    draw_fn(d, lambda x, y: ((x - x0) * ss, (y - y0) * ss), ss)
    im = im.reduce(ss)
    paste_color(frame, im, x0, y0, color, opacity)


HEART_ITEMS = {"letter", "ring", "photo", "flowers", "gift", "teddy", "trophy", "medal"}
ITEM_TYPES = sorted(
    HEART_ITEMS
    | {"phone", "cash", "bills", "suitcase", "candle", "cup", "keys", "umbrella", "bag", "ball", "medicine", "book", "shoes"}
)


def item_size(kind):
    """(width, height) in world px, drawn with bottom-centre at the anchor point."""
    return {
        "letter": (46, 32),
        "ring": (22, 24),
        "photo": (42, 54),
        "flowers": (40, 70),
        "gift": (42, 40),
        "teddy": (40, 46),
        "phone": (20, 36),
        "cash": (52, 20),
        "bills": (50, 22),
        "suitcase": (74, 56),
        "candle": (16, 60),
        "cup": (26, 28),
        "keys": (24, 22),
        "umbrella": (150, 140),
        "bag": (44, 40),
        "ball": (34, 34),
        "medicine": (20, 32),
        "trophy": (40, 56),
        "medal": (26, 40),
        "book": (40, 30),
        "shoes": (56, 20),
    }.get(kind, (30, 30))


def draw_item(frame, cam, kind, x, y, heart_rgb, opacity=1.0, held=False, lit=0.0, shake=0.0, t=0.0, fsign=1):
    """Draw an item with its bottom-centre at world (x, y). Heart items use the selected colour."""
    if opacity <= 0.01:
        return
    w, h = item_size(kind)
    if held and kind not in ("umbrella", "suitcase", "bag"):
        y = y + h * 0.5
    if shake:
        x += math.sin(t * 90) * 2.2 * shake
    sx0, sy0 = cam.p(x - w / 2, y - h)
    sx1, sy1 = cam.p(x + w / 2, y)
    lw = max(1.0, cam.l(4))
    col = heart_rgb if kind in HEART_ITEMS else (236, 236, 236)
    bb = (sx0 - lw * 2, sy0 - lw * 2, sx1 + lw * 2, sy1 + lw * 2)

    def rect(d, P, k, x0, y0, x1, y1, fill=None, outline=None, width=0, r=0):
        a, b = P(x0, y0), P(x1, y1)
        d.rounded_rectangle((a[0], a[1], b[0], b[1]), radius=r * k, fill=fill, outline=outline, width=int(width * k))

    if kind == "letter":

        def f(d, P, k):
            rect(d, P, k, sx0, sy0, sx1, sy1, fill=255, r=lw * 0.5)
            m = P((sx0 + sx1) / 2, sy0 + (sy1 - sy0) * 0.55)
            d.line([P(sx0 + lw, sy0 + lw), m, P(sx1 - lw, sy0 + lw)], fill=0, width=int(lw * 0.6 * k))

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind == "ring":

        def f(d, P, k):
            c = P((sx0 + sx1) / 2, sy0 + (sy1 - sy0) * 0.6)
            r = (sx1 - sx0) * 0.42 * k
            d.ellipse((c[0] - r, c[1] - r, c[0] + r, c[1] + r), outline=255, width=int(lw * 0.9 * k))
            g = P((sx0 + sx1) / 2, sy0 + (sy1 - sy0) * 0.08)
            gr = r * 0.42
            d.polygon(
                [(g[0], g[1] - gr), (g[0] + gr, g[1] + gr * 0.4), (g[0], g[1] + gr * 1.3), (g[0] - gr, g[1] + gr * 0.4)], fill=255
            )

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind == "photo":

        def f(d, P, k):
            rect(d, P, k, sx0, sy0, sx1, sy1, fill=255, r=lw * 0.3)
            rect(d, P, k, sx0 + lw * 1.3, sy0 + lw * 1.3, sx1 - lw * 1.3, sy1 - lw * 1.3, fill=0)
            hc = P((sx0 + sx1) / 2 - (sx1 - sx0) * 0.15, sy0 + (sy1 - sy0) * 0.38)
            hc2 = P((sx0 + sx1) / 2 + (sx1 - sx0) * 0.17, sy0 + (sy1 - sy0) * 0.42)
            r = (sx1 - sx0) * 0.11 * k
            for c in (hc, hc2):
                d.ellipse((c[0] - r, c[1] - r, c[0] + r, c[1] + r), fill=255)

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind == "flowers":

        def f(d, P, k):
            base = P((sx0 + sx1) / 2, sy1)
            for _i, dx in enumerate((-0.32, 0.0, 0.3)):
                top = P((sx0 + sx1) / 2 + dx * (sx1 - sx0), sy0 + (sy1 - sy0) * (0.18 + 0.1 * abs(dx)))
                d.line([base, top], fill=255, width=int(lw * 0.6 * k))
                r = (sx1 - sx0) * 0.17 * k
                d.ellipse((top[0] - r, top[1] - r, top[0] + r, top[1] + r), fill=255)

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind == "gift":

        def f(d, P, k):
            rect(d, P, k, sx0, sy0 + (sy1 - sy0) * 0.2, sx1, sy1, fill=255, r=lw * 0.3)
            mx = (sx0 + sx1) / 2
            d.line([P(mx, sy0 + (sy1 - sy0) * 0.2), P(mx, sy1)], fill=0, width=int(lw * 0.7 * k))
            bw = (sx1 - sx0) * 0.25
            c = P(mx, sy0 + (sy1 - sy0) * 0.18)
            d.polygon([c, (c[0] - bw * k, c[1] - bw * 0.7 * k), (c[0] - bw * k, c[1] + bw * 0.2 * k)], fill=255)
            d.polygon([c, (c[0] + bw * k, c[1] - bw * 0.7 * k), (c[0] + bw * k, c[1] + bw * 0.2 * k)], fill=255)

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind == "teddy":

        def f(d, P, k):
            cx = (sx0 + sx1) / 2
            hh = sy1 - sy0
            for px, py, rr in ((0, 0.68, 0.36), (0, 0.32, 0.27), (-0.22, 0.12, 0.11), (0.22, 0.12, 0.11)):
                c = P(cx + px * (sx1 - sx0), sy0 + py * hh)
                r = rr * (sx1 - sx0) * k
                d.ellipse((c[0] - r, c[1] - r, c[0] + r, c[1] + r), fill=255)

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind in ("phone", "medicine"):

        def f(d, P, k):
            rect(d, P, k, sx0, sy0, sx1, sy1, outline=255, width=lw * 0.8, r=lw)

        aa_shape(frame, bb, f, col, opacity=opacity)
        if kind == "phone" and lit > 0:

            def g(d, P, k):
                rect(d, P, k, sx0 + lw, sy0 + lw, sx1 - lw, sy1 - lw, fill=255, r=lw * 0.5)

            aa_shape(frame, bb, g, (200, 225, 255), opacity=opacity * lit)
    elif kind in ("cash", "bills"):

        def f(d, P, k):
            for i in range(3):
                o = i * lw * 1.1
                rect(
                    d,
                    P,
                    k,
                    sx0 + o * 0.6,
                    sy0 + o,
                    sx1 + o * 0.3,
                    sy1 - (2 - i) * lw * 0.4,
                    outline=255,
                    width=lw * 0.7,
                    r=lw * 0.3,
                )

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind in ("suitcase", "bag"):

        def f(d, P, k):
            top = sy0 + (sy1 - sy0) * 0.2
            rect(d, P, k, sx0, top, sx1, sy1, outline=255, width=lw * 0.9, r=lw)
            mx = (sx0 + sx1) / 2
            hw = (sx1 - sx0) * 0.18
            d.line([P(mx - hw, top), P(mx - hw, sy0), P(mx + hw, sy0), P(mx + hw, top)], fill=255, width=int(lw * 0.8 * k))

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind == "candle":

        def f(d, P, k):
            rect(d, P, k, sx0, sy0 + (sy1 - sy0) * 0.3, sx1, sy1, fill=255, r=lw * 0.3)

        aa_shape(frame, bb, f, col, opacity=opacity)
        fl = 1 + 0.12 * math.sin(t * 23) + 0.08 * math.sin(t * 37)

        def g(d, P, k):
            c = P((sx0 + sx1) / 2, sy0 + (sy1 - sy0) * 0.16)
            r = (sx1 - sx0) * 0.38 * k
            d.ellipse((c[0] - r, c[1] - r * 1.9 * fl, c[0] + r, c[1] + r), fill=255)

        aa_shape(frame, bb, g, (255, 196, 110), opacity=opacity)
    elif kind == "cup":

        def f(d, P, k):
            rect(d, P, k, sx0, sy0, sx1 - (sx1 - sx0) * 0.25, sy1, outline=255, width=lw * 0.8, r=lw * 0.5)
            a = P(sx1 - (sx1 - sx0) * 0.28, sy0 + (sy1 - sy0) * 0.25)
            b = P(sx1, sy0 + (sy1 - sy0) * 0.7)
            d.arc((a[0] - (b[0] - a[0]), a[1], b[0], b[1]), -90, 90, fill=255, width=int(lw * 0.7 * k))

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind == "keys":

        def f(d, P, k):
            c = P(sx0 + (sx1 - sx0) * 0.3, sy0 + (sy1 - sy0) * 0.35)
            r = (sx1 - sx0) * 0.25 * k
            d.ellipse((c[0] - r, c[1] - r, c[0] + r, c[1] + r), outline=255, width=int(lw * 0.6 * k))
            d.line([c, P(sx1, sy1)], fill=255, width=int(lw * 0.8 * k))

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind == "umbrella":

        def f(d, P, k):
            cx = (sx0 + sx1) / 2
            a, b = P(sx0, sy0), P(sx1, sy0 + (sy1 - sy0) * 0.7)
            d.pieslice((a[0], a[1], b[0], b[1] + (b[1] - a[1]) * 0.1), 180, 360, fill=255)
            d.line([P(cx, sy0 + (sy1 - sy0) * 0.3), P(cx, sy1)], fill=255, width=int(lw * 0.7 * k))

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind == "ball":

        def f(d, P, k):
            a, b = P(sx0, sy0), P(sx1, sy1)
            d.ellipse((a[0], a[1], b[0], b[1]), outline=255, width=int(lw * 0.8 * k))

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind == "trophy":

        def f(d, P, k):
            w_, h_ = sx1 - sx0, sy1 - sy0
            cx = (sx0 + sx1) / 2
            d.pieslice((*P(sx0 + w_ * 0.12, sy0 - h_ * 0.35), *P(sx1 - w_ * 0.12, sy0 + h_ * 0.55)), 0, 180, fill=255)
            for side in (-1, 1):
                a0 = P(cx + side * w_ * 0.5, sy0 + h_ * 0.02)
                d.ellipse(
                    (a0[0] - w_ * 0.16 * k, a0[1], a0[0] + w_ * 0.16 * k, a0[1] + h_ * 0.3 * k),
                    outline=255,
                    width=int(lw * 0.6 * k),
                )
            rect(d, P, k, cx - w_ * 0.07, sy0 + h_ * 0.5, cx + w_ * 0.07, sy0 + h_ * 0.8, fill=255)
            rect(d, P, k, sx0 + w_ * 0.18, sy0 + h_ * 0.8, sx1 - w_ * 0.18, sy1, fill=255, r=lw * 0.3)

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind == "medal":

        def f(d, P, k):
            cx = (sx0 + sx1) / 2
            d.polygon([P(sx0, sy0), P(cx, sy0 + (sy1 - sy0) * 0.5), P(sx1, sy0)], outline=255, width=int(lw * 0.6 * k))
            c = P(cx, sy0 + (sy1 - sy0) * 0.72)
            r = (sx1 - sx0) * 0.42 * k
            d.ellipse((c[0] - r, c[1] - r, c[0] + r, c[1] + r), fill=255)

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind == "book":

        def f(d, P, k):
            rect(d, P, k, sx0, sy0, sx1, sy1, fill=255, r=lw * 0.3)
            d.line([P((sx0 + sx1) / 2, sy0 + lw), P((sx0 + sx1) / 2, sy1 - lw)], fill=0, width=int(lw * 0.5 * k))

        aa_shape(frame, bb, f, col, opacity=opacity)
    elif kind == "shoes":

        def f(d, P, k):
            for off in (0.0, 0.5):
                x0_ = sx0 + (sx1 - sx0) * off
                x1_ = x0_ + (sx1 - sx0) * 0.46
                d.polygon(
                    [
                        P(x0_, sy1),
                        P(x0_, sy0 + (sy1 - sy0) * 0.2),
                        P(x0_ + (x1_ - x0_) * 0.45, sy0 + (sy1 - sy0) * 0.2),
                        P(x1_, sy0 + (sy1 - sy0) * 0.6),
                        P(x1_, sy1),
                    ],
                    fill=255,
                )

        aa_shape(frame, bb, f, col, opacity=opacity)


# ---------------------------------------------------------------- text
def wrap(text, fnt, max_w, max_lines=2):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if fnt.getlength(trial) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


_ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")


@lru_cache(maxsize=1)
def _has_raqm() -> bool:
    from PIL import features

    try:
        return bool(features.check("raqm"))
    except Exception:
        return False


@lru_cache(maxsize=4096)
def shape_text(text: str) -> str:
    """Urdu/Arabic without libraqm (some Windows Pillow builds): join the letters and order them right-to-left
    with arabic-reshaper + python-bidi. With raqm, Pillow shapes the text itself and this returns it unchanged."""
    if not text or _has_raqm() or not _ARABIC.search(text):
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text


def draw_text_center(img, text, fnt, cx, y, fill=(255, 255, 255), stroke=0, stroke_fill=(0, 0, 0), opacity=1.0, anchor="ma"):
    """Solid text (no glow). Opacity via alpha mask so edges stay crisp."""
    if opacity <= 0.01 or not text:
        return None
    text = shape_text(text)
    d = ImageDraw.Draw(img)
    cx, y = float(cx), float(y)
    bbox = [int(math.floor(v)) for v in d.textbbox((cx, y), text, font=fnt, anchor=anchor, stroke_width=stroke)]
    if is_pair(fill):
        # solid two-colour text: optional dark stroke underneath, gradient fill on top. No glow.
        if stroke:
            draw_text_center(
                img, text, fnt, cx, y, fill=stroke_fill, stroke=stroke, stroke_fill=stroke_fill, opacity=opacity, anchor=anchor
            )
        tb = [int(math.floor(v)) for v in d.textbbox((cx, y), text, font=fnt, anchor=anchor)]
        w, h = tb[2] - tb[0] + 4, tb[3] - tb[1] + 4
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).text((cx - tb[0] + 2, y - tb[1] + 2), text, font=fnt, fill=255, anchor=anchor)
        paste_color(img, m, tb[0] - 2, tb[1] - 2, fill, opacity)
        return bbox
    if opacity >= 0.995:
        d.text((cx, y), text, font=fnt, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=stroke_fill)
        return bbox
    w, h = bbox[2] - bbox[0] + 4, bbox[3] - bbox[1] + 4
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(
        (cx - bbox[0] + 2, y - bbox[1] + 2),
        text,
        font=fnt,
        fill=fill + (255,),
        anchor=anchor,
        stroke_width=stroke,
        stroke_fill=stroke_fill + (255,),
    )
    a = layer.getchannel("A").point(lambda v: int(v * opacity))
    layer.putalpha(a)
    img.paste(layer, (bbox[0] - 2, bbox[1] - 2), layer)
    return bbox


def draw_rich_line(img, parts, fnt, cx, y, opacity=1.0, stroke=0):
    """parts: [(text, rgb), ...] drawn as one centred line. Returns list of bboxes per part."""
    total = sum(fnt.getlength(t) for t, _ in parts)
    x = cx - total / 2
    boxes = []
    for t, col in parts:
        wdt = fnt.getlength(t)
        if t.strip():
            boxes.append((t, col, draw_text_center(img, t, fnt, x + wdt / 2, y, fill=col, opacity=opacity, stroke=stroke)))
        x += wdt
    return boxes


def text_font(lang, role, px):
    return font(lang, role, px)
