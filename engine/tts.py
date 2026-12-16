"""Offline neural narration with Kokoro (ONNX). Cached per (text, voice, speed, lang)."""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from .common import KOKORO_MODEL, KOKORO_VOICES, SR, FilmError

LANG_CODES = {"en": "en-us", "en-gb": "en-gb", "hi": "hi", "ur": "ur"}
DEFAULT_VOICES = {"en": "am_michael", "en-gb": "bm_george", "hi": "hm_omega", "ur": "hm_omega"}

_kokoro = None


def _engine():
    global _kokoro
    if _kokoro is None:
        if not KOKORO_MODEL.exists() or not KOKORO_VOICES.exists():
            raise FilmError(
                "The offline voices are not installed yet. In the app: close and reopen it, then click Download voices. "
                "From the command line: python -m engine.film setup"
            )
        from kokoro_onnx import Kokoro

        try:
            from kokoro_onnx.config import EspeakConfig

            cfg = EspeakConfig(data_path=_espeak_data_path())
        except Exception:
            cfg = None
        _kokoro = Kokoro(str(KOKORO_MODEL), str(KOKORO_VOICES), espeak_config=cfg)
    return _kokoro


def _ascii(p: str) -> bool:
    try:
        p.encode("ascii")
        return True
    except UnicodeEncodeError:
        return False


def _espeak_data_path() -> str | None:
    """espeak-ng (C library) opens its data with ANSI paths and exits the whole process if the path has letters
    like 'ü' (an install folder or a Windows user name). Use the 8.3 short path, or a one-time ASCII-only copy."""
    import espeakng_loader

    src = espeakng_loader.get_data_path()
    if os.name != "nt" or _ascii(str(src)):
        return src
    try:
        import ctypes

        buf = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.kernel32.GetShortPathNameW(str(src), buf, 32768) and _ascii(buf.value):
            return buf.value
    except Exception:
        pass
    import shutil

    for base in (os.environ.get("ProgramData") or r"C:\ProgramData", os.environ.get("PUBLIC") or r"C:\Users\Public", "C:\\"):
        dest = Path(base) / "StoryFilmStudio" / "espeak-ng-data"
        if not _ascii(str(dest)):
            continue
        try:
            if not (dest / "phontab").exists():
                shutil.copytree(src, dest, dirs_exist_ok=True)
            return str(dest)
        except OSError:
            continue
    return src


def voices():
    return sorted(_engine().get_voices())


def _trim(x, sr, thresh_db=-46.0, keep=0.03):
    if x.size == 0:
        return x
    thr = 10 ** (thresh_db / 20) * max(1e-6, float(np.max(np.abs(x))))
    idx = np.flatnonzero(np.abs(x) > thr)
    if idx.size == 0:
        return x[:0]
    a = max(0, idx[0] - int(keep * sr))
    b = min(x.size, idx[-1] + int(keep * 2 * sr))
    return x[a:b]


def synth(text: str, voice: str, speed: float, lang: str, cache_dir: Path) -> np.ndarray:
    """Mono float32 at SR (48 kHz), silence trimmed, gentle 8 ms fades."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return np.zeros(0, np.float32)
    key = hashlib.sha1(f"{text}|{voice}|{speed:.3f}|{lang}|v2".encode()).hexdigest()[:20]
    path = cache_dir / f"{key}.wav"
    if path.exists():
        x, _ = sf.read(path, dtype="float32")
        return x
    cache_dir.mkdir(parents=True, exist_ok=True)
    k = _engine()
    if voice not in k.get_voices():
        raise FilmError(f"unknown voice '{voice}'. Available: {', '.join(sorted(k.get_voices()))}")
    try:
        samples, sr = k.create(text, voice=voice, speed=float(speed), lang=LANG_CODES.get(lang, lang))
    except Exception as e:  # phonemizer/espeak failure for a language
        raise FilmError(f"TTS failed for language '{lang}' on text '{text[:60]}': {e}")
    x = np.asarray(samples, np.float32)
    x = _trim(x, sr)
    if sr != SR:
        from math import gcd

        g = gcd(SR, sr)
        x = resample_poly(x, SR // g, sr // g).astype(np.float32)
    n = min(len(x) // 2, int(0.008 * SR))
    if n > 0:
        ramp = np.linspace(0, 1, n, dtype=np.float32)
        x[:n] *= ramp
        x[-n:] *= ramp[::-1]
    peak = float(np.max(np.abs(x))) if x.size else 0
    if peak > 0:
        # consistent loudness between sentences (RMS of voiced frames), peak-safe
        fr = x[: len(x) // 480 * 480].reshape(-1, 480)
        e = np.sqrt(np.mean(fr**2, axis=1)) if fr.size else np.array([peak])
        voiced = e[e > 0.1 * e.max()] if e.size else e
        rms = float(np.sqrt(np.mean(voiced**2))) if voiced.size else peak
        x = x * min(0.12 / max(rms, 1e-5), 0.95 / peak)
    sf.write(path, x, SR, subtype="FLOAT")
    return x
