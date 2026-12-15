"""The film workflow: ideas -> color -> options -> outline -> script -> film plan -> renders -> publish kit.

Each step is a plain function taking a Project and a Job; the UI starts them as background jobs.
"""

from __future__ import annotations

import json
import re
import shutil
import time
from datetime import datetime
from pathlib import Path

from engine import pipeline
from engine import timeline as tlmod
from engine.common import FilmError, fmt_time, parse_colors

from . import chunked, voice
from . import templates as tpl
from .llm import LLMError, extract_json, make_writer

STEPS = ["idea", "color", "options", "outline", "script", "film", "render", "publish"]
LANG_NAMES = {"en": "English", "en-gb": "English (UK)", "hi": "Hindi", "ur": "Urdu"}


# ------------------------------------------------------------------ projects
class Project:
    def __init__(self, folder: Path):
        self.dir = Path(folder)
        self.state_file = self.dir / "state.json"
        self.s = json.loads(self.state_file.read_text(encoding="utf-8"))

    @property
    def id(self):
        return self.s["id"]

    def save(self):
        self.s["updated"] = datetime.now().isoformat(timespec="seconds")
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.s, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.state_file)

    @property
    def timeline_file(self):
        return self.dir / "timeline.json"

    def timeline(self):
        return json.loads(self.timeline_file.read_text(encoding="utf-8"))

    def save_timeline(self, tl):
        self.timeline_file.write_text(json.dumps(tl, indent=1, ensure_ascii=False), encoding="utf-8")

    def public(self):
        s = dict(self.s)
        s["folder"] = str(self.dir)
        s["has_timeline"] = self.timeline_file.exists()
        out = self.dir / "out"
        s["files"] = {
            k: (out / v).exists()
            for k, v in (
                ("story", "story.mp4"),
                ("vertical", "story_vertical.mp4"),
                ("preview", "preview.jpg"),
                ("metadata", "metadata.txt"),
                ("thumbnail", "thumbnail.jpg"),
            )
        }
        return s


def _slug(text):
    s = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return s[:40] or "film"


def new_project(projects_dir: Path, template_id: str) -> Project:
    t = tpl.Template(template_id)
    mins = t.setting("minutes", {})
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    folder = Path(projects_dir) / f"film-{stamp}"
    folder.mkdir(parents=True, exist_ok=False)
    state = {
        "id": folder.name,
        "title": "Untitled film",
        "template": template_id,
        "template_name": t.setting("name", template_id),
        "created": datetime.now().isoformat(timespec="seconds"),
        "updated": "",
        "step": "idea",
        "ideas": [],
        "idea": "",
        "color": "",
        "minutes": mins.get("default", 12),
        "ending": (t.setting("endings") or ["Hopeful"])[0],
        "language": "en",
        "outline": "",
        "script": "",
        "timing": None,
        "cost": 0.0,
        "history": [],
        "vertical": bool(t.setting("vertical", False)),
    }
    (folder / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    return Project(folder)


def list_projects(projects_dir: Path):
    out = []
    root = Path(projects_dir)
    if not root.exists():
        return out
    for st in root.glob("*/state.json"):
        try:
            p = Project(st.parent)
            out.append(
                {
                    "id": p.id,
                    "title": p.s.get("title"),
                    "step": p.s.get("step"),
                    "updated": p.s.get("updated"),
                    "template_name": p.s.get("template_name"),
                    "folder": str(p.dir),
                }
            )
        except (OSError, ValueError, KeyError):
            continue
    out.sort(key=lambda x: x.get("updated") or "", reverse=True)
    return out


def open_project(projects_dir: Path, pid: str) -> Project:
    folder = Path(projects_dir) / pid
    if not (folder / "state.json").exists():
        raise FilmError("That film folder no longer exists.")
    return Project(folder)


def delete_project(projects_dir: Path, pid: str):
    folder = Path(projects_dir) / pid
    if (folder / "state.json").exists():
        shutil.rmtree(folder)


# ------------------------------------------------------------------ helpers
def _vars(p: Project, settings: dict) -> dict:
    t = tpl.Template(p.s["template"])
    wpm = float(t.setting("words_per_minute", 115))
    return {
        "IDEA": p.s.get("idea", ""),
        "COLOR": p.s.get("color", ""),
        "MINUTES": p.s.get("minutes", 12),
        "ENDING": p.s.get("ending", "Hopeful"),
        "LANGUAGE": LANG_NAMES.get(p.s.get("language", "en"), "English"),
        "LANGUAGE_CODE": p.s.get("language", "en"),
        "OUTLINE": p.s.get("outline", ""),
        "SCRIPT": p.s.get("script", ""),
        "WORDS": int(round(float(p.s.get("minutes", 12)) * wpm)),
        "CHANNEL": settings.get("channel_name") or "KHANOO",
        "VERTICAL": "yes" if p.s.get("vertical") else "no",
    }


def _writer(settings, job):
    return make_writer(settings, job)


def _sys(t, settings, reference=True):
    return t.system_prompt(settings.get("channel_name"), reference=reference)


def _track_cost(p: Project, c, _unused: float = 0.0):
    """Add what this client has spent since the last call (safe to call repeatedly)."""
    billed = getattr(c, "_billed", 0.0)
    now = c.cost()
    p.s["cost"] = round(p.s.get("cost", 0.0) + (now - billed), 4)
    c._billed = now


def _note(p: Project, what: str):
    p.s.setdefault("history", []).append({"t": datetime.now().isoformat(timespec="seconds"), "what": what})


# ------------------------------------------------------------------ writing steps
def gen_ideas(job, p: Project, settings: dict):
    t = tpl.Template(p.s["template"])
    c = _writer(settings, job)
    job.set_stage("ideas")
    job.log(f"Asking {c.name} for 10 story ideas ...")
    reply = c.ask(_sys(t, settings, False), t.render("ideas", **_vars(p, settings)), effort="medium", on_text=job.text)
    data = extract_json(reply)
    ideas = [i for i in data.get("ideas", []) if isinstance(i, dict) and i.get("title")]
    if not ideas:
        raise LLMError("The answer had no story ideas in it. Try again.")
    p.s["ideas"] = ideas[:10]
    _track_cost(p, c, 0.0)
    p.save()
    return {"ideas": p.s["ideas"], "cost": p.s["cost"]}


def set_choice(p: Project, **kw):
    if "color" in kw:
        cols = parse_colors(kw["color"])  # raises FilmError with a clear message
        kw["color_hex"] = ["#%02X%02X%02X" % c for c in cols]
    if "minutes" in kw:
        t = tpl.Template(p.s["template"])
        lim = t.setting("minutes", {})
        m = float(kw["minutes"])
        kw["minutes"] = max(float(lim.get("min", 1)), min(float(lim.get("max", 60)), m))
    p.s.update(kw)
    order = {"idea": "color", "color": "options", "options": "outline"}
    for k, nxt in order.items():
        if k in kw and STEPS.index(p.s.get("step", "idea")) < STEPS.index(nxt):
            p.s["step"] = nxt
    if "language" in kw or "ending" in kw:
        if STEPS.index(p.s.get("step", "idea")) < STEPS.index("outline"):
            p.s["step"] = "outline"
    if kw.get("idea"):
        first = re.split(r"[\n:\u2014-]", kw["idea"].strip(), maxsplit=1)[0]
        p.s["title"] = first.strip("* ")[:60] or p.s["title"]
    p.save()
    return p.public()


def gen_outline(job, p: Project, settings: dict, feedback: str = ""):
    return _gen_text(job, p, settings, "outline", feedback)


def gen_script(job, p: Project, settings: dict, feedback: str = ""):
    return _gen_text(job, p, settings, "script", feedback)


def _gen_text(job, p, settings, key, feedback):
    t = tpl.Template(p.s["template"])
    c = _writer(settings, job)
    job.set_stage(key)
    v = _vars(p, settings)
    prompt = t.render(key, **v)
    history = None
    if feedback.strip() and p.s.get(key):
        history = [{"role": "user", "content": prompt}, {"role": "assistant", "content": p.s[key]}]
        prompt = (
            f"Change the {key} as follows, and keep everything else as it is:\n\n{feedback.strip()}\n\n"
            f"Reply with the complete updated {key} only, in the same format."
        )
    job.log(f"{c.name} is writing the {key} ...")
    text = c.ask(_sys(t, settings, False), prompt, history=history, effort="high", on_text=job.text)
    p.s[key] = text.strip()
    if key == "outline":
        m = re.search(r"^\s*#+\s*(.+)$", text, re.M) or re.search(r"\*\*(.+?)\*\*", text)
        if m:
            p.s["title"] = m.group(1).strip(" *#")[:60]
        p.s["script"] = ""  # a new outline needs a new script
    _track_cost(p, c, 0.0)
    _note(p, f"{key} written" + (" (revised)" if feedback else ""))
    p.save()
    return {key: p.s[key], "cost": p.s["cost"]}


def approve(p: Project, key: str, text: str):
    p.s[key] = text
    p.s["step"] = {"outline": "script", "script": "film"}[key]
    p.save()
    return p.public()


# ------------------------------------------------------------------ timeline + timing
def _validate_loop(job, c, system: str, prompt: str, first_reply: str, tries=3):
    """Parse + validate a timeline; feed errors back to the writer until it is valid."""
    history = [{"role": "user", "content": prompt}]
    reply = first_reply
    for attempt in range(tries + 1):
        try:
            tl = extract_json(reply)
            warnings = tlmod.validate(tl)
            for w in warnings:
                job.log(f"  note: {w}")
            return tl
        except (LLMError, FilmError) as e:
            if attempt == tries:
                raise LLMError(f"The film plan still had problems after {tries} fixes: {e}")
            job.log(f"Fixing the film plan (try {attempt + 1}) ...")
            history = history + [{"role": "assistant", "content": reply}]
            fix = (
                "The timeline.json has these problems. Fix every one and reply with the complete corrected "
                "timeline.json only, in one ```json block:\n\n" + str(e)
            )
            job.live = ""
            reply = c.ask(system, fix, history=history, effort="high", on_text=job.text)
            history = history + [{"role": "user", "content": fix}]


def make_film_plan(job, p: Project, settings: dict):
    """Script -> validated timeline.json -> voiced, timed plan within 10 s of the target."""
    voice.ensure(job)  # first, so a missing voice never stops a plan halfway
    t = tpl.Template(p.s["template"])
    c = _writer(settings, job)
    system = _sys(t, settings)
    job.set_stage("timeline")
    job.log(f"{c.name} is planning every scene (blocking, poses, camera, sounds, thumbnails) ...")
    prompt = t.render("timeline", **_vars(p, settings))
    if c.chunked:
        tl = chunked.plan_film(job, c, system, prompt)
    else:
        reply = c.ask(system, prompt, effort="high", on_text=job.text)
        tl = _validate_loop(job, c, system, prompt, reply)
    tl = _enforce(tl, p)
    p.save_timeline(tl)
    _track_cost(p, c, 0.0)
    p.save()
    tune_timing(job, p, settings, c=c, system=system)
    p.s["step"] = "render"
    _note(p, "film plan ready")
    p.save()
    return {"timing": p.s["timing"], "cost": p.s["cost"]}


def _enforce(tl, p: Project):
    """The user's choices always win over whatever the model wrote."""
    tl["color"] = p.s.get("color") or tl.get("color")
    tl["language"] = p.s.get("language", "en")
    tl["target_minutes"] = float(p.s.get("minutes", tl.get("target_minutes", 12)))
    tl["ending"] = (p.s.get("ending") or "hopeful").lower()
    if p.s.get("title") and tl.get("title"):
        p.s["title"] = tl["title"]
    ids = {sc.get("id") for ch in tl.get("chapters", []) for sc in ch.get("scenes", [])}
    if isinstance(tl.get("thumbnails"), list):
        tl["thumbnails"] = [th for th in tl["thumbnails"] if isinstance(th, dict) and th.get("scene") in ids][:3]
    return tl


def _beats(tl):
    for ch in tl["chapters"]:
        for sc in ch["scenes"]:
            for b in sc["beats"]:
                yield b


def _tune_pauses(tl, diff):
    """Spread `diff` seconds over beat pauses and silent holds. Returns the seconds actually applied."""
    spoken = [b for b in _beats(tl) if b.get("say") or b.get("line")]
    holds = [b for b in _beats(tl) if b.get("hold") and not (b.get("say") or b.get("line"))]
    applied = 0.0
    if spoken:
        per = diff / len(spoken)
        for b in spoken:
            old = float(b.get("pause", 0.5))
            new = round(min(2.6, max(0.3, old + per)), 2)
            b["pause"] = new
            applied += new - old
    rest = diff - applied
    if holds and abs(rest) > 1:
        per = rest / len(holds)
        for b in holds:
            old = float(b["hold"])
            new = round(min(old + 3.0, max(1.5, old + per)), 2)
            b["hold"] = new
            applied += new - old
    return applied


def _voice_seconds(plan):
    return sum(c["dur"] for c in plan["voice_clips"] if c["kind"] == "narration")


def tune_timing(job, p: Project, settings: dict, c=None, system=None, max_rounds=4):
    """Voice the plan and pull the length to the target: pauses, then narrator speed, then Claude resizes."""
    voice.ensure(job)
    tl = p.timeline()
    target = float(p.s.get("minutes", 12)) * 60
    tol = 10.0 if target >= 180 else max(3.0, target * 0.05)
    used_llm = False
    for rnd in range(max_rounds + 1):
        if job.cancel.is_set():
            raise FilmError("cancelled")
        job.set_stage("voice")
        plan, _ = pipeline.plan(tl, p.dir, job.log)
        diff = target - plan["duration"]
        job.log(f"Length {fmt_time(plan['duration'])} vs target {fmt_time(target)} ({-diff:+.0f}s)")
        if abs(diff) <= tol or rnd == max_rounds:
            break
        job.set_stage("timing")
        applied = _tune_pauses(tl, diff)
        rest = diff - applied
        if abs(rest) > 30:
            sp = float(tl.setdefault("narrator", {}).get("speed", 0.92))
            vs = _voice_seconds(plan)
            want = sp * vs / max(1.0, vs + rest)
            new_sp = round(min(1.02, max(0.84, want)), 3)
            if abs(new_sp - sp) > 0.005:
                tl["narrator"]["speed"] = new_sp
                rest -= vs * (sp / new_sp - 1)
                job.log(f"Narrator speed {sp} -> {new_sp}")
        if abs(rest) > 25 and not used_llm and c is not None:
            used_llm = True
            t = tpl.Template(p.s["template"])
            words = int(abs(rest) / 60 * 125)
            job.set_stage("resize")
            job.log(f"Asking {c.name} to {'add' if rest > 0 else 'cut'} about {words} words of narration ...")
            job.live = ""
            if c.chunked:
                tl = _enforce(
                    chunked.resize(job, c, system, tl, words, "add" if rest > 0 else "cut", f"{-rest:+.0f}", p.s.get("minutes")),
                    p,
                )
                p.save_timeline(tl)
                continue
            prompt = t.render(
                "resize",
                TIMELINE=json.dumps(tl, ensure_ascii=False),
                DIFF=f"{-rest:+.0f}",
                WORDS=words,
                DIRECTION="add" if rest > 0 else "cut",
                **{k: v for k, v in _vars(p, settings).items() if k not in ("WORDS",)},
            )
            reply = c.ask(system, prompt, effort="high", on_text=job.text)
            tl = _enforce(_validate_loop(job, c, system, prompt, reply), p)
            _track_cost(p, c, 0.0)
        p.save_timeline(tl)
    p.save_timeline(tl)
    p.s["timing"] = pipeline.timing_report(plan)
    p.save()
    return p.s["timing"]


def apply_change(job, p: Project, settings: dict, request: str):
    """Free-text change request ('make the park scene rain', 'Dad's voice deeper') -> updated timeline."""
    if not request.strip():
        raise ValueError("Type what you want to change.")
    t = tpl.Template(p.s["template"])
    c = _writer(settings, job)
    system = _sys(t, settings)
    job.set_stage("change")
    job.log(f"{c.name} is applying your change ...")
    if c.chunked:
        tl = _enforce(chunked.change(job, c, system, p.timeline(), request.strip()), p)
    else:
        prompt = t.render(
            "change", TIMELINE=json.dumps(p.timeline(), ensure_ascii=False), REQUEST=request.strip(), **_vars(p, settings)
        )
        reply = c.ask(system, prompt, effort="high", on_text=job.text)
        tl = _enforce(_validate_loop(job, c, system, prompt, reply), p)
    if p.timeline_file.exists():
        shutil.copy2(p.timeline_file, p.dir / f"timeline.before-{int(time.time())}.json")
    p.save_timeline(tl)
    _track_cost(p, c, 0.0)
    _note(p, f"change: {request.strip()[:80]}")
    p.save()
    tune_timing(job, p, settings, c=c, system=system, max_rounds=2)
    return {"timing": p.s["timing"], "cost": p.s["cost"]}


# ------------------------------------------------------------------ rendering
def render(job, p: Project, settings: dict, mode: str):
    """mode: preview | final | vertical | vertical_preview"""
    voice.ensure(job)
    tl = _enforce(p.timeline(), p)  # color / language chosen later still apply
    p.save_timeline(tl)
    full = mode in ("final", "vertical")
    vertical = mode.startswith("vertical")
    workers = int(settings.get("workers") or 0) or None

    def prog(fr):
        job.progress = round(fr, 4)

    res = pipeline.build(
        tl,
        p.dir,
        full=full,
        vertical=vertical,
        workers=workers,
        log=job.log,
        progress=prog,
        cancel=job.cancel,
        stage=job.set_stage,
    )
    rep = res["report"]
    p.s.setdefault("renders", {})[mode] = {
        "video": res["video"],
        "seconds": res["seconds"],
        "failures": rep["failures"],
        "when": datetime.now().isoformat(timespec="seconds"),
    }
    p.s["timing"] = pipeline.timing_report(res["plan"])
    p.s["step"] = "publish" if full else max(p.s.get("step", "render"), "render", key=STEPS.index)
    _note(p, f"rendered {mode}")
    p.save()
    return {"video": res["video"], "failures": rep["failures"], "checks": rep["checks"], "seconds": res["seconds"]}
