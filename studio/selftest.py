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


def run_auto(argv) -> int:
    """--selftest-auto [minutes]: a complete one-click project with the offline writer, no key, no manual steps.
    Checks the finished MP4 against the acceptance criteria and prints verify.json."""
    t0 = time.time()
    log = lambda m: print(m, flush=True)  # noqa: E731
    minutes = 3
    if "--selftest-auto" in argv:
        i = argv.index("--selftest-auto")
        if i + 1 < len(argv) and argv[i + 1].isdigit():
            minutes = int(argv[i + 1])
    from engine.common import ffmpeg_bin

    log(f"ffmpeg: {ffmpeg_bin()}")
    from studio.paths import setup_tls

    log(f"tls: {setup_tls()}")
    _ensure_voice(log)
    from engine.auto.pipeline import AutoFilm
    from engine.auto.verify import verify

    from .paths import LOCAL

    work = LOCAL / "selftest-auto" / f"{minutes}min"
    shutil.rmtree(work, ignore_errors=True)
    params = {"target_minutes": minutes, "format": "both" if "--both" in argv else "long_16x9", "seed": 7, "allow_repeat": True}
    af = AutoFilm(
        work, params, {"voice": "am_michael", "workers": 2}, log=log, stage_cb=lambda *a: None, preview="--preview" in argv
    )
    res = af.run()
    v = verify(work, minutes)
    log(json.dumps(v, indent=1))
    bad = []
    for name, f in v["files"].items():
        if abs(f["duration_off"]) > 0.05:
            bad.append(f"{name}: duration {f['duration']} s is {f['duration_off']:+.1%} off")
        if not (-15.0 <= f["loudness"]["ebur128_I"] <= -13.0):
            bad.append(f"{name}: loudness {f['loudness']['ebur128_I']} LUFS")
        if f["loudness"]["ebur128_true_peak"] > -0.95:
            bad.append(f"{name}: true peak {f['loudness']['ebur128_true_peak']} dBTP")
        if (
            f["video"]["codec"] != "h264"
            or f["video"]["pix_fmt"] != "yuv420p"
            or f["audio"]["codec"] != "aac"
            or not f["faststart"]
        ):
            bad.append(f"{name}: format {f['video']} {f['audio']} faststart={f['faststart']}")
        for d in f["caption_drift"]:
            if d["drift_ms"] is None or abs(d["drift_ms"]) > 150:
                bad.append(f"{name}: caption drift {d}")
        if f["voice_starts_at"] is None or f["voice_starts_at"] > 0.5:
            bad.append(f"{name}: voice starts at {f['voice_starts_at']}")
    c = v["checks"]
    if c["last_two_cards"] != ["question", "end"] or not c["question_ends_with_q"] or not c["hook_caption_in_first_3s"]:
        bad.append(f"cards/hook: {c}")
    if c["voice_failures"]:
        bad.append(f"voice failures: {c['voice_failures']}")
    if bad:
        log("SELFTEST-AUTO FAILED:\n  " + "\n  ".join(bad))
        return 1
    log(f"SELFTEST-AUTO PASSED: {res['title']}, {res['duration']:.1f} s video in {time.time() - t0:.0f}s")
    return 0
