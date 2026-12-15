"""Shared constants, paths, easing, color parsing and font loading."""

from __future__ import annotations

import math
import os
import re
from functools import lru_cache
from pathlib import Path

from PIL import ImageColor, ImageFont

ENGINE_DIR = Path(__file__).resolve().parent
SKILL_DIR = ENGINE_DIR.parent
FONT_DIR = SKILL_DIR / "assets" / "fonts"
CACHE_DIR = Path(os.environ.get("STORY_FILM_CACHE", Path.home() / ".cache" / "story-film"))
MODEL_DIR = CACHE_DIR / "models"
KOKORO_MODEL = MODEL_DIR / "kokoro-v1.0.onnx"
KOKORO_VOICES = MODEL_DIR / "voices-v1.0.bin"
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"

# World (design) space: every set is laid out on a 1920x1080 stage.
WORLD_W, WORLD_H = 1920, 1080
GROUND = 880  # floor line y
SEAT_TOP = 84  # height of every chair/bench/bed-edge seat above GROUND
FPS = 30
SR = 48000  # audio sample rate

BG = (10, 10, 12)  # near-black background


def ffmpeg_bin(name: str = "ffmpeg") -> str:
    """Bundled ffmpeg (Windows app sets STORY_FILM_FFMPEG_DIR) or the one on PATH."""
    d = os.environ.get("STORY_FILM_FFMPEG_DIR")
    if d:
        p = Path(d) / (name + (".exe" if os.name == "nt" else ""))
        if p.exists():
            return str(p)
    return name


def proc_kwargs() -> dict:
    """Run child processes without flashing console windows on Windows."""
    return {"creationflags": 0x08000000} if os.name == "nt" else {}


def total_ram_gb() -> float:
    try:
        import psutil

        return psutil.virtual_memory().total / 2**30
    except Exception:
        return 16.0


def default_workers() -> int:
    """Render processes: leave headroom on 8 GB machines."""
    n = os.cpu_count() or 2
    if total_ram_gb() < 12:
        return max(1, min(3, n - 1))
    return max(1, min(n, 8))


class FilmError(Exception):
    """A user-facing error with a clear message (bad timeline, missing model...)."""


# ---------------------------------------------------------------- easing
def clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v


def lerp(a, b, u):
    return a + (b - a) * u


def ease_io(u):
    """Smooth cubic ease-in-out on [0,1]."""
    u = clamp(u)
    return u * u * (3 - 2 * u)


def ease_io5(u):
    """Quintic smootherstep, for slow cinematic camera moves."""
    u = clamp(u)
    return u * u * u * (u * (u * 6 - 15) + 10)


def ease_out(u):
    u = clamp(u)
    return 1 - (1 - u) ** 3


def ease_in(u):
    u = clamp(u)
    return u**3


# ---------------------------------------------------------------- colors
_EXTRA_COLORS = {
    "rosegold": "#B76E79",
    "neongreen": "#39FF14",
    "neonblue": "#1F51FF",
    "neonpink": "#FF10F0",
    "babypink": "#F4C2C2",
    "babyblue": "#89CFF0",
    "skyblue": "#87CEEB",
    "emerald": "#50C878",
    "mint": "#98FF98",
    "mintgreen": "#98FF98",
    "peach": "#FFB07C",
    "copper": "#B87333",
    "bronze": "#CD7F32",
    "ruby": "#E0115F",
    "sapphire": "#0F52BA",
    "amber": "#FFBF00",
    "lilac": "#C8A2C8",
    "mauve": "#E0B0FF",
    "rose": "#FF66A6",
    "cherry": "#DE3163",
    "electricblue": "#7DF9FF",
    "royalblue": "#4169E1",
    "lime": "#32CD32",
    "aqua": "#00FFFF",
    "magenta": "#FF00FF",
    "cyan": "#00FFFF",
    "golden": "#FFD700",
    "gold": "#FFD700",
    "yellow": "#FFE135",
    "purple": "#A64DFF",
    "violet": "#9B5CFF",
    "blue": "#2E7BFF",
    "green": "#2EE65C",
    "orange": "#FF8C1A",
    "pink": "#FF5FB4",
    "teal": "#14C8B4",
    "turquoise": "#30D5C8",
    "lavender": "#B57EDC",
    "coral": "#FF7F50",
    "white": "#FFFFFF",
    "silver": "#C0C0C0",
    "maroon": "#B03060",
    "navy": "#3A5BD9",
    "indigo": "#6F42FF",
    "crimson": "#DC143C",
    "scarlet": "#FF2400",
    "red": "#FF2A2A",
}


def parse_color(name: str) -> tuple[int, int, int]:
    """Turn any color name or hex into RGB. No silent fallback: unknown -> FilmError."""
    if not isinstance(name, str) or not name.strip():
        raise FilmError("color is empty: give a color name (e.g. Gold) or a hex like #FFD700")
    raw = name.strip()
    key = re.sub(r"[\s_\-]+", "", raw.lower())
    if key in _EXTRA_COLORS:
        return ImageColor.getrgb(_EXTRA_COLORS[key])
    try:
        return ImageColor.getrgb(raw if raw.startswith("#") else key)
    except ValueError:
        raise FilmError(f"unknown color '{raw}': use a common color name or a hex code like #FFB000")


def parse_colors(name: str) -> list:
    """One or two colours: "Gold", "red and purple", "teal/pink", "#ff0000 + #8000ff"."""
    if not isinstance(name, str):
        raise FilmError("color must be text")
    parts = [p for p in re.split(r"\s*(?:,|&|/|\+|\band\b)\s*", name.strip(), flags=re.I) if p.strip()]
    if not parts:
        raise FilmError("color is empty")
    if len(parts) > 2:
        raise FilmError(f"use one or two colours, got {len(parts)}: {parts}")
    return [parse_color(p) for p in parts]


def luminance(rgb) -> float:
    r, g, b = (c / 255 for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


# ---------------------------------------------------------------- fonts
FONT_FILES = {
    "latin": {
        "title": "Anton-Regular.ttf",
        "caption": "Poppins-SemiBold.ttf",
        "bold": "Poppins-Bold.ttf",
        "line": "Poppins-MediumItalic.ttf",
    },
    "hi": {"title": "Hind-Bold.ttf", "caption": "Hind-SemiBold.ttf", "bold": "Hind-Bold.ttf", "line": "Hind-SemiBold.ttf"},
    "ur": {
        "title": "Gulzar-Regular.ttf",
        "caption": "Gulzar-Regular.ttf",
        "bold": "Gulzar-Regular.ttf",
        "line": "Gulzar-Regular.ttf",
    },
}


def script_of(lang: str) -> str:
    return {"hi": "hi", "ur": "ur"}.get(lang, "latin")


@lru_cache(maxsize=256)
def font(lang: str, role: str, size: int) -> ImageFont.FreeTypeFont:
    path = FONT_DIR / FONT_FILES[script_of(lang)][role]
    layout = ImageFont.Layout.RAQM if script_of(lang) != "latin" else ImageFont.Layout.BASIC
    return ImageFont.truetype(str(path), max(8, int(size)), layout_engine=layout)


@lru_cache(maxsize=256)
def font_latin(role: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / FONT_FILES["latin"][role]), max(8, int(size)))


def fmt_time(sec: float) -> str:
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def stable_seed(*parts) -> int:
    """Deterministic seed from strings/numbers (python's hash() is salted)."""
    h = 2166136261
    for p in parts:
        for ch in str(p).encode():
            h = ((h ^ ch) * 16777619) & 0xFFFFFFFF
    return h


def deg(a):
    return math.radians(a)
