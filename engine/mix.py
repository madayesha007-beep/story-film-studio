"""Stem assembly, ducking, mastering (-14 LUFS integrated, <= -1 dBTP) and loudness verification."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import minimum_filter1d
from scipy.signal import lfilter, resample_poly

from . import ambience, music
from .common import SR, FilmError, ffmpeg_bin, proc_kwargs, stable_seed
from .dsp import db, pan_st, place, reverb
from .sfx import render as sfx_render

TARGET_LUFS = -14.0
CEILING_DBTP = -1.0


def build_stems(plan, clips, log=print):
    N = int((plan["duration"] + 1.0) * SR)
    voice = np.zeros((N, 2), np.float32)
    for c in plan["voice_clips"]:
        x = clips[c["id"]]
        if c["kind"] == "line":
            y = reverb(x * 0.95, "room", wet=0.08, pan=c["pan"] * 0.5)
        elif c["kind"] == "phone":
            from .dsp import bp as _bp

            tel = np.tanh(_bp(x, 320, 3400, 2) * 2.2) / 2.2
            y = pan_st(tel * 1.15, 0.0) / 1.4142
        else:
            y = pan_st(x, 0.0) / 1.4142
        place(voice, y, int(c["t"] * SR))
    log("  sound effects")
    sfx = np.zeros((N, 2), np.float32)
    used = {}
    for i, e in enumerate(plan["events"]):
        rng = np.random.default_rng(stable_seed(e["name"], int(e["t"] * 1000), i))
        x, base, align = sfx_render(e["name"], rng, **e["p"])
        g = db(base + e["gain"])
        y = reverb(x * g, e["env"], pan=e["pan"])
        start = int(e["t"] * SR) - (len(x) if align == "end" else 0)
        place(sfx, y, start)
        used.setdefault(e["name"], x)
    log("  ambience")
    amb = ambience.render(plan, N)
    log("  music")
    mus = music.render(plan, N)
    return {"voice": voice, "sfx": sfx, "ambience": amb, "music": mus}, used


def _envelope(x, attack=0.03, release=0.45):
    """Smoothed amplitude follower of a stereo signal at audio rate."""
    a = np.abs(x).max(axis=1)
    hop = 480
    m = a[: len(a) // hop * hop].reshape(-1, hop).max(axis=1)
    fr = SR / hop
    out = np.zeros_like(m)
    ka, kr = np.exp(-1 / (attack * fr)), np.exp(-1 / (release * fr))
    v = 0.0
    for i, s in enumerate(m):
        v = ka * v + (1 - ka) * s if s > v else kr * v + (1 - kr) * s
        out[i] = v
    return np.interp(np.arange(len(a)), np.arange(len(out)) * hop, out).astype(np.float32)


def mixdown(stems, opts=None):
    """Voice + SFX + ambience + music. opts (plan["mix"]): music_duck_db (default -8), attack, release (s),
    music_db (base level), lifts: [[t0, t1, db], ...] to raise the music (silences, turning point)."""
    o = opts or {}
    venv = _envelope(stems["voice"], attack=float(o.get("attack", 0.03)), release=float(o.get("release", 0.45)))
    active = np.clip(venv / 0.04, 0, 1)
    duck_m = (db(float(o.get("music_duck_db", -8.0)) * active) * db(float(o.get("music_db", -3.0)))).astype(np.float32)
    duck_a = (db(-4.0 * active) * db(-2.0)).astype(np.float32)
    for t0, t1, gain in o.get("lifts", []):
        a, b = int(t0 * SR), min(len(duck_m), int(t1 * SR))
        if b > a:
            ramp = np.minimum(1.0, np.minimum(np.arange(b - a), np.arange(b - a)[::-1]) / (0.5 * SR)).astype(np.float32)
            duck_m[a:b] *= db(gain * ramp).astype(np.float32)
    mix = stems["voice"].copy()
    mix += stems["sfx"] * np.float32(db(-3.0))
    mix += stems["ambience"] * duck_a[:, None]
    mix += stems["music"] * duck_m[:, None]
    return mix


def measure(path):
    r = subprocess.run(
        [ffmpeg_bin(), "-nostats", "-hide_banner", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
        **proc_kwargs(),
    )
    txt = r.stderr
    try:
        summary = txt[txt.rindex("Summary:") :]
    except ValueError:
        raise FilmError("loudness measurement failed: " + txt[-500:])
    I = float(re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", summary).group(1))
    lra = float(re.search(r"LRA:\s+(-?[\d.]+) LU", summary).group(1))
    tp = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summary)
    return {"lufs": I, "lra": lra, "true_peak": float(tp.group(1)) if tp else None}


def _true_peaks(x, chunk=SR * 10, pad=256):
    """Per-sample 4x-oversampled peak (max over channels), computed in chunks to keep memory low."""
    n = len(x)
    out = np.empty(n, np.float32)
    for a in range(0, n, chunk):
        b = min(n, a + chunk)
        a0, b0 = max(0, a - pad), min(n, b + pad)
        up = resample_poly(x[a0:b0].astype(np.float32), 4, 1, axis=0).astype(np.float32)
        pk = np.abs(up).max(axis=1)
        pk = pk[: (len(pk) // 4) * 4].reshape(-1, 4).max(axis=1)
        if len(pk) < b0 - a0:
            pk = np.pad(pk, (0, b0 - a0 - len(pk)), mode="edge")
        out[a:b] = pk[a - a0 : a - a0 + (b - a)]
    return out


def limiter(x, ceiling_db=CEILING_DBTP, lookahead=0.004, release=0.12):
    ceil = db(ceiling_db - 0.15)
    pk = _true_peaks(x)
    g = np.minimum(1.0, ceil / np.maximum(pk, 1e-9)).astype(np.float32)
    w = max(1, int(lookahead * SR))
    gmin = minimum_filter1d(g, size=2 * w + 1)
    k = np.exp(-1 / (release * SR))
    sm = lfilter([1 - k], [1, -k], gmin, zi=[gmin[0] * k])[0].astype(np.float32)
    g2 = np.minimum(sm, gmin)
    x *= g2[:, None]
    return x.astype(np.float32, copy=False)


def master(mix, work_dir: Path, out_path: Path, log=print, ceiling=CEILING_DBTP):
    """-14 LUFS integrated, true peak <= ceiling. ceiling -1.5 leaves room for AAC encoder overshoot so the
    delivered MP4 still measures <= -1 dBTP."""
    work_dir.mkdir(parents=True, exist_ok=True)
    pre = work_dir / "premaster.wav"
    sf.write(pre, mix, SR, subtype="FLOAT")
    m = measure(pre)
    if m["lufs"] == float("-inf"):
        raise FilmError("mix is silent")
    y = mix * np.float32(db(TARGET_LUFS - m["lufs"]))
    for it in range(4):
        y = limiter(y, ceiling_db=ceiling)
        sf.write(out_path, y, SR, subtype="PCM_24")
        m = measure(out_path)
        log(f"  master pass {it + 1}: {m['lufs']:.1f} LUFS, true peak {m['true_peak']:.1f} dBTP")
        if abs(m["lufs"] - TARGET_LUFS) <= 0.3 and (m["true_peak"] or -99) <= ceiling + 0.05:
            break
        y = y * np.float32(db(TARGET_LUFS - m["lufs"]))
    pre.unlink(missing_ok=True)
    return m


def write_stems(stems, used, audio_dir: Path, plan, clips):
    (audio_dir / "stems").mkdir(parents=True, exist_ok=True)
    for k, v in stems.items():
        sf.write(audio_dir / "stems" / f"{k}.wav", v, SR, subtype="PCM_16")
    (audio_dir / "sfx").mkdir(parents=True, exist_ok=True)
    for name, x in used.items():
        sf.write(audio_dir / "sfx" / f"{name}.wav", x / max(1e-6, float(np.max(np.abs(x)))) * 0.9, SR, subtype="PCM_16")
    # narration per scene, as the brief asks: audio/voice/scene_XX.wav
    (audio_dir / "voice").mkdir(parents=True, exist_ok=True)
    scenes = [s for s in plan["segments"] if s["kind"] == "scene"]
    for i, s in enumerate(scenes, 1):
        a, b = int(s["t0"] * SR), int(s["t1"] * SR)
        sf.write(audio_dir / "voice" / f"scene_{i:02d}.wav", stems["voice"][a:b], SR, subtype="PCM_16")
