"""Where things live, for both the frozen Windows app and a source checkout."""

from __future__ import annotations

import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
# read-only resources (engine, ui, built-in templates, fonts, ffmpeg)
RES = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def _base(env, fallback):
    v = os.environ.get(env)
    return Path(v) if v else fallback


if os.name == "nt":
    DATA = _base("APPDATA", Path.home() / "AppData" / "Roaming") / "StoryFilmStudio"
    LOCAL = _base("LOCALAPPDATA", Path.home() / "AppData" / "Local") / "StoryFilmStudio"
else:
    DATA = Path.home() / ".story-film-studio"
    LOCAL = DATA

SETTINGS_FILE = DATA / "settings.json"
USER_TEMPLATES = DATA / "templates"
BUILTIN_TEMPLATES = RES / "templates"
CACHE = LOCAL / "cache"
LOGS = LOCAL / "logs"
UI_DIR = RES / "ui"
FFMPEG_DIR = RES / "ffmpeg"


def default_projects_dir() -> Path:
    docs = Path.home() / "Documents"
    return (docs if docs.exists() else Path.home()) / "Story Films"


def setup_tls():
    """Verify HTTPS with the operating system's own certificate store (Windows CryptoAPI): it fetches missing
    root certificates on demand and trusts certificates that antivirus web-shields install. Falls back to the
    certifi bundle when truststore is unavailable."""
    try:
        import truststore

        truststore.inject_into_ssl()
        return "system"
    except Exception:
        try:
            import certifi

            os.environ.setdefault("SSL_CERT_FILE", certifi.where())
            return "certifi"
        except Exception:
            return "default"


def setup_environment():
    """Point the engine at the app's cache and bundled ffmpeg; make folders; system TLS verification."""
    setup_tls()
    for d in (DATA, USER_TEMPLATES, CACHE, LOGS):
        d.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("STORY_FILM_CACHE", str(CACHE))
    if FFMPEG_DIR.exists():
        os.environ["STORY_FILM_FFMPEG_DIR"] = str(FFMPEG_DIR)
        os.environ["PATH"] = str(FFMPEG_DIR) + os.pathsep + os.environ.get("PATH", "")
    if str(RES) not in sys.path:
        sys.path.insert(0, str(RES))
