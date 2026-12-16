"""One-click story videos inside the app: projects, the generate job, review edits, analytics import."""

from __future__ import annotations

import json
import re
import shutil
import time
from pathlib import Path

from engine.auto.palettes import PALETTES, TONES
from engine.auto.pipeline import STAGE_DIRS, STAGES, AutoFilm
from engine.auto.similarity import History

from .paths import DATA

STAGE_LABELS = {
    "story": "Writing the story",
    "lint": "Retention check",
    "voice": "Narration",
    "timeline": "Timing to the voice",
    "video": "Rendering video",
    "audio": "Music, sound and mastering",
    "encode": "Encoding MP4",
    "package": "Titles, thumbnails, Shorts",
}
STAGE_WEIGHT = {
    "story": 0.04,
    "lint": 0.01,
    "voice": 0.12,
    "timeline": 0.08,
    "video": 0.55,
    "audio": 0.05,
    "encode": 0.03,
    "package": 0.12,
}
HISTORY = DATA / "history.jsonl"
LEARNINGS = DATA / "learnings.json"


def root(projects_dir: Path) -> Path:
    d = Path(projects_dir) / "auto"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "story").lower()).strip("-")[:32]
    return s or "story"


def new_project(projects_dir: Path, params: dict) -> str:
    pid = time.strftime("%Y%m%d-%H%M%S") + "-" + _slug(params.get("theme") or params.get("tone") or "story")
    d = root(projects_dir) / pid
    d.mkdir(parents=True)
    (d / "params.json").write_text(json.dumps(params, indent=1))
    return pid


def project_dir(projects_dir: Path, pid: str) -> Path:
    if not re.fullmatch(r"[\w\-]+", pid or ""):
        raise ValueError("bad project id")
    d = root(projects_dir) / pid
    if not d.exists():
        raise ValueError("That film no longer exists.")
    return d


def list_projects(projects_dir: Path) -> list[dict]:
    out = []
    for d in sorted(root(projects_dir).iterdir(), reverse=True):
        if not d.is_dir():
            continue
        story = d / "1_story" / "story.json"
        title = None
        if story.exists():
            try:
                title = json.loads(story.read_text(encoding="utf-8")).get("title")
            except ValueError:
                pass
        params = json.loads((d / "params.json").read_text()) if (d / "params.json").exists() else {}
        out.append(
            {
                "id": d.name,
                "title": title or (params.get("theme") or "New story"),
                "minutes": params.get("target_minutes"),
                "format": params.get("format"),
                "finished": (d / "result.json").exists(),
                "stages_done": [s for s in STAGES if (d / STAGE_DIRS[s] / "done.json").exists()],
            }
        )
    return out


def _writer_for(settings: dict, job):
    if settings.get("auto_writer") != "ai":
        return None
    from .llm import make_writer

    w = make_writer(settings, job)

    def ask(system, user, history):
        job.live = ""
        return w.ask(system, user, history=history, effort="high", on_text=job.text)

    return ask


def run_job(job, settings: dict, projects_dir: Path, pid: str, preview: bool = False) -> dict:
    d = project_dir(projects_dir, pid)
    params = json.loads((d / "params.json").read_text())
    learnings = json.loads(LEARNINGS.read_text()) if LEARNINGS.exists() else {}
    stages = {
        s: {"label": STAGE_LABELS[s], "state": "waiting", "frac": 0.0, "info": "", "t0": None, "elapsed": 0} for s in STAGES
    }
    for s in STAGES:
        if (d / STAGE_DIRS[s] / "done.json").exists():
            stages[s]["state"] = "done (saved)"
            stages[s]["frac"] = 1.0
    job.extra["stages"] = stages
    job.extra["project"] = pid

    def stage_cb(stage, frac, info):
        st = stages[stage]
        now = time.time()
        if st["t0"] is None:
            st["t0"] = now
        st["frac"] = frac
        st["info"] = info
        st["state"] = "done" if frac >= 1.0 else "running"
        st["elapsed"] = round(now - st["t0"])
        job.stage = f"{STAGE_LABELS[stage]}" + (f" ({info})" if info else "")
        job.progress = sum(STAGE_WEIGHT[s] * stages[s]["frac"] for s in STAGES)

    s = dict(settings)
    s["workers"] = settings.get("workers") or None
    af = AutoFilm(
        d,
        params,
        s,
        writer=_writer_for(settings, job),
        history=None if settings.get("allow_repeat") else History(HISTORY),
        learnings=learnings,
        log=job.log,
        stage_cb=stage_cb,
        cancel=job.cancel,
        preview=preview,
    )
    res = af.run()
    return {
        "project": pid,
        "title": res["title"],
        "duration": res["duration"],
        "warnings": res["warnings"],
        "output_dir": res["output_dir"],
    }


def details(projects_dir: Path, pid: str) -> dict:
    d = project_dir(projects_dir, pid)

    def rd(rel):
        f = d / rel
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None

    story = rd("1_story/story.json")
    out = {
        "id": pid,
        "params": rd("params.json"),
        "story": story,
        "lint": rd("2_lint/lint.json"),
        "lint_audio": rd("4_timeline/lint_audio.json"),
        "tuning": rd("4_timeline/tuning.json"),
        "package": rd("8_package/package.json"),
        "result": rd("result.json"),
        "verify": rd("verify.json"),
        "locked": (d / "1_story" / "locked").exists(),
        "output_dir": str(d / "output"),
        "stages_done": [s for s in STAGES if (d / STAGE_DIRS[s] / "done.json").exists()],
    }
    vids = sorted((d / "output").glob("final_*.mp4")) if (d / "output").exists() else []
    out["videos"] = [{"name": v.name, "path": str(v), "url": v.resolve().as_uri()} for v in vids]
    shorts = sorted((d / "output" / "shorts").glob("*.mp4")) if (d / "output" / "shorts").exists() else []
    out["shorts"] = [{"name": v.name, "path": str(v), "url": v.resolve().as_uri()} for v in shorts]
    return out


def save_edits(projects_dir: Path, pid: str, edits: dict) -> dict:
    """edits: {"beats": {beat_id: narration}, "question": index or text, "title": index}. Locks the story."""
    d = project_dir(projects_dir, pid)
    f = d / "1_story" / "story.json"
    st = json.loads(f.read_text(encoding="utf-8"))
    changed = 0
    for b in st["beats"]:
        new = (edits.get("beats") or {}).get(str(b["id"]))
        if new is not None:
            new = re.sub(r"\s+", " ", str(new)).strip()
            if new and new != b["narration"]:
                b["narration"] = new
                changed += 1
    q = edits.get("question")
    cands = [st["question"]["text"]] + st["question"].get("candidates", [])
    if isinstance(q, int) and 0 <= q < len(cands) and q != 0:
        chosen = cands[q]
        st["question"] = {"text": chosen, "candidates": [c for c in cands if c != chosen], "scores": st["question"].get("scores")}
        changed += 1
    elif isinstance(q, str) and q.strip() and q.strip() != cands[0]:
        st["question"]["candidates"] = cands
        st["question"]["text"] = q.strip() if q.strip().endswith("?") else q.strip() + "?"
        changed += 1
    t = edits.get("title")
    if isinstance(t, int) and 0 < t < len(st.get("titles", [])):
        st["titles"].insert(0, st["titles"].pop(t))
        st["title"] = st["titles"][0]
        changed += 1
    if changed:
        if st.get("question") and st["beats"] and st["beats"][-1]["act"] == "question":
            last = st["beats"][-1]
            if not last["narration"].endswith(st["question"]["text"]):
                lead = last["narration"].split(".")[0] + "." if "." in last["narration"][:-1] else "So let me ask you."
                last["narration"] = f"{lead} {st['question']['text']}"
        f.write_text(json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8")
        (d / "1_story" / "locked").write_text("edited in the review screen\n")
    return {"changed": changed}


def import_analytics(projects_dir: Path, pid: str, csv_path: Path) -> dict:
    from engine.auto.analytics import analyse, update_learnings

    d = project_dir(projects_dir, pid)
    rep = analyse(Path(csv_path).read_text(encoding="utf-8-sig", errors="replace"), d)
    (d / "analytics.json").write_text(json.dumps(rep, indent=1))
    L = update_learnings(LEARNINGS, rep)
    return {"drops": rep["drops"], "notes": L["notes"]}


def delete_project(projects_dir: Path, pid: str):
    shutil.rmtree(project_dir(projects_dir, pid))


def options() -> dict:
    from engine.auto.voice import VOICES

    return {
        "tones": TONES,
        "palettes": list(PALETTES),
        "palette_colors": {k: v["glow"] for k, v in PALETTES.items()},
        "voices": VOICES,
        "formats": [["long_16x9", "16:9 (YouTube)"], ["vertical_9x16", "9:16 (Shorts / TikTok)"], ["both", "Both"]],
        "languages": [["en", "English"], ["hi", "Hindi"], ["ur", "Urdu (experimental voice)"]],
        "stages": [[s, STAGE_LABELS[s]] for s in STAGES],
    }
