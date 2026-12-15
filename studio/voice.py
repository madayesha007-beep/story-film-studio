"""Offline narration voices (Kokoro, about 350 MB): download once, automatically, with progress."""

from __future__ import annotations

import urllib.request

from engine.common import KOKORO_MODEL, KOKORO_URL, KOKORO_VOICES, FilmError


def ready() -> bool:
    return all(p.exists() and p.stat().st_size > 1_000_000 for p in (KOKORO_MODEL, KOKORO_VOICES))


def ensure(job) -> None:
    """Download any missing voice file. Safe to call before every step that needs the voice."""
    files = [p for p in (KOKORO_MODEL, KOKORO_VOICES) if not (p.exists() and p.stat().st_size > 1_000_000)]
    if not files:
        return
    KOKORO_MODEL.parent.mkdir(parents=True, exist_ok=True)
    job.log("The offline voices are not installed yet. Downloading them once (about 350 MB) ...")
    for i, path in enumerate(files):
        job.set_stage(f"downloading voices {i + 1}/{len(files)}")
        tmp = path.with_suffix(".part")
        req = urllib.request.Request(KOKORO_URL + path.name, headers={"User-Agent": "StoryFilmStudio"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                got = 0
                while True:
                    if job.cancel.is_set():
                        raise FilmError("cancelled")
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    if total:
                        job.progress = (i + got / total) / len(files)
            if total and tmp.stat().st_size < total:
                raise FilmError("The voice download was interrupted. Check your internet and try again.")
            tmp.replace(path)
        except OSError as e:
            tmp.unlink(missing_ok=True)
            raise FilmError(f"Could not download the voices ({e}). Check your internet connection and try again.")
    job.set_stage("")
    job.progress = None
    job.log("Voices installed.")
