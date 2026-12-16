"""Environmental beds per set, light (day/night) and weather. Clock ticks follow the visible clock."""

from __future__ import annotations

import math

import numpy as np

from .common import SR, stable_seed
from .dsp import bp, brown, hp, lp, pink, smooth_rand, white

NIGHT = {"cold", "night"}


def _crickets(n, rng, density=1.0):
    t = np.arange(n, dtype=np.float32) / SR
    out = np.zeros(n, np.float32)
    for _v in range(3):
        f = rng.uniform(4200, 5200)
        rate = rng.uniform(0.7, 1.3)
        carrier = np.sin(2 * np.pi * f * t)
        chirp = (np.sin(2 * np.pi * 28 * t) > 0.2).astype(np.float32)
        gate = (np.sin(2 * np.pi * rate * t + rng.uniform(0, 6)) > 0.55).astype(np.float32)
        out += carrier * lp(chirp * gate, 300) * rng.uniform(0.3, 0.6) * density
    return out


def _birds(n, rng):
    out = np.zeros(n, np.float32)
    t = 0.0
    dur = n / SR
    while True:
        t += rng.uniform(1.5, 5.0)
        if t > dur - 1:
            break
        for k in range(int(rng.integers(2, 5))):
            d = rng.uniform(0.05, 0.12)
            m = int(d * SR)
            tt = np.arange(m) / SR
            f = rng.uniform(3000, 4800) + rng.uniform(600, 1600) * np.sin(np.pi * tt / d)
            ch = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / d)
            a = int((t + k * rng.uniform(0.12, 0.2)) * SR)
            if a + m < n:
                out[a : a + m] += ch.astype(np.float32) * rng.uniform(0.15, 0.4)
    return out


def _wind(n, rng, level=1.0):
    x = pink(n, rng)
    out = bp(x, 150, 700) * (0.4 + smooth_rand(n, 0.25, rng)) + bp(x, 700, 1800) * smooth_rand(n, 0.4, rng) ** 2 * 0.4
    return out * level


def _rain(n, rng, indoor=False, heavy=False):
    x = pink(n, rng)
    r = hp(lp(x, 9000 if not indoor else 1600), 300) * (1.4 if heavy else 1.0)
    drops = np.zeros(n, np.float32)
    k = int(n / SR * (60 if not indoor else 12))
    for _ in range(k):
        a = int(rng.uniform(0, n - 400))
        drops[a : a + 400] += bp(white(400, rng), 1500, 6000) * np.exp(-np.arange(400) / 60) * rng.uniform(0.2, 1.0)
    return r * 0.6 + (lp(drops, 2500) if indoor else drops) * 0.5


def _murmur(n, rng):
    x = pink(n, rng)
    out = np.zeros(n, np.float32)
    for _v in range(5):
        syl = smooth_rand(n, rng.uniform(3, 6), rng) ** 3
        out += bp(x * syl, rng.uniform(250, 400), rng.uniform(1500, 3000))
    return out * 0.6


def _hum(n, rng, f=60.0):
    t = np.arange(n, dtype=np.float32) / SR
    return (np.sin(2 * np.pi * f * t) * 0.3 + np.sin(2 * np.pi * 2 * f * t) * 0.15) * 0.15 + lp(brown(n, rng), 200) * 0.6


def bed(setname, light, weather, dur, seed):
    n = int(dur * SR)
    if n <= 0:
        return np.zeros((0, 2), np.float32)
    chans = []
    for ch in range(2):
        rng = np.random.default_rng(seed + ch * 7919)
        night = light in NIGHT
        x = lp(brown(n, rng), 300) * 0.25  # base room/air tone
        if setname in ("park", "grave", "house"):
            x += _wind(n, rng, 0.5 if setname != "grave" else 0.8)
            x += _crickets(n, rng) * 0.35 if night else _birds(n, rng) * 0.9
        elif setname == "street":
            x += lp(brown(n, rng), 220) * 0.6 + bp(pink(n, rng), 100, 900) * smooth_rand(n, 0.15, rng) * 0.5
        elif setname == "rooftop":
            x += _wind(n, rng, 1.2) + bp(pink(n, rng), 80, 600) * 0.3
        elif setname == "office":
            x += _hum(n, rng, 60.0) * 0.8
        elif setname == "hospital":
            x += _hum(n, rng, 50.0) + _murmur(n, rng) * 0.08
        elif setname == "cafe":
            x += _murmur(n, rng) * 0.7
        elif setname == "station":
            x += lp(brown(n, rng), 150) * 0.8 + _murmur(n, rng) * 0.15
        elif setname == "track":
            x += _murmur(n, rng) * 0.35 + _wind(n, rng, 0.5)
        elif setname == "road":
            x += lp(brown(n, rng), 160) * 0.9 + _wind(n, rng, 0.5) + (_crickets(n, rng) * 0.25 if night else 0)
        elif setname == "classroom":
            x += _hum(n, rng, 60.0) * 0.5 + _murmur(n, rng) * 0.12
        elif setname == "mountain":
            x += _wind(n, rng, 1.5)
        elif setname == "kitchen":
            x += _hum(n, rng, 60.0) * 0.6
        elif setname == "bridge":
            x += _wind(n, rng, 0.9) + bp(pink(n, rng), 200, 1400) * smooth_rand(n, 0.3, rng) * 0.35
        if weather in ("rain", "heavy_rain"):
            from .sets import SETS

            x += _rain(n, rng, indoor=not SETS[setname].exterior, heavy=weather == "heavy_rain") * (
                1.6 if weather == "heavy_rain" else 1.0
            )
        elif weather in ("snow", "leaves", "fog"):
            x += _wind(n, rng, 0.6)
        chans.append(x)
    st = np.stack(chans, 1).astype(np.float32)
    rms = float(np.sqrt(np.mean(st**2))) or 1.0
    return st * (0.02 / rms)


def clock_ticks(t0, t1, rng):
    """Tick times (absolute seconds) matching the room clock's second hand."""
    return [float(s) for s in range(math.ceil(t0), math.floor(t1) + 1)]


def render(plan, total_samples):
    out = np.zeros((total_samples, 2), np.float32)
    from .dsp import place
    from .sfx import render as sfx_render

    for i, a in enumerate(plan["ambience"]):
        t0, t1 = a["t0"] - 0.4, a["t1"] + 0.4
        x = bed(a["set"], a["light"], a["weather"], t1 - t0, stable_seed("amb", i, a["set"]))
        k = int(0.8 * SR)
        env = np.ones(len(x), np.float32)
        env[:k] = np.linspace(0, 1, min(k, len(x)))
        env[-k:] = np.linspace(1, 0, min(k, len(x)))
        place(out, x * env[:, None], int(t0 * SR))
        if a["set"] in ("room", "kitchen"):
            rng = np.random.default_rng(stable_seed("tick", i))
            for tt in clock_ticks(a["t0"], a["t1"], rng):
                tick, _, _ = sfx_render("clock_tick", rng, n=1)
                place(out, tick * 0.05, int(tt * SR))
    return out
