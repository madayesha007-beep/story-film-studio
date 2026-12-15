"""Auto-update from GitHub Releases: check the latest release, download the installer, run it."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import urllib.request
from pathlib import Path

from . import __version__
from .paths import RES

UA = {"User-Agent": "StoryFilmStudio-Updater", "Accept": "application/vnd.github+json"}


def _repo():
    """owner/name of the GitHub repository; written into the app by the build pipeline."""
    try:
        return json.loads((RES / "studio" / "update_source.json").read_text())["repo"]
    except (OSError, ValueError, KeyError):
        return None


def _ver(tag: str):
    parts = []
    for x in tag.lstrip("vV").split("."):
        num = "".join(ch for ch in x if ch.isdigit())
        parts.append(int(num) if num else 0)
    return tuple(parts + [0] * (3 - len(parts)))


def check():
    repo = _repo()
    if not repo:
        return {"available": False, "current": __version__, "reason": "updates are not configured in this build"}
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest", headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            rel = json.loads(r.read().decode())
    except Exception as e:
        return {"available": False, "current": __version__, "reason": f"could not check for updates ({e})"}
    tag = rel.get("tag_name", "0")
    asset = next((a for a in rel.get("assets", []) if a["name"].lower().endswith(".exe")), None)
    newer = _ver(tag) > _ver(__version__)
    return {
        "available": bool(newer and asset),
        "current": __version__,
        "latest": tag.lstrip("vV"),
        "notes": (rel.get("body") or "")[:3000],
        "url": asset["browser_download_url"] if asset else None,
        "size": asset["size"] if asset else 0,
        "name": asset["name"] if asset else None,
    }


def download_and_run(info: dict, progress=None) -> str:
    """Download the installer and start it (it closes this app, upgrades in place, keeps films and settings)."""
    url, name = info["url"], info["name"]
    dst = Path(tempfile.gettempdir()) / name
    req = urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]})
    with urllib.request.urlopen(req, timeout=60) as r, open(dst, "wb") as f:
        total = int(r.headers.get("Content-Length") or info.get("size") or 0)
        got = 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
            if progress and total:
                progress(got / total)
    if os.name == "nt":
        subprocess.Popen([str(dst), "/SILENT", "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS"], close_fds=True)
    return str(dst)
