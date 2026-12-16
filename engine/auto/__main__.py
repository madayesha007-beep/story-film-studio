"""Command line for one-click story videos.

python -m engine.auto make  --minutes 3 [--theme "..."] [--tone regret] [--format long_16x9|vertical_9x16|both]
                            [--voice am_michael] [--palette auto|cold_blue|...] [--project DIR] [--preview] [--no-teasers]
python -m engine.auto verify DIR
python -m engine.auto lint   DIR/1_story/story.json --minutes 3
python -m engine.auto learn  retention.csv DIR [--learnings learnings.json]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m engine.auto")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--minutes", type=int, default=3)
    m.add_argument("--theme")
    m.add_argument("--tone")
    m.add_argument("--format", default="long_16x9")
    m.add_argument("--voice", default="am_michael")
    m.add_argument("--palette", default="auto")
    m.add_argument("--language", default="en")
    m.add_argument("--project")
    m.add_argument("--seed", type=int, default=1)
    m.add_argument("--preview", action="store_true", help="half resolution (quick look)")
    m.add_argument("--no-teasers", action="store_true")
    m.add_argument("--history", help="history.jsonl for the duplicate guard")
    m.add_argument("--allow-repeat", action="store_true")
    m.add_argument("--channel", default="")
    v = sub.add_parser("verify")
    v.add_argument("project")
    li = sub.add_parser("lint")
    li.add_argument("story")
    li.add_argument("--minutes", type=int, default=3)
    le = sub.add_parser("learn")
    le.add_argument("csv")
    le.add_argument("project")
    le.add_argument("--learnings", default="learnings.json")
    a = ap.parse_args(argv)

    if a.cmd == "make":
        from .pipeline import AutoFilm
        from .similarity import History

        proj = Path(a.project or f"projects/auto-{int(time.time())}")
        params = {
            "theme": a.theme,
            "target_minutes": a.minutes,
            "format": a.format,
            "tone": a.tone,
            "language": a.language,
            "palette_mode": a.palette,
            "seed": a.seed,
            "allow_repeat": a.allow_repeat,
            "teasers": not a.no_teasers,
        }
        settings = {"voice": a.voice, "channel_name": a.channel}
        af = AutoFilm(
            proj,
            params,
            settings,
            history=History(Path(a.history)) if a.history else None,
            preview=a.preview,
            stage_cb=lambda s, f, i: None,
        )
        r = af.run()
        print(json.dumps({k: r[k] for k in ("title", "duration", "output_dir", "warnings")}, indent=1))
    elif a.cmd == "verify":
        from .verify import verify

        print(json.dumps(verify(Path(a.project)), indent=1))
    elif a.cmd == "lint":
        from .lint import lint, report_text

        st = json.loads(Path(a.story).read_text(encoding="utf-8"))
        rep = lint(st, a.minutes)
        print(report_text(rep))
        return 0 if rep["passed"] else 1
    elif a.cmd == "learn":
        from .analytics import analyse, update_learnings

        rep = analyse(Path(a.csv).read_text(encoding="utf-8"), Path(a.project))
        L = update_learnings(Path(a.learnings), rep)
        print(json.dumps({"drops": rep["drops"], "notes": L["notes"], "prefer_acts": L["prefer_acts"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
