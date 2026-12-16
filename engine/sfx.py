"""Procedural sound-effect library. Every sound is synthesised from noise and oscillators,
with per-hit random variation so repeated sounds (footsteps, beeps) never sound identical.
Each recipe: f(rng, **params) -> mono (n,) or stereo (n,2) float32 at 48 kHz, peak ~0.3-0.9."""

from __future__ import annotations

import numpy as np

from .common import SR
from .dsp import adsr, bp, brown, expdec, fade, hp, lp, pink, reson, smooth_rand, t_axis, white

REG = {}


def sound(name, gain=0.0, align="start"):
    def deco(f):
        REG[name] = (f, gain, align)
        return f

    return deco


def _n(d):
    return max(1, int(d * SR))


def S(*xs):
    """Sum arrays of different lengths (zero-padded)."""
    n = max(len(x) for x in xs)
    out = np.zeros((n,) + xs[0].shape[1:], np.float32)
    for x in xs:
        out[: len(x)] += x
    return out


def _norm(x, peak):
    m = float(np.max(np.abs(x))) if x.size else 0
    return (x * (peak / m)).astype(np.float32) if m > 0 else x.astype(np.float32)


def _jit(rng, v, pct=0.1):
    return v * (1 + rng.uniform(-pct, pct))


def _tone(f, dur, rng=None, tau=None, partials=((1, 1.0),), phase=0.0):
    t = t_axis(dur)
    x = np.zeros_like(t)
    for k, a in partials:
        x += a * np.sin(2 * np.pi * f * k * t + phase * k)
    if tau:
        x *= np.exp(-t / tau)
    return x.astype(np.float32)


def _burst(rng, dur, f1, f2, tau, order=2):
    n = _n(dur)
    return bp(white(n, rng), f1, f2, order) * expdec(n, tau)


def _mix(*parts):
    n = max(len(p[1]) + _n(p[0]) for p in parts)
    out = np.zeros(n, np.float32)
    for off, x in parts:
        a = _n(off) if off else 0
        out[a : a + len(x)] += x
    return out


def _thump(rng, f=80, dur=0.12, tau=0.04):
    t = t_axis(dur)
    fr = f * (1 + 0.5 * np.exp(-t / 0.01))
    ph = 2 * np.pi * np.cumsum(fr) / SR
    return (np.sin(ph) * np.exp(-t / tau)).astype(np.float32) + lp(white(len(t), rng), 600) * expdec(len(t), 0.008) * 0.6


def _creak(rng, dur, f0, f1, res=(300, 700, 1500), q=7.0, rate_jit=0.25):
    """Stick-slip friction: an impulse train with a gliding, jittery rate through resonances."""
    n = _n(dur)
    rate = np.linspace(f0, f1, n) * (1 + rate_jit * (smooth_rand(n, 12, rng) - 0.5))
    ph = np.cumsum(rate) / SR
    imp = np.zeros(n, np.float32)
    idx = np.flatnonzero(np.diff(np.floor(ph)) > 0)
    imp[idx] = rng.uniform(0.5, 1.0, idx.size)
    y = sum(reson(imp, f * _jit(rng, 1, 0.08), q) * (1.0 / (i + 1)) for i, f in enumerate(res))
    env = adsr(n, 0.04, 0.05, 0.85, 0.12) * (0.6 + 0.4 * smooth_rand(n, 6, rng))
    return (y * env).astype(np.float32)


def _cloth(rng, dur, f1=1400, f2=6500):
    n = _n(dur)
    env = smooth_rand(n, 22, rng) ** 2 * adsr(n, 0.05, 0.05, 1.0, 0.12)
    return bp(white(n, rng), f1, f2) * env


def _breath(rng, dur, f1, f2, rise=True, shaky=0.0):
    n = _n(dur)
    env = adsr(n, dur * (0.55 if rise else 0.1), dur * 0.2, 0.7, dur * (0.3 if rise else 0.6))
    if shaky:
        env *= 1 - shaky * (0.5 + 0.5 * np.sin(2 * np.pi * rng.uniform(7, 10) * t_axis(dur)))
    x = bp(pink(n, rng), f1, f2)
    return (x * env).astype(np.float32)


def _metal(rng, f0, dur, ratios=(1, 2.32, 4.25, 6.63), taus=(0.4, 0.2, 0.12, 0.07)):
    t = t_axis(dur)
    x = np.zeros_like(t)
    for r, tau in zip(ratios, taus):
        x += np.sin(2 * np.pi * f0 * r * _jit(rng, 1, 0.01) * t + rng.uniform(0, 6)) * np.exp(-t / tau) / r**0.4
    return (x + hp(white(len(t), rng), 3000) * expdec(len(t), 0.002) * 0.6).astype(np.float32)


# ------------------------------------------------------------------ footsteps & body
@sound("footstep", -8)
def footstep(rng, surface="wood", run=False, idx=0, **_):
    k = 1.25 if run else 1.0
    if surface == "wood":
        heel = S(
            _burst(rng, 0.09, 140, 2600, 0.018),
            _thump(rng, _jit(rng, 95), 0.1, 0.03) * 0.8,
            reson(_burst(rng, 0.08, 150, 900, 0.03), _jit(rng, 300), 6) * 0.8,
        )
    elif surface == "tile":
        heel = S(_burst(rng, 0.06, 900, 7000, 0.007) * 1.2, _thump(rng, _jit(rng, 120), 0.08, 0.02) * 0.6)
    elif surface == "concrete":
        heel = S(_burst(rng, 0.07, 400, 5500, 0.012), _thump(rng, _jit(rng, 100), 0.08, 0.025) * 0.5)
        grit = np.zeros(_n(0.08), np.float32)
        for _ in range(12):
            a = int(rng.uniform(0, 0.06) * SR)
            grit[a : a + 40] += hp(white(40, rng), 3000) * rng.uniform(0.1, 0.3)
        heel = _mix((0, heel), (0.005, grit))
    elif surface == "grass":
        n = _n(0.16)
        heel = lp(bp(white(n, rng), 500, 4500), 3500) * (smooth_rand(n, 60, rng) ** 2) * expdec(n, 0.05) * 1.6
        heel = S(heel, _thump(rng, 80, 0.1, 0.03) * 0.4)
    elif surface == "gravel":
        n = _n(0.14)
        heel = np.zeros(n, np.float32)
        for _ in range(45):
            a = int(rng.uniform(0, 0.1) * SR)
            g = bp(white(60, rng), 1500, 8000) * rng.uniform(0.2, 1.0)
            heel[a : a + 60] += g[: max(0, min(60, n - a))]
        heel *= expdec(n, 0.06)
    else:  # wet
        heel = S(_thump(rng, 90, 0.09, 0.025) * 0.7, _burst(rng, 0.16, 900, 6000, 0.045) * 1.3)
        for _ in range(3):
            heel = _mix((0, heel), (rng.uniform(0.03, 0.1), _tone(rng.uniform(2200, 4200), 0.02, tau=0.006) * 0.25))
    toe = heel[: _n(0.06)] * 0.45
    x = _mix((0, heel), (rng.uniform(0.06, 0.09) / k, toe))
    return _norm(x, 0.45 * k * _jit(rng, 1, 0.15))


@sound("cloth_small", -10)
def cloth_small(rng, **_):
    return _norm(_cloth(rng, rng.uniform(0.25, 0.4)), 0.3)


@sound("hug", -6)
def hug(rng, **_):
    x = _mix((0, _cloth(rng, 0.9)), (0.35, _breath(rng, 0.9, 300, 2500, rise=False) * 0.6))
    return _norm(x, 0.35)


def _seat_creak(rng, seat):
    if seat == "bench":
        return _creak(rng, 0.35, 30, 55, (240, 560, 1300), 8)
    if seat == "chair":
        return _creak(rng, 0.3, 40, 70, (420, 950, 2100), 9)
    if seat == "office":
        return S(_creak(rng, 0.25, 60, 90, (700, 1600, 3200), 10) * 0.7, _breath(rng, 0.3, 2000, 7000, False) * 0.2)
    if seat == "bed":
        return _creak(rng, 0.4, 15, 25, (800, 1900), 14) * 0.6
    return np.zeros(_n(0.1), np.float32)


@sound("sit_down", -5)
def sit_down(rng, seat="chair", **_):
    x = _mix((0, _cloth(rng, 0.4) * 0.5), (0.12, _thump(rng, 70, 0.14, 0.05)), (0.14, _seat_creak(rng, seat) * 0.6))
    return _norm(x, 0.5)


@sound("stand_up", -6)
def stand_up(rng, seat="chair", **_):
    x = _mix((0, _seat_creak(rng, seat) * 0.6), (0.05, _cloth(rng, 0.45) * 0.5))
    return _norm(x, 0.4)


@sound("knees_down", -3)
def knees_down(rng, **_):
    x = _mix((0, _cloth(rng, 0.35) * 0.4), (0.06, _thump(rng, 75, 0.15, 0.05)), (0.16, _thump(rng, 70, 0.15, 0.045) * 0.8))
    return _norm(x, 0.6)


@sound("sit_floor", -4)
def sit_floor(rng, **_):
    return _norm(_mix((0, _cloth(rng, 0.5) * 0.4), (0.15, _thump(rng, 65, 0.18, 0.06))), 0.55)


@sound("lie_down", -5)
def lie_down(rng, bed=False, **_):
    x = _mix((0, _cloth(rng, 0.9) * 0.5), (0.3, _thump(rng, 60, 0.2, 0.07) * (0.5 if bed else 1.0)))
    if bed:
        x = _mix((0, x), (0.32, _creak(rng, 0.5, 12, 20, (800, 1900), 14) * 0.3))
    return _norm(x, 0.5)


@sound("thud_soft", -4)
def thud_soft(rng, **_):
    return _norm(_thump(rng, 90, 0.15, 0.04), 0.5)


# ------------------------------------------------------------------ human voice-less sounds
@sound("sigh", -6)
def sigh(rng, **_):
    inh = _breath(rng, 0.55, 700, 3500, rise=True) * 0.5
    exh = _breath(rng, 1.2, 250, 1800, rise=False)
    n = len(exh)
    exh = exh * (0.6 + 0.4 * np.exp(-t_axis(n / SR) / 0.5))
    return _norm(_mix((0, inh), (0.62, exh)), 0.4)


@sound("breath", -9)
def breath(rng, **_):
    return _norm(_mix((0, _breath(rng, 0.7, 600, 3200) * 0.6), (0.8, _breath(rng, 0.9, 300, 2000, False))), 0.3)


@sound("sniff", -10)
def sniff(rng, **_):
    a = _breath(rng, 0.11, 1800, 7000, rise=True)
    return _norm(_mix((0, a), (rng.uniform(0.15, 0.2), a * 0.8)), 0.3)


@sound("sob_catch", -9)
def sob_catch(rng, **_):
    parts = []
    t = 0.0
    for _i in range(int(rng.integers(3, 5))):
        parts.append((t, _breath(rng, rng.uniform(0.09, 0.13), 900, 4200, True, shaky=0.6) * rng.uniform(0.7, 1.0)))
        t += rng.uniform(0.13, 0.17)
    parts.append((t + 0.05, _breath(rng, 0.8, 300, 2200, False, shaky=0.5) * 0.8))
    return _norm(_mix(*parts), 0.32)


@sound("sob", -7)
def sob(rng, **_):
    return _norm(
        _mix((0, _breath(rng, 0.8, 800, 4000, True, shaky=0.8)), (0.85, _breath(rng, 1.0, 300, 2400, False, shaky=0.6))), 0.35
    )


@sound("cough", -5)
def cough(rng, n=2, **_):
    parts, t = [], 0.0
    for i in range(int(n)):
        d = rng.uniform(0.16, 0.24)
        m = _n(d)
        tt = t_axis(d)
        burst = bp(white(m, rng), 250, 3800)
        burst = S(reson(burst, rng.uniform(450, 600), 3) * 1.4, reson(burst, rng.uniform(1300, 1700), 4), burst * 0.3)
        glott = lp((np.sin(2 * np.pi * rng.uniform(110, 140) * tt) > 0.6).astype(np.float32), 900) * np.exp(-tt / 0.04) * 0.5
        env = np.minimum(1, tt / 0.006) * np.exp(-tt / 0.07)
        parts.append((t, (S(burst, glott) * env).astype(np.float32) * (1.0 - 0.25 * i)))
        t += rng.uniform(0.3, 0.42)
    return _norm(_mix(*parts), 0.55)


@sound("gasp", -6)
def gasp(rng, **_):
    return _norm(_breath(rng, 0.32, 800, 5200, rise=True) * adsr(_n(0.32), 0.02, 0.1, 0.8, 0.1), 0.45)


@sound("heartbeat", -2)
def heartbeat(rng, beats=4, bpm=70, **_):
    parts = []
    for i in range(beats):
        t = i * 60 / bpm
        parts.append((t, _thump(rng, 52, 0.18, 0.05)))
        parts.append((t + 0.16, _thump(rng, 62, 0.15, 0.04) * 0.7))
    return _norm(lp(_mix(*parts), 300), 0.7)


# ------------------------------------------------------------------ phone & devices
def _marimba(rng, midi, dur=0.35):
    f = 440 * 2 ** ((midi - 69) / 12)
    t = t_axis(dur)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.18) + 0.35 * np.sin(2 * np.pi * f * 3.98 * t) * np.exp(-t / 0.03)
    return x.astype(np.float32)


@sound("phone_ring", -6)
def phone_ring(rng, dur=4.0, **_):
    pat = [76, 71, 68, 71, 76, 78, 76, 71]
    parts, t = [], 0.0
    while t < dur - 0.3:
        for m in pat:
            if t >= dur - 0.2:
                break
            parts.append((t, _marimba(rng, m)))
            t += 0.13
        t += 0.65
    x = _mix(*parts) if parts else np.zeros(_n(0.1), np.float32)
    x = np.tanh(bp(x, 450, 5500) * 2.2)
    return _norm(fade(x, 0.002, 0.05), 0.5)


@sound("phone_vibrate", -6)
def phone_vibrate(rng, dur=3.0, surface=True, **_):
    t = t_axis(dur)
    gate = ((t % 0.8) < 0.45).astype(np.float32)
    gate = lp(gate, 40)
    motor = np.tanh(3 * np.sin(2 * np.pi * 165 * t + 0.3 * np.sin(2 * np.pi * 7 * t)))
    x = lp(motor, 1200) * gate * 0.5
    if surface:
        x += bp(white(len(t), rng), 700, 3500) * (0.5 + 0.5 * np.sin(2 * np.pi * 165 * t)) * gate * 0.7
    return _norm(x, 0.45)


@sound("notification", -8)
def notification(rng, **_):
    a = _tone(1046.5, 0.45, tau=0.2, partials=((1, 1), (2, 0.3), (3, 0.08)))
    b = _tone(1568, 0.6, tau=0.25, partials=((1, 1), (2, 0.3), (3, 0.08)))
    return _norm(_mix((0, a), (0.11, b)), 0.4)


@sound("phone_handle", -10)
def phone_handle(rng, **_):
    return _norm(_mix((0, _burst(rng, 0.03, 1500, 6000, 0.004)), (0.04, _cloth(rng, 0.25) * 0.5)), 0.3)


@sound("phone_drop", -3)
def phone_drop(rng, **_):
    hit = lambda a: S(_burst(rng, 0.06, 300, 4000, 0.01) * a, _thump(rng, 160, 0.05, 0.01) * a * 0.5)
    return _norm(_mix((0, hit(1.0)), (0.13, hit(0.4)), (0.21, hit(0.18))), 0.6)


@sound("typing", -8)
def typing(rng, dur=2.0, **_):
    parts, t = [], 0.0
    while t < dur:
        if rng.random() < 0.06:
            t += rng.uniform(0.25, 0.6)
            continue
        space = rng.random() < 0.12
        k = _burst(rng, 0.03, 600 if space else 1800, 4500 if space else 8000, 0.006 if not space else 0.01)
        k = S(k, reson(_burst(rng, 0.03, 300, 3000, 0.01), rng.uniform(900, 1700), 5) * 0.6)
        parts.append((t, k * rng.uniform(0.6, 1.0)))
        t += rng.uniform(0.06, 0.17)
    return _norm(_mix(*parts), 0.35)


@sound("monitor_beep", -10)
def monitor_beep(rng, **_):
    t = t_axis(0.12)
    x = np.sin(2 * np.pi * 960 * t) + 0.18 * np.sin(2 * np.pi * 2880 * t)
    return _norm((x * adsr(len(t), 0.004, 0.01, 0.9, 0.03)).astype(np.float32), 0.35)


@sound("flatline", -10)
def flatline(rng, dur=6.0, **_):
    t = t_axis(dur)
    x = np.sin(2 * np.pi * 960 * t) + 0.18 * np.sin(2 * np.pi * 2880 * t)
    env = adsr(len(t), 0.005, 0.0, 1.0, 0.01)
    env *= np.clip((dur - t) / 2.0, 0, 1)
    return _norm((x * env).astype(np.float32), 0.3)


# ------------------------------------------------------------------ paper, money, small objects
def _crinkle(rng, dur, f1=1800, density=900):
    n = _n(dur)
    x = np.zeros(n, np.float32)
    k = int(dur * density)
    env = smooth_rand(n, 9, rng) * adsr(n, 0.03, 0.05, 1.0, 0.1)
    for _ in range(k):
        a = int(rng.uniform(0, dur - 0.006) * SR)
        ln = int(rng.uniform(0.001, 0.005) * SR)
        x[a : a + ln] += white(ln, rng) * rng.uniform(0.1, 1.0) * env[a]
    return hp(x, f1)


@sound("paper", -7)
def paper(rng, **_):
    return _norm(_crinkle(rng, rng.uniform(0.45, 0.65)), 0.4)


@sound("paper_soft", -10)
def paper_soft(rng, **_):
    return _norm(lp(_crinkle(rng, 0.5, 1200, 500), 5000), 0.3)


@sound("paper_fall", -9)
def paper_fall(rng, **_):
    return _norm(_mix((0, lp(_crinkle(rng, 0.4, 1500, 300), 4000) * 0.6), (0.35, _burst(rng, 0.05, 300, 3000, 0.015))), 0.3)


@sound("pen_write", -10)
def pen_write(rng, dur=1.6, **_):
    n = _n(dur)
    strokes = (np.sin(2 * np.pi * rng.uniform(5, 8) * t_axis(dur)) > 0.1).astype(np.float32)
    x = bp(white(n, rng), 2500, 7000) * lp(strokes, 30) * smooth_rand(n, 4, rng)
    return _norm(x, 0.25)


@sound("coins", -6)
def coins(rng, **_):
    parts = [(rng.uniform(0, 0.6), _metal(rng, rng.uniform(2400, 4200), 0.5) * rng.uniform(0.3, 1.0)) for _ in range(9)]
    return _norm(_mix(*parts), 0.5)


@sound("cash", -8)
def cash(rng, **_):
    parts = [(i * rng.uniform(0.11, 0.15), _crinkle(rng, 0.07, 2500, 1500)) for i in range(5)]
    return _norm(_mix(*parts), 0.35)


@sound("ring_tink", -12)
def ring_tink(rng, **_):
    return _norm(_metal(rng, 3400, 0.4, taus=(0.25, 0.12, 0.06, 0.04)), 0.25)


@sound("ring_drop", -4)
def ring_drop(rng, **_):
    parts, t, a, gap = [], 0.0, 1.0, 0.24
    while a > 0.05:
        parts.append((t, _metal(rng, _jit(rng, 3300, 0.03), 0.35, taus=(0.18, 0.1, 0.05, 0.03)) * a))
        t += gap
        gap *= 0.68
        a *= 0.66
    roll = bp(white(_n(0.5), rng), 3000, 9000) * (np.sin(2 * np.pi * 34 * t_axis(0.5)) > 0.6) * expdec(_n(0.5), 0.2) * 0.15
    parts.append((t, roll))
    return _norm(_mix(*parts), 0.55)


@sound("keys", -8)
def keys(rng, **_):
    parts = [
        (rng.uniform(0, 0.3), _metal(rng, rng.uniform(2500, 5200), 0.25, taus=(0.12, 0.08, 0.05, 0.03)) * rng.uniform(0.3, 1))
        for _ in range(10)
    ]
    return _norm(_mix(*parts), 0.35)


@sound("keys_drop", -5)
def keys_drop(rng, **_):
    return _norm(_mix((0, _thump(rng, 180, 0.05, 0.01) * 0.5), (0.0, keys(rng))), 0.5)


@sound("pill_rattle", -10)
def pill_rattle(rng, **_):
    parts = [(rng.uniform(0, 0.35), _burst(rng, 0.01, 2000, 7000, 0.002) * rng.uniform(0.3, 1)) for _ in range(30)]
    return _norm(_mix(*parts), 0.3)


@sound("pill_drop", -6)
def pill_drop(rng, **_):
    return _norm(_mix((0, _burst(rng, 0.05, 300, 3500, 0.01)), (0.02, pill_rattle(rng))), 0.45)


@sound("flowers_drop", -9)
def flowers_drop(rng, **_):
    return _norm(_mix((0, paper_soft(rng)), (0.1, _thump(rng, 120, 0.08, 0.02) * 0.4)), 0.3)


@sound("glass_down", -6)
def glass_down(rng, **_):
    clink = _metal(rng, 2150, 0.5, ratios=(1, 1.58, 2.42, 3.3), taus=(0.25, 0.15, 0.1, 0.06))
    return _norm(_mix((0, _thump(rng, 140, 0.06, 0.015) * 0.5), (0.003, clink * 0.6)), 0.45)


@sound("cup_down", -7)
def cup_down(rng, **_):
    c = _metal(rng, 1250, 0.25, ratios=(1, 2.3, 3.9), taus=(0.08, 0.05, 0.03))
    return _norm(_mix((0, _thump(rng, 160, 0.06, 0.015)), (0.002, c * 0.4)), 0.45)


@sound("glass_break", -3)
def glass_break(rng, **_):
    parts = [(0, _burst(rng, 0.25, 1500, 12000, 0.05) * 1.2), (0, _thump(rng, 120, 0.1, 0.02) * 0.6)]
    for _ in range(40):
        parts.append(
            (
                rng.uniform(0.0, 0.7) ** 1.6,
                _metal(rng, rng.uniform(3000, 9000), 0.2, taus=(0.06, 0.04, 0.02, 0.015)) * rng.uniform(0.1, 0.6),
            )
        )
    return _norm(_mix(*parts), 0.7)


@sound("chair_scrape", -6)
def chair_scrape(rng, **_):
    return _norm(
        S(
            _creak(rng, 0.55, 130, 190, (600, 1300, 2600), 5, 0.4),
            bp(white(_n(0.55), rng), 300, 1500) * adsr(_n(0.55), 0.05, 0.1, 0.8, 0.1) * 0.15,
        ),
        0.45,
    )


@sound("knock_one", -2)
def knock_one(rng, **_):
    t = t_axis(0.25)
    x = (
        np.sin(2 * np.pi * _jit(rng, 180, 0.05) * t) * np.exp(-t / 0.07)
        + 0.6 * np.sin(2 * np.pi * _jit(rng, 420, 0.05) * t) * np.exp(-t / 0.035)
        + 0.35 * np.sin(2 * np.pi * _jit(rng, 960, 0.05) * t) * np.exp(-t / 0.02)
    )
    x = S(x.astype(np.float32), _burst(rng, 0.02, 800, 5000, 0.003) * 0.6)
    return _norm(x, 0.7 * _jit(rng, 1, 0.1))


@sound("door_knock", -2)
def door_knock(rng, **_):
    return _norm(_mix((0, knock_one(rng)), (0.33, knock_one(rng)), (0.66, knock_one(rng))), 0.7)


@sound("clock_tick", -12)
def clock_tick(rng, n=4, **_):
    return _norm(
        _mix(*[(i * 1.0, S(_burst(rng, 0.02, 2000, 6000, 0.002), _tone(3200, 0.02, tau=0.004) * 0.3)) for i in range(n)]), 0.3
    )


@sound("bag_zip", -8)
def bag_zip(rng, **_):
    n = _n(0.7)
    rate = np.linspace(40, 90, n)
    ph = np.cumsum(rate) / SR
    imp = (np.diff(np.floor(ph), prepend=0) > 0).astype(np.float32)
    return _norm(bp(imp, 1500, 7000) * adsr(n, 0.02, 0.05, 0.9, 0.05), 0.35)


@sound("bag_handle", -10)
def bag_handle(rng, **_):
    return _norm(_mix((0, _cloth(rng, 0.3)), (0.05, _creak(rng, 0.2, 60, 80, (900, 2000), 8) * 0.3)), 0.3)


@sound("light_switch", -8)
def light_switch(rng, **_):
    return _norm(S(_burst(rng, 0.03, 1500, 7000, 0.003), _tone(2400, 0.02, tau=0.003) * 0.3), 0.35)


# ------------------------------------------------------------------ doors
@sound("door_open", -4)
def door_open(rng, **_):
    latch = _mix(
        (0, _metal(rng, 2600, 0.08, taus=(0.03, 0.02, 0.01, 0.01))),
        (0.07, _metal(rng, 2300, 0.08, taus=(0.03, 0.02, 0.01, 0.01)) * 0.7),
    )
    hinge = _creak(rng, 0.85, 380, 230, (900, 1800, 3100), 10) * 0.7
    air = bp(white(_n(0.8), rng), 200, 900) * adsr(_n(0.8), 0.3, 0.1, 0.6, 0.3) * 0.15
    return _norm(_mix((0, latch * 0.6), (0.08, hinge), (0.1, air)), 0.5)


@sound("door_close", -4)
def door_close(rng, **_):
    th = S(_thump(rng, 95, 0.25, 0.07), lp(white(_n(0.25), rng), 900) * expdec(_n(0.25), 0.03) * 0.5)
    latch = _metal(rng, 2400, 0.08, taus=(0.03, 0.02, 0.01, 0.01))
    return _norm(_mix((0, th), (0.01, latch * 0.4)), 0.6)


@sound("door_slam", 0)
def door_slam(rng, **_):
    th = S(_thump(rng, 85, 0.4, 0.1) * 1.3, lp(white(_n(0.4), rng), 1400) * expdec(_n(0.4), 0.05))
    rattle = _mix(
        *[
            (0.04 + i * 0.035, _metal(rng, rng.uniform(1500, 3000), 0.08, taus=(0.03, 0.02, 0.01, 0.01)) * (0.5 - i * 0.07))
            for i in range(6)
        ]
    )
    return _norm(_mix((0, th), (0, rattle * 0.5)), 0.9)


# ------------------------------------------------------------------ world
@sound("thunder", -1)
def thunder(rng, **_):
    dur = rng.uniform(4.5, 6.0)
    n = _n(dur)
    x = lp(brown(n, rng), 260, 2) * (smooth_rand(n, 3, rng) ** 1.5)
    x *= adsr(n, 0.25, 0.6, 0.6, dur * 0.6)
    crack = lp(bp(white(_n(0.7), rng), 200, 3000) * smooth_rand(_n(0.7), 30, rng) * expdec(_n(0.7), 0.25), 2500)
    return _norm(_mix((0, x), (0.0, crack * 0.35)), 0.85)


@sound("wind_gust", -6)
def wind_gust(rng, **_):
    dur = 2.6
    n = _n(dur)
    x = pink(n, rng)
    out = np.zeros(n, np.float32)
    for f in (300, 600, 1100):
        out += bp(x, f * 0.7, f * 1.3) * (smooth_rand(n, 1.5, rng) ** 2)
    return _norm(out * adsr(n, 0.9, 0.5, 0.7, 1.0), 0.45)


@sound("car_pass", -4)
def car_pass(rng, dir="right", dur=3.4, **_):
    t = t_axis(dur + 0.6)
    tc = dur * 0.5
    x = (t - tc) / 0.55
    amp = 1 / (1 + x**2)
    dop = 1 + 0.06 * -np.tanh(x * 1.6)
    f0 = 52 * dop
    ph = 2 * np.pi * np.cumsum(f0) / SR
    eng = lp(np.tanh(2 * np.sin(ph)) + 0.5 * np.tanh(2 * np.sin(2 * ph)), 500)
    tyre = bp(pink(len(t), rng), 250, 2500)
    m = (eng * 0.5 + tyre * 0.8) * amp
    pan = np.tanh(x) * (1 if dir == "right" else -1) * 0.85
    th = (pan + 1) * np.pi / 4
    st = np.stack([m * np.cos(th), m * np.sin(th)], 1) * 1.414
    return _norm(st.astype(np.float32), 0.55)


@sound("car_horn", -10)
def car_horn(rng, **_):
    t = t_axis(0.5)
    x = sum(np.tanh(3 * np.sin(2 * np.pi * f * t)) for f in (400, 500))
    return _norm(lp(x.astype(np.float32), 1800) * adsr(len(t), 0.01, 0.05, 0.9, 0.05), 0.3)


@sound("bird", -14)
def bird(rng, **_):
    parts = []
    for i in range(int(rng.integers(2, 5))):
        d = rng.uniform(0.06, 0.12)
        tt = t_axis(d)
        f = rng.uniform(3000, 4800) + rng.uniform(800, 1800) * np.sin(np.pi * tt / d)
        parts.append(
            (i * rng.uniform(0.13, 0.2), (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / d)).astype(np.float32))
        )
    return _norm(_mix(*parts), 0.25)


@sound("church_bell", -8)
def church_bell(rng, **_):
    f0 = 196
    x = _metal(rng, f0, 5.0, ratios=(0.5, 1, 1.19, 1.5, 2, 2.5, 3), taus=(4.0, 3.0, 2.0, 1.5, 1.0, 0.6, 0.4))
    return _norm(lp(x, 2500), 0.5)


@sound("siren", -14)
def siren(rng, **_):
    t = t_axis(4.0)
    f = 700 + 300 * np.sin(2 * np.pi * 0.5 * t)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * adsr(len(t), 1.0, 0.5, 0.8, 1.5)
    return _norm(lp(x.astype(np.float32), 2500), 0.3)


def _train(rng, speed_fn, dur, horn_at=None, brake=False, pan0=0.7, pan1=-0.7):
    t = t_axis(dur)
    v = speed_fn(t)
    rumble = lp(brown(len(t), rng), 160) * (0.3 + 0.7 * v)
    hiss = bp(pink(len(t), rng), 400, 3000) * v * 0.4
    ph = np.cumsum(v * 2.6) / SR
    clk = np.zeros(len(t), np.float32)
    idx = np.flatnonzero(np.diff(np.floor(ph), prepend=0) > 0)
    for i in idx:
        for off in (0, int(0.09 * SR / max(0.3, v[i]))):
            j = i + off
            if j + 600 < len(t):
                clk[j : j + 600] += S(_thump(rng, 70, 600 / SR, 0.03), _burst(rng, 600 / SR, 400, 3000, 0.008) * 0.4)[:600] * v[i]
    x = rumble * 0.8 + hiss + clk * 0.7
    if brake:
        s0 = int((dur - 2.5) * SR)
        bt = t[s0:] - t[s0]
        sq = (
            np.sin(2 * np.pi * np.cumsum(2900 + 120 * np.sin(2 * np.pi * 6 * bt)) / SR) * adsr(len(bt), 0.4, 0.3, 0.6, 0.8) * 0.15
        )
        x[s0:] += sq.astype(np.float32)
    if horn_at is not None:
        h = train_horn(rng) * 0.8
        a = int(horn_at * SR)
        x[a : a + len(h)] += h[: max(0, len(x) - a)]
    pan = np.linspace(pan0, pan1, len(t))
    th = (pan + 1) * np.pi / 4
    st = np.stack([x * np.cos(th), x * np.sin(th)], 1) * 1.414
    return _norm(fade(st.astype(np.float32), 0.3, 1.0), 0.6)


@sound("train_horn", -6)
def train_horn(rng, **_):
    t = t_axis(1.3)
    x = sum(np.tanh(2.5 * np.sin(2 * np.pi * f * t)) for f in (311, 370, 466))
    return _norm(lp(x.astype(np.float32), 2200) * adsr(len(t), 0.06, 0.1, 0.85, 0.25), 0.5)


@sound("train_arrive", -3)
def train_arrive(rng, **_):
    return _train(rng, lambda t: np.clip(1 - t / 6.0, 0, 1) ** 1.0 * 0.9 + 0.02, 7.0, brake=True, pan0=0.8, pan1=-0.2)


@sound("train_depart", -3)
def train_depart(rng, **_):
    return _train(rng, lambda t: np.clip(t / 6.0, 0, 1) ** 1.6 + 0.05, 7.5, horn_at=0.2, pan0=-0.2, pan1=-0.9)


@sound("train_pass", -3)
def train_pass(rng, **_):
    return _train(rng, lambda t: np.ones_like(t), 5.0, horn_at=0.1, pan0=0.9, pan1=-0.9)


# ------------------------------------------------------------------ cinematic
@sound("whoosh", -6)
def whoosh(rng, **_):
    dur = 0.95
    n = _n(dur)
    tt = t_axis(dur)
    out = []
    for _ch in range(2):
        x = white(n, rng)
        y = np.zeros(n, np.float32)
        steps = 24
        for i in range(steps):
            a, b = i * n // steps, (i + 1) * n // steps
            u = i / (steps - 1)
            fc = 300 + 2600 * np.sin(np.pi * u) ** 2
            y[a:b] = bp(x, fc * 0.6, fc * 1.5)[a:b]
        out.append(y * np.sin(np.pi * np.clip(tt / dur, 0, 1)) ** 2)
    return _norm(np.stack(out, 1).astype(np.float32), 0.5)


@sound("boom", -6)
def boom(rng, **_):
    dur = 3.0
    t = t_axis(dur)
    f = 34 + 22 * np.exp(-t / 0.35)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 1.0)
    x += lp(white(len(t), rng), 300) * np.exp(-t / 0.12) * 0.7
    return _norm(x.astype(np.float32), 0.8)


@sound("sub_hit", -2)
def sub_hit(rng, **_):
    t = t_axis(1.8)
    x = np.sin(2 * np.pi * np.cumsum(38 + 30 * np.exp(-t / 0.05)) / SR) * np.exp(-t / 0.6)
    x += lp(white(len(t), rng), 900) * np.exp(-t / 0.02) * 0.5
    return _norm(x.astype(np.float32), 0.85)


@sound("swell", -5, align="end")
def swell(rng, **_):
    dur = 1.8
    t = t_axis(dur)
    x = np.zeros_like(t)
    for f in (220, 261.6, 329.6, 440, 523.3):
        x += np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) + 0.3 * np.sin(2 * np.pi * 2 * f * t)
    x = x * np.exp(-t / 0.5) + bp(white(len(t), rng), 500, 6000) * np.exp(-t / 0.4).astype(np.float32) * 0.6
    x = lp(x.astype(np.float32), 4000)[::-1].copy()
    return _norm(fade(x, 0.05, 0.03), 0.5)


@sound("riser", -8)
def riser(rng, **_):
    dur = 3.0
    t = t_axis(dur)
    f = 200 * 2 ** (t / dur * 2)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.4 + bp(white(len(t), rng), 800, 6000) * (t / dur) * 0.6
    return _norm((x * (t / dur) ** 2).astype(np.float32), 0.5)


@sound("shimmer", -10)
def shimmer(rng, **_):
    parts = []
    for i, m in enumerate((84, 88, 91, 96, 100)):
        f = 440 * 2 ** ((m - 69) / 12)
        parts.append((i * 0.08, _tone(f, 1.5, tau=0.6, partials=((1, 1), (2.01, 0.2)))))
    return _norm(_mix(*parts), 0.3)


@sound("tire_screech", -8)
def tire_screech(rng, **_):
    d = 1.4
    t = t_axis(d)
    f = 1700 + 500 * np.sin(2 * np.pi * 3.1 * t) * np.exp(-t) + rng.uniform(-80, 80)
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.35 * np.sin(2 * np.pi * np.cumsum(f * 2.02) / SR)
    rub = bp(white(len(t), rng), 900, 4200) * 0.8
    env = adsr(len(t), 0.03, 0.2, 0.75, 0.5)
    return _norm(((tone * 0.6 + rub) * env).astype(np.float32), 0.6)


@sound("crowd", -10)
def crowd(rng, **_):
    d = 3.0
    n = _n(d)
    voices = sum(bp(pink(n, rng), lo, lo * 2.2) * smooth_rand(n, rng.uniform(2, 5), rng) for lo in (300, 520, 900))
    swell = np.sin(np.pi * np.linspace(0, 1, n)) ** 0.7
    return _norm((voices * swell).astype(np.float32), 0.45)


NAMES = sorted(REG)


def render(name, rng, **params):
    f, gain, align = REG[name]
    x = f(rng, **params)
    return np.nan_to_num(x).astype(np.float32), gain, align
