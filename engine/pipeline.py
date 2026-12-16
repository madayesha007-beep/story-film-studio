"""One build pipeline shared by the CLI (Claude Code skill) and the desktop app.

plan()  : voice the script and time everything  -> build/plan.json
build() : plan + audio + video + mux + QC + thumbnails + metadata + upload sheet -> out/
"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from .common import FilmError, ffmpeg_bin, fmt_time, proc_kwargs


def _noop(*a, **k):
    pass


def plan(tl: dict, project: Path, log=print):
    from . import timeline

    t0 = time.time()
    log("Voicing the script and timing every scene ...")
    pl, clips = timeline.compile_plan(tl, project, log)
    (project / "build").mkdir(parents=True, exist_ok=True)
    (project / "build" / "plan.json").write_text(json.dumps(pl))
    log(f"Plan ready in {time.time() - t0:.0f}s: total {fmt_time(pl['duration'])}")
    return pl, clips


def timing_report(pl) -> dict:
    marks = pl["chapters"]
    q = [s for s in pl["segments"] if s["kind"] == "card" and s["type"] == "question"][0]
    rows = []
    for i, m in enumerate(marks):
        end = marks[i + 1]["t"] if i + 1 < len(marks) else q["t0"]
        rows.append({"start": fmt_time(m["t"]), "seconds": round(end - m["t"], 1), "title": m["title"]})
    tgt = pl.get("target_minutes")
    diff = (pl["duration"] - tgt * 60) if tgt else 0.0
    return {
        "total": pl["duration"],
        "total_text": fmt_time(pl["duration"]),
        "target_minutes": tgt,
        "diff": round(diff, 1),
        "chapters": rows,
    }


def build(
    tl: dict,
    project: Path,
    full=False,
    vertical=False,
    chapter=None,
    workers=None,
    log=print,
    progress=None,
    cancel=None,
    stage=None,
):
    """Full build. stage(name) is called at each phase; progress(fraction 0..1) during video."""
    from . import mix, qc, render, thumbs

    stage = stage or _noop
    progress = progress or _noop
    project = Path(project)
    out = project / "out"
    out.mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    stage("voice")
    pl, clips = plan(tl, project, log)
    if cancel is not None and cancel.is_set():
        raise FilmError("cancelled")
    stage("audio")
    audio_dir = project / "audio"
    master = audio_dir / "master.wav"
    log("Mixing narration, music, sound effects and ambience ...")
    stems, used = mix.build_stems(pl, clips, log)
    mixed = mix.mixdown(stems, pl.get("mix"))
    audio_dir.mkdir(exist_ok=True)
    loud = mix.master(mixed, project / "build", master, log)
    del mixed
    mix.write_stems(stems, used, audio_dir, pl, clips)
    del stems
    if cancel is not None and cancel.is_set():
        raise FilmError("cancelled")
    if full:
        W, H = (1080, 1920) if vertical else (1920, 1080)
    else:
        W, H = (540, 960) if vertical else (960, 540)
    t0, t1 = 0.0, pl["duration"]
    name = "story_vertical" if vertical else "story"
    if chapter is not None:
        marks = pl["chapters"]
        idx = [i for i, m in enumerate(marks) if (m.get("chapter") or 0) == chapter]
        if not idx:
            raise FilmError(f"no chapter {chapter} (the cold open is 0)")
        i = idx[0]
        t0 = marks[i]["t"]
        t1 = marks[i + 1]["t"] if i + 1 < len(marks) else pl["duration"]
        name = f"chapter_{chapter}" + ("_vertical" if vertical else "")
    stage("video")
    log(f"Rendering video {W}x{H} ({fmt_time(t0)} to {fmt_time(t1)}) ...")
    vid = project / "build" / f"{name}_video.mp4"
    render.render_video(
        project / "build" / "plan.json",
        vid,
        W,
        H,
        vertical,
        t0,
        t1,
        workers,
        crf=18 if full else 20,
        preset="medium" if full else "veryfast",
        log=log,
        progress=lambda d, n: progress(d / max(1, n)),
        cancel=cancel,
    )
    stage("mux")
    final = out / f"{name}.mp4"
    r = subprocess.run(
        [
            ffmpeg_bin(),
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(vid),
            "-ss",
            f"{t0:.3f}",
            "-t",
            f"{t1 - t0:.3f}",
            "-i",
            str(master),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-shortest",
            "-movflags",
            "+faststart",
            str(final),
        ],
        capture_output=True,
        text=True,
        **proc_kwargs(),
    )
    if r.returncode != 0:
        raise FilmError("mux failed: " + r.stderr[-600:])
    vid.unlink(missing_ok=True)
    stage("qc")
    log("Quality check ...")
    report = qc.run(pl, out, master, loud, vertical=vertical, log=log)
    stage("publish")
    log("Thumbnails, metadata and upload sheet ...")
    if not thumbs.make_all(pl, out):
        qc.thumbnail(pl, out / "thumbnail.jpg")
    qc.metadata(pl, out / "metadata.txt")
    try:
        from .upload_sheet import write_upload_sheet

        write_upload_sheet(pl, out)
    except ImportError:
        log("  (python-docx not installed: skipped the Word upload sheet)")
    log(f"Done in {time.time() - t_start:.0f}s -> {final}")
    return {"video": str(final), "report": report, "plan": pl, "seconds": round(time.time() - t_start)}
