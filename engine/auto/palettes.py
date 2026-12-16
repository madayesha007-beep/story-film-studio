"""Emotion -> colour system. Every beat gets a palette from its emotion; a palette change is a retention device."""

from __future__ import annotations

PALETTES = {
    # name: glow/accent, background tint, engine light for the set, music mood
    "calm_white": {"glow": "#FFFFFF", "bg": "#07090F", "light": "neutral", "mood": "tender"},
    "warm_amber": {"glow": "#FFB347", "bg": "#1A0F05", "light": "warm", "mood": "memory"},
    "cold_blue": {"glow": "#5AA9FF", "bg": "#060B16", "light": "cold", "mood": "heartbreak"},
    "humble_green": {"glow": "#3DFFA0", "bg": "#04110C", "light": "neutral", "mood": "hope"},
    "ego_red": {"glow": "#FF3B4E", "bg": "#14040A", "light": "neutral", "mood": "tension"},
    "gold_victory": {"glow": "#FFD84A", "bg": "#120E03", "light": "warm", "mood": "hope"},
    "violet_mystery": {"glow": "#B57CFF", "bg": "#0B0614", "light": "night", "mood": "uneasy"},
    "grief_grey": {"glow": "#9AA3AF", "bg": "#0B0C0E", "light": "hospital", "mood": "tragic"},
    "dawn_pink": {"glow": "#FF8FB1", "bg": "#14080D", "light": "sunrise", "mood": "hope"},
}

EMOTIONS = {
    # emotion: palette, music mood
    "calm": ("calm_white", "tender"),
    "warmth": ("warm_amber", "tender"),
    "memory": ("warm_amber", "memory"),
    "joy": ("gold_victory", "hope"),
    "triumph": ("gold_victory", "hope"),
    "pride": ("ego_red", "tension"),
    "anger": ("ego_red", "tension"),
    "shame": ("cold_blue", "heartbreak"),
    "guilt": ("cold_blue", "heartbreak"),
    "loneliness": ("cold_blue", "empty"),
    "fear": ("violet_mystery", "tension"),
    "mystery": ("violet_mystery", "uneasy"),
    "grief": ("grief_grey", "tragic"),
    "hope": ("dawn_pink", "hope"),
    "gratitude": ("humble_green", "hope"),
    "determination": ("humble_green", "hope"),
}

# words an AI writer may use for an emotion -> our emotion
EMOTION_SYNONYMS = {
    "sad": "grief",
    "sadness": "grief",
    "loss": "grief",
    "regret": "guilt",
    "remorse": "guilt",
    "lonely": "loneliness",
    "isolation": "loneliness",
    "happy": "joy",
    "happiness": "joy",
    "love": "warmth",
    "comfort": "warmth",
    "nostalgia": "memory",
    "tension": "fear",
    "anxiety": "fear",
    "dread": "fear",
    "suspense": "mystery",
    "curiosity": "mystery",
    "ego": "pride",
    "arrogance": "pride",
    "rage": "anger",
    "frustration": "anger",
    "humility": "gratitude",
    "growth": "determination",
    "discipline": "determination",
    "resilience": "determination",
    "redemption": "hope",
    "relief": "hope",
    "victory": "triumph",
    "success": "triumph",
    "neutral": "calm",
    "peace": "calm",
}

TONES = ["regret", "redemption", "discipline", "gratitude", "humility", "resilience"]


def hex_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def normalize_emotion(e) -> str:
    e = str(e or "calm").strip().lower()
    if e in EMOTIONS:
        return e
    return EMOTION_SYNONYMS.get(e, "calm")


def palette_for(emotion: str, fixed: str | None = None) -> str:
    if fixed and fixed in PALETTES:
        return fixed
    return EMOTIONS[normalize_emotion(emotion)][0]


def mood_for(emotion: str) -> str:
    return EMOTIONS[normalize_emotion(emotion)][1]
