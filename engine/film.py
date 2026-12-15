"""story-film command line.

  python -m engine.film setup                      install deps + download the voice model (once)
  python -m engine.film validate timeline.json     check the timeline (instant, no rendering)
  python -m engine.film plan timeline.json         voice the script, print timing per chapter vs target
  python -m engine.film build timeline.json        full film -> out/story.mp4 (+ preview, QC, thumbnail, metadata)
        [--full] 1920x1080 (default preview 960x540)   [--vertical] 9:16 cut -> out/story_vertical.mp4
        [--chapter N] render one chapter only            [--workers N]
  python -m engine.film still timeline.json --at 42.5   one frame -> out/still.png
  python -m engine.film sheets                     pose + set reference sheets -> out/
  python -m engine.film thumbs timeline.json       re-make the A/B/C thumbnails only -> out/thumbnails/
Run from the project folder (outputs go to ./out, ./audio, ./build); put the skill folder on PYTHONPATH
or run with:  python /path/to/story-film/engine/film.py ...
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "engine"

from engine.common import KOKORO_MODEL, KOKORO_URL, KOKORO_VOICES, MODEL_DIR, FilmError, fmt_time  # noqa: E402


def log(msg):
    print(msg, flush=True)


def cmd_setup(args):
    need = []
    for mod, pkg in (
        ("numpy", "numpy"),
        ("PIL", "pillow"),
        ("scipy", "scipy"),
        ("soundfile", "soundfile"),
        ("kokoro_onnx", "kokoro-onnx"),
    ):
        try:
            __import__(mod)
        except ImportError:
            need.append(pkg)
    if need:
        log(f"installing {' '.join(need)} ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", *need])
    from engine.common import ffmpeg_bin

    if not shutil.which(ffmpeg_bin()):
        raise FilmError("ffmpeg not found: install it (apt install ffmpeg / brew install ffmpeg / winget install ffmpeg)")
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    import urllib.request

    for path in (KOKORO_MODEL, KOKORO_VOICES):
        if path.exists() and path.stat().st_size > 1_000_000:
            continue
        log(f"downloading {path.name} ...")
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(KOKORO_URL + path.name, tmp)
        tmp.rename(path)
    from PIL import features

    if not features.check("raqm"):
        log("note: Pillow has no libraqm; Hindi/Urdu captions need it (English works).")
    log("setup complete")


def _load(path):
    from engine import timeline

    return timeline.load(Path(path))


def cmd_validate(args):
    from engine import timeline

    tl = _load(args.timeline)
    warns = timeline.validate(tl)
    for w in warns:
        log(f"warning {w}")
    n_sc = sum(len(c["scenes"]) for c in tl["chapters"])
    words = sum(len(b.get("say", "").split()) for c in tl["chapters"] for s in c["scenes"] for b in s["beats"])
    log(
        f"OK: {len(tl['chapters'])} chapters, {n_sc} scenes, {words} narration words (~{words / 140:.1f} min of voice at 140 wpm)"
    )


def _compile(tl, project):
    from engine import pipeline

    return pipeline.plan(tl, project, log)


def _timing_table(plan):
    marks = plan["chapters"]
    q = [s for s in plan["segments"] if s["kind"] == "card" and s["type"] == "question"][0]
    for i, m in enumerate(marks):
        end = marks[i + 1]["t"] if i + 1 < len(marks) else q["t0"]
        log(f"  {fmt_time(m['t']):>6}  {end - m['t']:6.1f}s  {m['title']}")
    log(f"  {fmt_time(q['t0']):>6}  {plan['duration'] - q['t0']:6.1f}s  question + end card")
    tgt = plan.get("target_minutes")
    if tgt:
        diff = plan["duration"] - tgt * 60
        log(f"TOTAL {fmt_time(plan['duration'])}  target {tgt}:00  ({diff:+.0f}s)")
        if abs(diff) > 10:
            words = diff / 60 * 140
            log(
                f"  -> {'cut' if diff > 0 else 'add'} about {abs(words):.0f} narration words "
                f"(or adjust holds/pauses) to land within 10 s"
            )


def cmd_plan(args):
    plan, _ = _compile(_load(args.timeline), Path.cwd())
    _timing_table(plan)


def cmd_build(args):
    from engine import pipeline

    tl = _load(args.timeline)
    res = pipeline.build(
        tl, Path.cwd(), full=args.full, vertical=args.vertical, chapter=args.chapter, workers=args.workers, log=log
    )
    _timing_table(res["plan"])
    if res["report"]["failures"]:
        log("QC FAILURES:\n  - " + "\n  - ".join(res["report"]["failures"]))
        sys.exit(2)


def cmd_still(args):
    from engine import render

    plan_path = Path.cwd() / "build" / "plan.json"
    if args.timeline:
        plan, _ = _compile(_load(args.timeline), Path.cwd())
    else:
        plan = json.loads(plan_path.read_text())
    W, H = (1080, 1920) if args.vertical else (1920, 1080)
    out = Path.cwd() / "out"
    out.mkdir(exist_ok=True)
    im = render.still(plan, args.at, W, H, args.vertical)
    im.save(out / "still.png")
    log(str(out / "still.png"))


def cmd_thumbs(args):
    """Re-make thumbnails only (uses build/plan.json; thumbnail specs read from the timeline)."""
    from engine import thumbs

    plan = json.loads((Path.cwd() / "build" / "plan.json").read_text())
    tl = _load(args.timeline)
    plan["thumbnails"] = tl.get("thumbnails")
    plan["thumbnail"] = tl.get("thumbnail")
    out = Path.cwd() / "out"
    for p in thumbs.make_all(plan, out):
        log(p)


def cmd_sheets(args):
    from PIL import Image, ImageDraw

    from engine import draw, rig, sets
    from engine.common import font_latin

    out = Path.cwd() / "out"
    out.mkdir(exist_ok=True)
    names = rig.POSE_NAMES
    cols = 8
    rows = (len(names) + cols - 1) // cols
    img = Image.new("RGB", (cols * 240, rows * 330), (12, 12, 14))
    d = ImageDraw.Draw(img)
    for i, n in enumerate(names):
        cx, gy = (i % cols) * 240 + 120, (i // cols) * 330 + 290
        cam = draw.Cam(img.width, img.height, 0.55, 0, 0)
        pts = rig.place(rig.POSES[n], cx / 0.55, 1, 1.0, gy / 0.55)
        m, x0, y0 = draw.actor_mask(pts, cam, 1.0, [], 1, gy / 0.55)
        draw.paste_color(img, m, x0, y0, (255, 255, 255))
        d.line((cx - 100, gy, cx + 100, gy), fill=(60, 60, 60), width=2)
        d.text((cx, gy + 8), n, fill=(200, 200, 200), anchor="ma", font=font_latin("caption", 18))
    img.save(out / "poses.png")
    tiles = []
    for n in sets.SET_NAMES:
        bg = sets.prerender(n, "neutral", "landscape", 0.5)
        x0, y0, _, _ = sets.REGIONS["landscape"]
        tile = bg.crop((int(-x0 * 0.5), int(-y0 * 0.5), int((1920 - x0) * 0.5), int((1080 - y0) * 0.5)))
        dd = ImageDraw.Draw(tile)
        for an, a in sets.SETS[n].anchors.items():
            if 0 <= a["x"] <= 1920:
                ax = int(a["x"] * 0.5)
                dd.line((ax, 430, ax, 445), fill=(255, 200, 0), width=2)
                dd.text((ax, 448 + (hash(an) % 3) * 14), an, fill=(255, 210, 90), anchor="ma", font=font_latin("caption", 12))
        dd.text((10, 10), n, fill=(255, 255, 255), font=font_latin("bold", 24))
        tiles.append(tile)
    W, H = tiles[0].size
    sheet = Image.new("RGB", (W * 3, H * ((len(tiles) + 2) // 3)))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 3) * W, (i // 3) * H))
    sheet.save(out / "sets.jpg", quality=88)
    log(f"{out / 'poses.png'}\n{out / 'sets.jpg'}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="film", description="Stickman story film engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup")
    for name in ("validate", "plan"):
        p = sub.add_parser(name)
        p.add_argument("timeline")
    p = sub.add_parser("build")
    p.add_argument("timeline")
    p.add_argument("--full", action="store_true")
    p.add_argument("--vertical", action="store_true")
    p.add_argument("--chapter", type=int)
    p.add_argument("--workers", type=int)
    p = sub.add_parser("still")
    p.add_argument("timeline", nargs="?")
    p.add_argument("--at", type=float, required=True)
    p.add_argument("--vertical", action="store_true")
    sub.add_parser("sheets")
    p = sub.add_parser("thumbs")
    p.add_argument("timeline")
    args = ap.parse_args(argv)
    try:
        {
            "setup": cmd_setup,
            "validate": cmd_validate,
            "plan": cmd_plan,
            "build": cmd_build,
            "still": cmd_still,
            "sheets": cmd_sheets,
            "thumbs": cmd_thumbs,
        }[args.cmd](args)
    except FilmError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
