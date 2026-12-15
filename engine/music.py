"""Original procedural score: one mood per chapter, cross-faded, with cuts/swells at reveals."""

from __future__ import annotations

import numpy as np
from scipy.signal import fftconvolve

from .common import SR, stable_seed
from .dsp import impulse, lp, white

TAIL = 3.0
XF = 3.0


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def piano(m, vel, dur, rng):
    f = mtof(m)
    n = int((dur + 1.6) * SR)
    t = np.arange(n, dtype=np.float32) / SR
    B = 0.0004
    x = np.zeros(n, np.float32)
    for k in range(1, 9):
        fk = k * f * np.sqrt(1 + B * k * k)
        if fk > 9000:
            break
        amp = (1.0 / k**1.15) * (0.6 + 0.4 * vel)
        tau = (1.6 + 2.2 * (60 / max(f, 60)) ** 0.3) / (1 + 0.55 * (k - 1))
        x += amp * np.sin(2 * np.pi * fk * t + rng.uniform(0, 6)) * np.exp(-t / tau)
        x += 0.5 * amp * np.sin(2 * np.pi * fk * 1.0012 * t) * np.exp(-t / tau)
    hammer = lp(white(min(n, 600), rng), 2500) * np.linspace(1, 0, min(n, 600)) * 0.05
    x[: len(hammer)] += hammer
    rel = np.ones(n, np.float32)
    r0 = int(dur * SR)
    if r0 < n:
        rel[r0:] = np.exp(-(np.arange(n - r0) / SR) / 0.25)
    att = np.minimum(1, t / 0.004)
    return (x * rel * att * vel * 0.22).astype(np.float32)


def pad(ms, dur, rng, bright=1200.0, vib=0.0, attack=1.4, release=1.8, level=0.06):
    n = int((dur + release) * SR)
    t = np.arange(n, dtype=np.float32) / SR
    x = np.zeros(n, np.float32)
    for m in ms:
        f = mtof(m)
        for det in (-0.004, 0.0, 0.0045):
            ff = f * (1 + det) * (1 + vib * 0.004 * np.sin(2 * np.pi * 5.2 * t + rng.uniform(0, 6)))
            ph = np.cumsum(ff) / SR
            x += (2 * (ph % 1.0) - 1).astype(np.float32)
    x = lp(lp(x, bright), bright * 1.3)
    env = np.minimum(1, t / attack)
    k = int(dur * SR)
    env[k:] *= np.exp(-(t[k:] - dur) / (release / 3))
    return (x * env * level / max(1, len(ms))).astype(np.float32)


def bell(m, vel, rng, dur=2.5):
    f = mtof(m)
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    idx = 2.2 * np.exp(-t / 0.4)
    x = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * 3.5 * t)) * np.exp(-t / 0.9)
    return (x * vel * 0.08).astype(np.float32)


def thump(vel, rng):
    n = int(0.4 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    x = np.sin(2 * np.pi * np.cumsum(45 + 25 * np.exp(-t / 0.03)) / SR) * np.exp(-t / 0.12)
    return (x * vel * 0.35).astype(np.float32)


# chord tables (MIDI notes) in A minor / C major
C, G, Am, F, Dm, E, Em = [48, 52, 55], [43, 47, 50], [45, 48, 52], [41, 45, 48], [38, 41, 45], [40, 44, 47], [40, 43, 47]
Bb = [46, 50, 53]
A = [45, 49, 52]
Fmaj7, Em7, Dm7, Cmaj7 = [41, 45, 48, 52], [40, 43, 47, 50], [38, 41, 45, 48], [36, 40, 43, 47]

MOODS = {
    "tender": dict(bpm=68, chords=[C, G, Am, F], arp="eighths", pad=0.6, strings=0.0, bells=0.5, bass=True),
    "memory": dict(bpm=60, chords=[Fmaj7, Em7, Dm7, Cmaj7], arp="quarters", pad=0.7, strings=0.0, bells=1.0, bass=True),
    "uneasy": dict(bpm=60, chords=[Am, F, Dm, E], arp="sparse", pad=0.9, strings=0.0, bells=0.0, pulse=True),
    "tension": dict(bpm=70, chords=[Am, Am, Bb, Am], arp="none", pad=0.8, strings=0.5, bells=0.0, beat=True),
    "heartbreak": dict(bpm=62, chords=[Am, F, C, G], arp="broken", pad=0.5, strings=0.8, bells=0.0, bass=True, melody=True),
    "empty": dict(bpm=50, chords=[Am, Am, F, Am], arp="sparse", pad=0.8, strings=0.0, bells=0.0, drone=True),
    "hope": dict(bpm=72, chords=[F, C, G, Am], arp="eighths", pad=0.6, strings=0.9, bells=0.8, bass=True, crescendo=True),
    "tragic": dict(bpm=56, chords=[Dm, Bb, F, A], arp="broken", pad=0.6, strings=1.0, bells=0.0, bass=True),
    "silence": None,
}

MELODY = [76, 74, 72, 71, 69, 72, 71, 67, 69, 72, 76, 74, 72, 71, 69, 69]


def section(mood, dur, seed):
    """Stereo section of `dur` seconds (+TAIL) for a mood."""
    n = int((dur + TAIL) * SR)
    out = np.zeros((n, 2), np.float32)
    spec = MOODS.get(mood)
    if spec is None:
        return out
    rng = np.random.default_rng(seed)
    beat = 60.0 / spec["bpm"]
    bar = beat * 4
    nbars = int(np.ceil(dur / bar)) + 1

    def add(x, t0, pan=0.0):
        a = int(t0 * SR)
        if a >= n:
            return
        x = x[: n - a]
        th = (pan + 1) * np.pi / 4
        out[a : a + len(x), 0] += x * np.cos(th) * 1.414
        out[a : a + len(x), 1] += x * np.sin(th) * 1.414

    for b in range(nbars):
        t0 = b * bar
        if t0 > dur + 1:
            break
        ch = spec["chords"][b % len(spec["chords"])]
        cres = (0.7 + 0.5 * min(1.0, t0 / max(dur, 1))) if spec.get("crescendo") else 1.0
        if spec.get("pad"):
            add(pad([m + 12 for m in ch], bar + 0.2, rng, level=0.05 * spec["pad"] * cres), t0, -0.3)
        if spec.get("strings"):
            add(
                pad(
                    [ch[0] + 12, ch[1] + 24, ch[2] + 24],
                    bar + 0.3,
                    rng,
                    bright=2600,
                    vib=1.0,
                    attack=0.9,
                    release=1.5,
                    level=0.045 * spec["strings"] * cres,
                ),
                t0,
                0.35,
            )
        if spec.get("drone"):
            add(pad([33, 40, 45], bar + 0.5, rng, bright=500, attack=2.0, release=2.5, level=0.07), t0, 0.0)
        if spec.get("bass"):
            add(piano(ch[0] - 12, 0.55 * cres, bar * 0.95, rng), t0, -0.2)
        arp = spec["arp"]
        tones = [ch[0] + 12, ch[1] + 12, ch[2] + 12, ch[0] + 24, ch[2] + 12, ch[1] + 12, ch[0] + 24, ch[1] + 24]
        if arp == "eighths":
            for i in range(8):
                v = (0.5 + 0.15 * (i % 2 == 0) + rng.uniform(-0.05, 0.05)) * cres
                add(piano(tones[i], v, beat * 0.9, rng), t0 + i * beat / 2 + rng.uniform(0, 0.01), 0.15)
        elif arp == "quarters":
            for i in range(4):
                add(piano(tones[i * 2], 0.45 + rng.uniform(-0.05, 0.05), beat * 1.6, rng), t0 + i * beat, 0.15)
        elif arp == "broken":
            for i, k in enumerate((0, 2, 1, 3)):
                add(piano(tones[k], 0.42 + rng.uniform(-0.04, 0.04), beat * 1.4, rng), t0 + i * beat, 0.1)
        elif arp == "sparse":
            for i in range(2):
                if rng.random() < 0.8:
                    m = int(rng.choice([69, 72, 76, 79, 81, 74]))
                    add(piano(m, 0.32, beat * 2, rng), t0 + (i * 2 + rng.integers(0, 2)) * beat, 0.3)
        if spec.get("melody") and b % 2 == 0:
            m = MELODY[(b // 2) % len(MELODY)]
            add(piano(m, 0.5, bar * 0.9, rng), t0 + beat * 0.02, 0.25)
            add(piano(MELODY[((b // 2) + 1) % len(MELODY)], 0.42, bar * 0.9, rng), t0 + bar, 0.25)
        if spec.get("bells") and b % 2 == 1:
            m = ch[2] + 36 if rng.random() < 0.5 else ch[0] + 36
            add(bell(m, 0.6 * spec["bells"] * cres, rng), t0 + beat * rng.integers(0, 3), 0.4)
        if spec.get("pulse"):
            for i in range(4):
                add(thump(0.6, rng), t0 + i * beat)
        if spec.get("beat"):
            for i in range(4):
                add(thump(0.9, rng), t0 + i * beat)
                add(thump(0.6, rng), t0 + i * beat + 0.18)
    # hall reverb
    ir = impulse("music")
    wet = np.stack([fftconvolve(out[:, 0], ir[:, 0])[:n], fftconvolve(out[:, 1], ir[:, 1])[:n]], 1).astype(np.float32)
    mix = out * 0.75 + wet * 0.55
    rms = float(np.sqrt(np.mean(mix[: int(dur * SR)] ** 2))) if dur > 1 else 0.0
    if rms > 1e-6:
        mix *= 0.05 / rms
    return mix


def render(plan, total_samples):
    """Full score with 3 s cross-fades between chapter moods."""
    out = np.zeros((total_samples, 2), np.float32)
    secs = plan["music"]
    for i, s in enumerate(secs):
        start = max(0.0, s["t0"] - (XF / 2 if i else 0))
        end = s["t1"] + (XF / 2 if i < len(secs) - 1 else 0)
        x = section(s["mood"], end - start, stable_seed(plan["title"], i, s["mood"]))
        L = int((end - start) * SR)
        env = np.ones(len(x), np.float32)
        if i:
            k = int(XF * SR)
            env[:k] = np.sin(np.linspace(0, np.pi / 2, k)) ** 2
        if i < len(secs) - 1:
            k = int(XF * SR)
            a = max(0, L - k)
            env[a:L] *= np.cos(np.linspace(0, np.pi / 2, L - a)) ** 2
            env[L:] = 0
        else:
            k = int(3.5 * SR)
            a = max(0, L - k)
            env[a:L] *= np.linspace(1, 0, L - a) ** 1.5
            env[L:] = 0
        a0 = int(start * SR)
        seg = (x * env[:, None])[: max(0, total_samples - a0)]
        out[a0 : a0 + len(seg)] += seg
    # cuts and swells at reveals
    g = np.ones(total_samples, np.float32)
    for mk in plan.get("music_marks", []):
        a = int(mk["t"] * SR)
        if mk["kind"] == "cut":
            f0, hold, f1 = int(0.12 * SR), int(1.6 * SR), int(2.2 * SR)
            seg = np.concatenate([np.linspace(1, 0, f0), np.zeros(hold), np.linspace(0, 1, f1) ** 2])
        else:
            seg = np.concatenate(
                [np.linspace(1, 1.6, int(1.5 * SR)), np.ones(int(2 * SR)) * 1.6, np.linspace(1.6, 1, int(1.5 * SR))]
            )
        b = min(total_samples, a + len(seg))
        if b > a:
            g[a:b] *= seg[: b - a].astype(np.float32)
    return out * g[:, None]
