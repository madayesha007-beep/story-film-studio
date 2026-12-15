"""Headless self-test: every bundled part works on this machine (used by CI on the Windows build).

Downloads the voice model if needed, voices and renders the short example film at preview size,
then checks the QC report. No Claude API key needed. Exit code 0 = pass.
"""

from __future__ import annotations

import json
import shutil
import tempfile
import time
import urllib.request
from pathlib import Path


def _ensure_voice(log):
    from engine.common import KOKORO_MODEL, KOKORO_URL, KOKORO_VOICES

    KOKORO_MODEL.parent.mkdir(parents=True, exist_ok=True)
    for p in (KOKORO_MODEL, KOKORO_VOICES):
        if not p.exists() or p.stat().st_size < 1_000_000:
            log(f"downloading {p.name} ...")
            req = urllib.request.Request(KOKORO_URL + p.name, headers={"User-Agent": "StoryFilmStudio-selftest"})
            with urllib.request.urlopen(req, timeout=120) as r, open(p, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)


def run(argv) -> int:
    t0 = time.time()
    log = lambda m: print(m, flush=True)  # noqa: E731
    from engine import pipeline
    from engine.common import ffmpeg_bin
    from studio.paths import RES

    log(f"ffmpeg: {ffmpeg_bin()}")
    from studio.paths import setup_tls

    log(f"tls: {setup_tls()}")
    import os

    if os.name == "nt":  # the window component must be bundled too
        try:
            import webview  # noqa: F401
            from webview.platforms import winforms  # noqa: F401  (loads pythonnet / WebView2 bindings)

            log("window component: OK")
        except Exception as e:
            log(f"SELFTEST FAILED: window component missing ({e})")
            return 1
    _ensure_voice(log)
    tl = json.loads((RES / "reference" / "example_timeline.json").read_text(encoding="utf-8"))
    tl["chapters"] = tl["chapters"][:2]  # cold open + first chapter keeps the test short
    tl["target_minutes"] = None
    work = Path(tempfile.mkdtemp(prefix="sfs-selftest-"))
    try:
        res = pipeline.build(tl, work, full=False, workers=2, log=log)
        rep = res["report"]
        must = {"loudness", "true_peak", "no_clipping", "question_key_word_solid", "sound_effects", "captions"}
        bad = [c for c in rep["checks"] if c["name"] in must and not c["ok"]]
        out = work / "out"
        for f in ("story.mp4", "preview.jpg", "metadata.txt", "thumbnail.jpg"):
            if not (out / f).exists():
                bad.append({"name": f, "detail": "missing"})
        if bad:
            log("SELFTEST FAILED: " + json.dumps(bad))
            return 1
        log(f"SELFTEST PASSED in {time.time() - t0:.0f}s")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)
