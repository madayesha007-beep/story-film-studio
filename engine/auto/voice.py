"""Voice engine (spec 6): TTSProvider.synthesize(text, voice, speed) -> (wav, word timestamps).

Providers, tried in order with automatic fallback:
  1. KokoroProvider    offline neural (Kokoro-82M, Apache-2.0), always available once the model is downloaded
  2. EdgeProvider      optional online free service (edge-tts). Unofficial: may stop working, unclear commercial terms
  3. ElevenLabsProvider optional paid API with the user's key (character timestamps from the API)
Each sentence is synthesised on its own (exact durations, one failure retries alone), normalised to -16 LUFS,
and returned with word timings relative to the clip start. The timeline is built from these real durations.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import subprocess
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import lfilter, resample_poly

from .. import tts
from ..common import SR, FilmError, ffmpeg_bin, proc_kwargs

CLIP_LUFS = -16.0
# measured speaking rate (words/min) of each voice at speed 1.0, used to start the tuner near the target pace
VOICE_WPM = {
    "am_michael": 190,
    "af_heart": 217,
    "bm_george": 185,
    "am_adam": 225,
    "af_bella": 207,
    "bf_emma": 230,
    "hm_omega": 200,
    "hf_alpha": 205,
    "hm_psi": 200,
}
TARGET_SPEECH_WPM = 182


def start_speed(voice: str) -> float:
    return round(max(0.84, min(1.04, TARGET_SPEECH_WPM / VOICE_WPM.get(voice, 195))), 3)


VOICES = {
    "en": [
        ("am_michael", "Michael - calm male narrator (default)"),
        ("af_heart", "Heart - warm female narrator"),
        ("bm_george", "George - British male"),
        ("af_bella", "Bella - soft female"),
        ("am_adam", "Adam - younger male"),
        ("bf_emma", "Emma - British female"),
    ],
    "hi": [("hm_omega", "Omega - Hindi male"), ("hf_alpha", "Alpha - Hindi female"), ("hm_psi", "Psi - Hindi male 2")],
    "ur": [
        ("hm_omega", "Omega - Hindi voice reading Urdu (experimental)"),
        ("hf_alpha", "Alpha - Hindi female (experimental)"),
        ("hm_psi", "Psi - Hindi male 2 (experimental)"),
    ],
}
VOICES["en-gb"] = VOICES["en"]
PREVIEW_TEXT = {
    "en": "I let it ring one more time. Then I finally picked up.",
    "en-gb": "I let it ring one more time. Then I finally picked up.",
    "hi": "मैंने फ़ोन एक बार और बजने दिया। फिर मैंने उठा लिया।",
    "ur": "میں نے فون ایک بار اور بجنے دیا۔ پھر میں نے اٹھا لیا۔",
}


class VoiceError(FilmError):
    pass


# ---------------------------------------------------------------- loudness (ITU-R BS.1770, 48 kHz)
def _k_weight(x):
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    return lfilter(b2, a2, lfilter(b1, a1, x))


def lufs(x: np.ndarray, sr: int = SR) -> float:
    """Integrated loudness of a mono signal (gated, 400 ms blocks with 75 % overlap)."""
    if x.size < int(0.4 * sr):
        x = np.pad(x, (0, int(0.4 * sr) - x.size))
    y = _k_weight(x.astype(np.float64))
    blk, hop = int(0.4 * sr), int(0.1 * sr)
    ms = np.array([np.mean(y[i : i + blk] ** 2) for i in range(0, len(y) - blk + 1, hop)])
    ms = ms[ms > 0]
    if ms.size == 0:
        return -70.0
    L = -0.691 + 10 * np.log10(ms)
    g = ms[L > -70]
    if g.size == 0:
        return -70.0
    rel = -0.691 + 10 * np.log10(np.mean(g)) - 10
    g2 = ms[L > rel]
    return float(-0.691 + 10 * np.log10(np.mean(g2 if g2.size else g)))


def _soft_limit(x: np.ndarray, ceiling=0.89, knee=0.6) -> np.ndarray:
    """Transparent for normal speech, rounds off the rare plosive peaks above `knee` so they stay under `ceiling`."""
    a = np.abs(x)
    over = a > knee
    if not over.any():
        return x
    y = x.copy()
    span = ceiling - knee
    y[over] = np.sign(x[over]) * (knee + span * np.tanh((a[over] - knee) / span))
    return y


def normalize(x: np.ndarray, target=CLIP_LUFS) -> np.ndarray:
    """Gain to `target` LUFS with a soft peak limiter (sample peaks stay under -1 dBFS)."""
    if x.size == 0:
        return x
    y = x.astype(np.float64)
    for _ in range(3):
        y = _soft_limit(y * 10 ** ((target - lufs(y)) / 20))
        if abs(lufs(y) - target) < 0.3:
            break
    return y.astype(np.float32)


def trim_silence(x: np.ndarray, lead=0.02, tail=0.15, thresh_db=-45.0) -> np.ndarray:
    """Cut leading silence to `lead` s (captions start with the voice) and trailing silence to `tail` s."""
    if x.size == 0:
        return x
    thr = 10 ** (thresh_db / 20) * max(1e-6, float(np.max(np.abs(x))))
    idx = np.flatnonzero(np.abs(x) > thr)
    if idx.size == 0:
        return x[:0]
    a = max(0, idx[0] - int(lead * SR))
    b = min(x.size, idx[-1] + int(tail * SR))
    y = x[a:b].copy()
    n = min(len(y) // 2, int(0.006 * SR))
    if n:
        y[:n] *= np.linspace(0, 1, n, dtype=np.float32)
    return y


# ---------------------------------------------------------------- word timings
def _syll(w):
    w = w.lower()
    return max(1, len(re.findall(r"[aeiouy]+", w)) - (1 if w.endswith("e") and len(w) > 3 else 0))


def word_times(x: np.ndarray, text: str) -> list[list]:
    """[[word, start, end], ...] in seconds from the clip start.

    Kokoro gives no alignment, so: spread the voiced region over the words by spoken weight (syllables + letters,
    plus a pause after commas), then snap each comma/phrase boundary to the nearest real silence in the audio."""
    toks = re.findall(r"\S+", text)
    if not toks or x.size == 0:
        return []
    fr = int(0.01 * SR)
    n = len(x) // fr
    e = np.sqrt(np.mean(x[: n * fr].reshape(n, fr) ** 2, axis=1)) if n else np.zeros(1)
    voiced = np.flatnonzero(e > 0.08 * (np.percentile(e, 95) + 1e-9))
    on, off = (voiced[0], voiced[-1] + 1) if voiced.size else (0, n)
    weights, pauses = [], []
    for t in toks:
        core = re.sub(r"[^\w'’-]", "", t)
        weights.append(2.0 * _syll(core) + len(core) / 3.0 + 0.5)
        pauses.append(2.2 if re.search(r"[,;:—–-]$", t) else 0.0)
    total = sum(weights) + sum(pauses[:-1])
    span = (off - on) / 100.0
    t = on / 100.0
    out = []
    silent = e < 0.06 * (np.percentile(e, 95) + 1e-9)
    for i, (w, tok) in enumerate(zip(weights, toks)):
        a = t
        b = a + span * w / total
        if pauses[i] and i < len(toks) - 1:
            gap_end = b + span * pauses[i] / total
            c = int((b + gap_end) / 2 * 100)
            lo, hi = max(0, c - 25), min(n, c + 25)
            idx = np.flatnonzero(silent[lo:hi])
            if idx.size:  # snap to the silence the comma actually made
                runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
                best = max(runs, key=len)
                b = (lo + best[0]) / 100.0
                gap_end = (lo + best[-1] + 1) / 100.0
            out.append([tok, round(a, 3), round(b, 3)])
            t = gap_end
            continue
        out.append([tok, round(a, 3), round(b, 3)])
        t = b
    out[-1][2] = round(max(out[-1][2], off / 100.0), 3)
    return out


# ---------------------------------------------------------------- providers
class TTSProvider:
    name = "base"
    online = False

    def available(self) -> bool:
        return True

    def synthesize(self, text: str, voice: str, speed: float, lang: str) -> tuple[np.ndarray, list | None]:
        raise NotImplementedError


class KokoroProvider(TTSProvider):
    name = "kokoro"
    license = "Kokoro-82M weights: Apache-2.0 (hexgrad). kokoro-onnx: MIT."

    def __init__(self, cache_dir: Path):
        self.cache = Path(cache_dir)

    def available(self):
        from ..common import KOKORO_MODEL, KOKORO_VOICES

        return KOKORO_MODEL.exists() and KOKORO_VOICES.exists()

    def synthesize(self, text, voice, speed, lang):
        x = tts.synth(text, voice, speed, lang, self.cache)
        return x, None


class EdgeProvider(TTSProvider):
    """Unofficial online voices via the edge-tts package. Off by default."""

    name = "edge"
    online = True
    license = "Unofficial Microsoft Edge read-aloud service via edge-tts (LGPL-3.0). Terms unclear for commercial use."
    VOICE_MAP = {
        "am_michael": "en-US-GuyNeural",
        "af_heart": "en-US-JennyNeural",
        "bm_george": "en-GB-RyanNeural",
        "af_bella": "en-US-AriaNeural",
        "am_adam": "en-US-ChristopherNeural",
        "bf_emma": "en-GB-SoniaNeural",
        "hm_omega": "hi-IN-MadhurNeural",
        "hf_alpha": "hi-IN-SwaraNeural",
        "hm_psi": "hi-IN-MadhurNeural",
    }
    UR = {"hm_omega": "ur-PK-AsadNeural", "hf_alpha": "ur-PK-UzmaNeural", "hm_psi": "ur-PK-AsadNeural"}

    def available(self):
        try:
            import edge_tts  # noqa: F401

            return True
        except Exception:
            return False

    def synthesize(self, text, voice, speed, lang):
        import asyncio

        import edge_tts

        v = (self.UR if lang == "ur" else self.VOICE_MAP).get(voice, "en-US-GuyNeural")
        rate = f"{int(round((speed - 1.0) * 100)):+d}%"

        async def run():
            com = edge_tts.Communicate(text, v, rate=rate, boundary="WordBoundary")
            audio, words = bytearray(), []
            async for ch in com.stream():
                if ch["type"] == "audio":
                    audio.extend(ch["data"])
                elif ch["type"] == "WordBoundary":
                    words.append([ch["text"], ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7])
            return bytes(audio), words

        audio, words = asyncio.run(run())
        x = decode_audio(audio)
        return x, words or None


class ElevenLabsProvider(TTSProvider):
    name = "elevenlabs"
    online = True
    license = "ElevenLabs API with the user's own key; the user's ElevenLabs plan terms apply."
    URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps"

    def __init__(self, key: str, voice_id: str = "", model: str = "eleven_multilingual_v2"):
        self.key, self.voice_id, self.model = (key or "").strip(), (voice_id or "").strip(), model

    def available(self):
        return bool(self.key and self.voice_id)

    def synthesize(self, text, voice, speed, lang):
        import urllib.request

        body = json.dumps(
            {
                "text": text,
                "model_id": self.model,
                "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "speed": max(0.7, min(1.2, speed))},
            }
        ).encode()
        req = urllib.request.Request(self.URL.format(voice=self.voice_id), data=body, method="POST")
        req.add_header("xi-api-key", self.key)
        req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=90) as r:
            data = json.loads(r.read().decode())
        x = decode_audio(base64.b64decode(data["audio_base64"]))
        al = data.get("alignment") or {}
        return x, chars_to_words(
            al.get("characters", []), al.get("character_start_times_seconds", []), al.get("character_end_times_seconds", [])
        )


def chars_to_words(chars, starts, ends):
    words, cur, a, b = [], "", None, None
    for c, s, e in zip(chars, starts, ends):
        if c.isspace():
            if cur:
                words.append([cur, a, b])
            cur, a = "", None
            continue
        if a is None:
            a = s
        cur += c
        b = e
    if cur:
        words.append([cur, a, b])
    return words or None


def decode_audio(data: bytes) -> np.ndarray:
    """mp3/wav bytes -> mono float32 at SR via ffmpeg."""
    r = subprocess.run(
        [ffmpeg_bin(), "-loglevel", "error", "-i", "pipe:0", "-ac", "1", "-ar", str(SR), "-f", "f32le", "pipe:1"],
        input=data,
        capture_output=True,
        **proc_kwargs(),
    )
    if r.returncode != 0:
        raise VoiceError("could not decode the voice audio: " + r.stderr.decode(errors="replace")[-300:])
    return np.frombuffer(r.stdout, np.float32).copy()


class VoiceChain:
    """Ordered providers with retry -> fallback -> skip-with-warning. Used by the timeline compiler via .synth()."""

    def __init__(self, providers: list[TTSProvider], cache_dir: Path, log=print, retries=2):
        self.providers = [p for p in providers if p.available()]
        if not self.providers:
            raise VoiceError(
                "No voice is available. The offline voices are not installed: open the app and click Download voices "
                "(or run: python -m engine.film setup)."
            )
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.log, self.retries = log, retries
        self.warnings, self.used = [], {}
        self.failed = 0
        self.total = 0

    def _key(self, text, voice, speed, lang):
        return hashlib.sha1(f"{text}|{voice}|{speed:.3f}|{lang}|{[p.name for p in self.providers]}|v4".encode()).hexdigest()[:20]

    def synth(self, text, voice, speed, lang, _cache_unused=None):
        """-> (mono float32 at SR normalised to -16 LUFS, [[word, start, end], ...])"""
        self.total += 1
        text = re.sub(r"\s+", " ", text).strip()
        key = self._key(text, voice, speed, lang)
        wav, meta = self.cache / f"{key}.wav", self.cache / f"{key}.json"
        if wav.exists() and meta.exists():
            x, _ = sf.read(wav, dtype="float32")
            m = json.loads(meta.read_text())
            self.used[m["provider"]] = self.used.get(m["provider"], 0) + 1
            return x, m["words"]
        last = None
        for prov in self.providers:
            for attempt in range(self.retries):
                try:
                    x, words = prov.synthesize(text, voice, speed, lang)
                    if x is None or x.size < int(0.05 * SR):
                        raise VoiceError("empty audio")
                    x = normalize(trim_silence(np.asarray(x, np.float32)))
                    words = words or word_times(x, text)
                    sf.write(wav, x, SR, subtype="FLOAT")
                    meta.write_text(json.dumps({"provider": prov.name, "words": words, "text": text}))
                    self.used[prov.name] = self.used.get(prov.name, 0) + 1
                    if prov is not self.providers[0]:
                        self.warnings.append(f"'{text[:50]}' was voiced by the fallback voice ({prov.name})")
                    return x, words
                except Exception as e:  # retry this sentence, then the next provider
                    last = e
                    if attempt + 1 < self.retries:
                        time.sleep(0.5)
        self.failed += 1
        msg = f"could not voice '{text[:60]}' ({last}); captions only for this sentence"
        self.warnings.append(msg)
        self.log("  warning: " + msg)
        if self.total >= 10 and self.failed / self.total > 0.2:
            raise VoiceError(f"Narration failed for {self.failed} of {self.total} sentences. Last error: {last}")
        dur = max(1.0, len(text.split()) * 0.4)
        return np.zeros(int(dur * SR), np.float32), None


def make_chain(settings: dict, cache_dir: Path, log=print) -> VoiceChain:
    """Order: Kokoro (offline) -> edge-tts (if enabled) -> ElevenLabs (if a key is set). settings['voice_provider']
    can put ElevenLabs first when the user prefers it."""
    kok = KokoroProvider(Path(cache_dir) / "kokoro")
    edge = EdgeProvider()
    eleven = ElevenLabsProvider(settings.get("elevenlabs_key", ""), settings.get("elevenlabs_voice", ""))
    chain = [kok]
    if settings.get("edge_fallback"):
        chain.append(edge)
    if eleven.available():
        if settings.get("voice_provider") == "elevenlabs":
            chain.insert(0, eleven)
        else:
            chain.append(eleven)
    return VoiceChain(chain, Path(cache_dir) / "clips", log=log)


def preview(voice: str, lang: str, settings: dict, cache_dir: Path) -> Path:
    """Five-second sample of a voice -> wav path."""
    chain = make_chain(settings, cache_dir)
    x, _ = chain.synth(PREVIEW_TEXT.get(lang, PREVIEW_TEXT["en"]), voice, 0.92, lang)
    out = Path(cache_dir) / f"preview_{voice}_{lang}.wav"
    sf.write(out, x, SR, subtype="PCM_16")
    return out


def to_wav_bytes(x: np.ndarray) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, x, SR, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def resample(x: np.ndarray, sr: int) -> np.ndarray:
    if sr == SR:
        return x
    from math import gcd

    g = gcd(SR, sr)
    return resample_poly(x, SR // g, sr // g).astype(np.float32)


os.environ.setdefault("PYTHONIOENCODING", "utf-8")
