"""Small DSP toolkit: noise colours, filters, envelopes, reverb, panning."""

from __future__ import annotations

from functools import lru_cache

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

from .common import SR


def t_axis(dur):
    return np.arange(int(dur * SR), dtype=np.float32) / SR


def white(n, rng):
    return rng.standard_normal(n).astype(np.float32)


def pink(n, rng):
    x = white(n, rng)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    f[0] = f[1] if n > 1 else 1
    X = X / np.sqrt(f)
    y = np.fft.irfft(X, n).astype(np.float32)
    return y / (np.std(y) + 1e-9)


def brown(n, rng):
    x = np.cumsum(white(n, rng)) * 0.02
    x = x - lp(x, 8)
    return (x / (np.std(x) + 1e-9)).astype(np.float32)


@lru_cache(maxsize=512)
def _sos(kind, f1, f2, order):
    nyq = SR / 2
    if kind == "bp":
        lo, hi = max(10.0, f1), min(nyq * 0.98, f2)
        return butter(order, [lo / nyq, hi / nyq], btype="band", output="sos")
    f = min(nyq * 0.98, max(5.0, f1))
    return butter(order, f / nyq, btype="low" if kind == "lp" else "high", output="sos")


def lp(x, f, order=2):
    return sosfilt(_sos("lp", float(round(f, 1)), 0.0, order), x).astype(np.float32)


def hp(x, f, order=2):
    return sosfilt(_sos("hp", float(round(f, 1)), 0.0, order), x).astype(np.float32)


def bp(x, f1, f2, order=2):
    return sosfilt(_sos("bp", float(round(f1, 1)), float(round(f2, 1)), order), x).astype(np.float32)


def reson(x, f, q=8.0):
    bw = f / q
    return bp(x, f - bw / 2, f + bw / 2, 1)


def expdec(n, tau, delay=0):
    t = np.arange(n, dtype=np.float32) / SR
    e = np.exp(-np.maximum(0, t - delay) / max(tau, 1e-4))
    e[t < delay] = 0
    return e.astype(np.float32)


def adsr(n, a, d, s, r):
    e = np.ones(n, np.float32) * s
    na, nd, nr = int(a * SR), int(d * SR), int(r * SR)
    na = min(na, n)
    e[:na] = np.linspace(0, 1, na, dtype=np.float32) if na else e[:na]
    nd2 = min(nd, max(0, n - na))
    if nd2:
        e[na : na + nd2] = np.linspace(1, s, nd2, dtype=np.float32)
    nr = min(nr, n)
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr, dtype=np.float32)
    return e


def fade(x, fi=0.005, fo=0.02):
    x = x.copy()
    a, b = int(fi * SR), int(fo * SR)
    if a and a < len(x):
        x[:a] *= np.linspace(0, 1, a, dtype=np.float32)[:, None] if x.ndim == 2 else np.linspace(0, 1, a, dtype=np.float32)
    if b and b < len(x):
        x[-b:] *= np.linspace(1, 0, b, dtype=np.float32)[:, None] if x.ndim == 2 else np.linspace(1, 0, b, dtype=np.float32)
    return x


def smooth_rand(n, rate, rng):
    """Smooth random envelope 0..1 varying at ~rate Hz."""
    k = max(2, int(n / SR * rate) + 2)
    pts = rng.random(k)
    return np.interp(np.linspace(0, k - 1, n), np.arange(k), pts).astype(np.float32)


def place(dst, src, start):
    """Add src (n,) or (n,2) into dst (N,2) at sample start, clipped to bounds."""
    if src.ndim == 1:
        src = np.stack([src, src], 1)
    a = max(0, start)
    b = min(len(dst), start + len(src))
    if b > a:
        dst[a:b] += src[a - start : b - start]


def pan_st(x, pan):
    """Equal-power pan of mono x; pan -1..1."""
    if x.ndim == 2:
        return x
    th = (pan + 1) * np.pi / 4
    return np.stack([x * np.cos(th), x * np.sin(th)], 1).astype(np.float32) * 1.4142


def db(v):
    return 10 ** (v / 20)


@lru_cache(maxsize=8)
def impulse(kind):
    """Stereo reverb impulse responses for each acoustic space."""
    rng = np.random.default_rng({"room": 1, "hall": 2, "outdoor": 3, "music": 4, "cinema": 5}[kind])
    spec = {
        "room": (0.45, 5200, 0.012),
        "hall": (1.5, 4200, 0.02),
        "outdoor": (0.35, 3000, 0.03),
        "music": (2.8, 5600, 0.018),
        "cinema": (2.0, 4000, 0.015),
    }[kind]
    dur, cut, pre = spec
    n = int(dur * 1.6 * SR)
    out = []
    for _ch in range(2):
        x = white(n, rng) * expdec(n, dur / 6.9)
        x = lp(x, cut, 2)
        x[: int(pre * SR)] = 0
        # sparse early reflections
        for _ in range(8):
            k = int(rng.uniform(pre, pre + 0.06) * SR)
            if k < n:
                x[k] += rng.uniform(0.2, 0.6) * (1 if rng.random() > 0.5 else -1)
        out.append(x / (np.sqrt(np.sum(x**2)) + 1e-9))
    return np.stack(out, 1).astype(np.float32)


WET = {"room": 0.18, "hall": 0.32, "outdoor": 0.08, "none": 0.0, "music": 0.4, "cinema": 0.3}


def reverb(x, kind, wet=None, pan=0.0):
    """x mono or stereo -> stereo: panned dry signal + centred reverb tail (appended)."""
    dry = x if x.ndim == 2 else pan_st(x, pan)
    if kind == "none":
        return dry
    w = WET[kind] if wet is None else wet
    if w <= 0:
        return dry
    ir = impulse(kind)
    mono = x if x.ndim == 1 else x.mean(axis=1)
    L = fftconvolve(mono, ir[:, 0])
    R = fftconvolve(mono, ir[:, 1])
    out = np.stack([L, R], 1).astype(np.float32) * w
    out[: len(dry)] += dry * (1 - w * 0.5)
    return out
