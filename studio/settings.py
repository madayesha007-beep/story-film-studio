"""User settings (stored in the user's own AppData folder)."""

from __future__ import annotations

import json

from .paths import SETTINGS_FILE, default_projects_dir

MODELS = {
    "claude-opus-5-5": "Claude Opus 5.5 (best quality)",
    "claude-sonnet-5-5": "Claude Sonnet 5.5 (cheaper, faster)",
}

DEFAULTS = {
    "writer": "manual",  # manual (free copy & paste) | gemini (free key) | claude (paid key)
    "gemini_key": "",
    "gemini_model": "gemini-flash-latest",
    "api_key": "",
    "model": "claude-opus-5-5",
    "effort": "high",
    "workers": 0,  # 0 = automatic (3 on 8 GB machines)
    "projects_dir": "",
    "auto_update": True,
    "channel_name": "KHANOO",
}


def load() -> dict:
    s = dict(DEFAULTS)
    try:
        s.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    if not s.get("projects_dir"):
        s["projects_dir"] = str(default_projects_dir())
    if s.get("model") not in MODELS:
        s["model"] = DEFAULTS["model"]
    return s


def save(s: dict) -> None:
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    clean = {k: s.get(k, v) for k, v in DEFAULTS.items()}
    clean["projects_dir"] = s.get("projects_dir") or ""
    SETTINGS_FILE.write_text(json.dumps(clean, indent=2), encoding="utf-8")


def public(s: dict) -> dict:
    """Settings safe to show in the UI: the API key is masked."""
    out = dict(s)
    k = s.get("api_key") or ""
    out["api_key"] = ""
    out["api_key_set"] = bool(k)
    out["api_key_hint"] = (k[:7] + "…" + k[-4:]) if len(k) > 12 else ""
    g = s.get("gemini_key") or ""
    out["gemini_key"] = ""
    out["gemini_key_set"] = bool(g)
    out["gemini_key_hint"] = (g[:6] + "\u2026" + g[-4:]) if len(g) > 12 else ""
    out["models"] = MODELS
    from .llm import WRITERS

    out["writers"] = WRITERS
    return out
