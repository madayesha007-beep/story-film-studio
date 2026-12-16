"""Screen-space atmosphere: rain, snow, leaves, warm specks, fog, sunrise glow, dust."""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .common import stable_seed


@lru_cache(maxsize=8)
def _seeds(kind, n, seed=7):
    rng = np.random.default_rng(stable_seed(kind, n, seed))
    return rng.random((n, 6))


def _rain(img, t, intensity, clip=None, ground_y=None, wet_splash=True):
    W, H = img.size
    n = int((150 if intensity < 1.5 else 300) * W / 1920 * (1.0 if clip is None else 0.5))
    S = _seeds("rain", n)
    d = ImageDraw.Draw(img)
    x0c, y0c, x1c, y1c = clip if clip else (0, 0, W, H)
    cw, ch = x1c - x0c, y1c - y0c
    if cw <= 2 or ch <= 2:
        return
    lw = max(1, int(round(W / 1300)))
    for i in range(n):
        a, b, c, e = S[i, 0], S[i, 1], S[i, 2], S[i, 3]
        speed = H * (1.5 + 0.8 * c)
        ln = H * (0.03 + 0.03 * e) * (0.6 if clip else 1.0)
        span = ch + ln
        y = (b * span + speed * t) % span + y0c - ln
        x = x0c + a * (cw + ln * 0.3) - ln * 0.15 + (y - y0c) * 0.18
        v = int(70 + 70 * e)
        col = (v, v + 6, v + 18)
        ya, yb = max(y0c, y), min(y1c, y + ln)
        if yb <= ya:
            continue
        xa, xb = x + (ya - y) * 0.18, x + (yb - y) * 0.18
        if clip and not (x0c <= xa <= x1c):
            continue
        d.line((xa, ya, xb, yb), fill=col, width=lw)
    if ground_y is not None and wet_splash and clip is None:
        rng = np.random.default_rng(int(t * 30) + 11)
        for _ in range(int(14 * W / 1920 * intensity)):
            x = rng.random() * W
            r = W / 1920 * (3 + 5 * rng.random())
            d.arc((x - r * 2, ground_y - r, x + r * 2, ground_y + r * 0.6), 190, 350, fill=(110, 116, 128), width=lw)


def _snow(img, t, clip=None):
    W, H = img.size
    n = int(130 * W / 1920 * (1 if clip is None else 0.4))
    S = _seeds("snow", n)
    d = ImageDraw.Draw(img)
    x0c, y0c, x1c, y1c = clip if clip else (0, 0, W, H)
    cw, ch = x1c - x0c, y1c - y0c
    for i in range(n):
        a, b, c, e, f = S[i, :5]
        sp = H * (0.05 + 0.06 * c)
        y = (b * ch + sp * t) % ch + y0c
        x = x0c + (a * cw + math.sin(t * (0.6 + f) + i) * W * 0.012) % cw
        r = W / 1920 * (1.6 + 2.6 * e)
        v = int(150 + 80 * e)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(v, v, v + 6))


def _leaves(img, t):
    W, H = img.size
    S = _seeds("leaves", 12)
    d = ImageDraw.Draw(img)
    for i in range(12):
        a, b, c, e, f, g = S[i]
        period = 9 + 6 * c
        u = ((t / period) + b) % 1.0
        y = -0.05 * H + u * H * 1.0
        x = (a * W + math.sin(t * (0.8 + f) + i) * W * 0.05 + u * W * 0.08 * (1 if g > 0.5 else -1)) % W
        ang = t * (2 + 3 * e) + i
        r = W / 1920 * (7 + 4 * e)
        dx, dy = math.cos(ang) * r, math.sin(ang) * r * 0.45
        col = (int(120 + 50 * e), int(78 + 30 * e), 48)
        d.polygon([(x - dx, y - dy), (x + dy * 0.6, y - dx * 0.25), (x + dx, y + dy), (x - dy * 0.6, y + dx * 0.25)], fill=col)


@lru_cache(maxsize=4)
def _bokeh_sprite(px):
    s = max(6, int(px))
    im = Image.new("L", (s * 4, s * 4), 0)
    ImageDraw.Draw(im).ellipse((s, s, s * 3, s * 3), fill=255)
    return im.filter(ImageFilter.GaussianBlur(s * 0.45))


def _specks(img, t, col=(255, 196, 128)):
    W, H = img.size
    S = _seeds("specks", 26)
    for i in range(26):
        a, b, c, e, f, g = S[i]
        period = 14 + 10 * c
        u = ((t / period) + b) % 1.0
        y = H * (1.05 - u * 1.1)
        x = a * W + math.sin(t * 0.35 + i * 1.7) * W * 0.03
        spr = _bokeh_sprite(W / 1920 * (4 + 7 * e))
        alpha = (0.18 + 0.3 * f) * math.sin(math.pi * u)
        m = spr.point(lambda v, k=alpha: int(v * k))
        img.paste(col, (int(x - spr.width / 2), int(y - spr.height / 2)), m)


@lru_cache(maxsize=4)
def _fog_tex(W, H):
    rng = np.random.default_rng(5)
    small = (rng.random((max(4, H // 40), max(8, W // 20))) * 255).astype(np.uint8)
    im = Image.fromarray(small).resize((W * 2, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(W / 60))
    arr = np.asarray(im, np.float32)
    ys = np.linspace(0, 1, H)[:, None]
    band = np.clip((ys - 0.45) / 0.35, 0, 1) ** 1.3
    return Image.fromarray(np.clip(arr * band * 0.42, 0, 255).astype(np.uint8))


def _fog(img, t):
    W, H = img.size
    tex = _fog_tex(W, H)
    off = int((t * W * 0.015) % W)
    m = tex.crop((off, 0, off + W, H))
    img.paste((150, 158, 172), (0, 0), m)


@lru_cache(maxsize=4)
def _sunrise_tex(W, H, ground_frac):
    ys = np.linspace(0, 1, H)[:, None]
    xs = np.linspace(-1, 1, W)[None, :]
    g = np.exp(-(((ys - ground_frac) / 0.22) ** 2)) * (ys < ground_frac + 0.02) * (1 - 0.35 * xs**2)
    g += 0.35 * np.exp(-(((ys - ground_frac) / 0.5) ** 2)) * (ys < ground_frac)
    col = np.array([255, 150, 90], np.float32)
    return Image.fromarray(np.clip(g[..., None] * col * 0.42, 0, 255).astype(np.uint8))


def _sunrise(img, progress, ground_frac):
    W, H = img.size
    tex = _sunrise_tex(W, H, round(ground_frac, 3))
    k = 0.25 + 0.75 * progress
    img.paste(ImageChops.add(img, tex.point(lambda v: int(v * k))))


def _dust(img, t):
    W, H = img.size
    S = _seeds("dust", 16)
    d = ImageDraw.Draw(img)
    for i in range(16):
        a, b, c, e, f, g = S[i]
        x = (a * W + t * W * 0.006 * (0.5 + c) + math.sin(t * 0.2 + i) * W * 0.01) % W
        y = (b * H - t * H * 0.004 * (0.4 + e)) % H
        r = W / 1920 * (1.0 + 1.6 * f)
        v = int(55 + 45 * g * (0.6 + 0.4 * math.sin(t * 0.7 + i)))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(v, v, v + 4))


def _fireflies(img, t, col=(200, 255, 140)):
    """Slow wandering points that blink on and off."""
    W, H = img.size
    S = _seeds("fireflies", 22)
    for i in range(22):
        a, b, c, e, f, g = S[i]
        x = (a * W + math.sin(t * (0.21 + 0.2 * c) + i) * W * 0.06) % W
        y = H * (0.25 + 0.6 * b) + math.sin(t * (0.33 + 0.2 * e) + i * 2.1) * H * 0.05
        blink = max(0.0, math.sin(t * (0.9 + 0.8 * f) + i * 1.3)) ** 2
        if blink < 0.03:
            continue
        spr = _bokeh_sprite(W / 1920 * (5 + 5 * g))
        m = spr.point(lambda v, k=0.75 * blink: int(v * k))
        img.paste(col, (int(x - spr.width / 2), int(y - spr.height / 2)), m)


@lru_cache(maxsize=4)
def _rays_tex(W, H):
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    ang = np.arctan2(ys + H * 0.25, xs - W * 0.15)
    beams = (np.sin(ang * 26.0) * 0.5 + 0.5) ** 6 + 0.6 * (np.sin(ang * 11.0 + 1.7) * 0.5 + 0.5) ** 8
    fall = np.clip(1.0 - np.hypot(xs - W * 0.15, ys + H * 0.25) / (W * 1.25), 0, 1) ** 1.6
    return Image.fromarray(np.clip(beams * fall * 120, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(W / 300))


def _rays(img, t, col=(255, 226, 170)):
    """God rays from the upper left, gently breathing."""
    W, H = img.size
    tex = _rays_tex(W, H)
    k = 0.7 + 0.3 * math.sin(t * 0.4)
    img.paste(col, (0, 0), tex.point(lambda v: int(v * k)))


def _motes(img, t):
    """Dust visible in a lit room (stronger than the ever-present _dust)."""
    W, H = img.size
    S = _seeds("motes", 60)
    d = ImageDraw.Draw(img)
    for i in range(60):
        a, b, c, e, f, g = S[i]
        x = (a * W + t * W * 0.01 * (0.3 + c) + math.sin(t * 0.3 + i) * W * 0.015) % W
        y = (b * H + t * H * 0.006 * (0.2 + e)) % H
        r = W / 1920 * (1.2 + 2.2 * f)
        v = int(90 + 80 * g * (0.6 + 0.4 * math.sin(t * 0.9 + i)))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(v, int(v * 0.92), int(v * 0.8)))


def apply(img, weather, t, progress, windows_screen, exterior, ground_y):
    """Draw atmosphere for one frame. windows_screen: window rects in screen px (indoor rain/snow)."""
    if weather in ("rain", "heavy_rain"):
        inten = 2.0 if weather == "heavy_rain" else 1.0
        if exterior:
            _rain(img, t, inten, ground_y=ground_y)
        else:
            for r in windows_screen:
                _rain(img, t, inten, clip=tuple(int(v) for v in r))
    elif weather == "snow":
        if exterior:
            _snow(img, t)
        else:
            for r in windows_screen:
                _snow(img, t, clip=tuple(int(v) for v in r))
    elif weather == "leaves" and exterior:
        _leaves(img, t)
    elif weather == "specks":
        _specks(img, t)
    elif weather == "fog":
        _fog(img, t)
    elif weather == "sunrise":
        _sunrise(img, progress, ground_y / img.height)
        _specks(img, t, col=(255, 206, 150))
    elif weather == "fireflies":
        _fireflies(img, t)
    elif weather == "rays":
        _rays(img, t)
        _specks(img, t, col=(255, 220, 170))
    elif weather == "dust":
        _motes(img, t)
    _dust(img, t)
