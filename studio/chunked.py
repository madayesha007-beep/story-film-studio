"""Film planning in small parts, so free AI chats and free API tiers never have to write (or read back)
one huge JSON answer: a skeleton first, then one chapter at a time, then targeted fixes.
Changes and length adjustments are also sent as small, focused requests."""

from __future__ import annotations

import json
import re

from engine import timeline as tlmod
from engine.common import FilmError

from .llm import LLMError, extract_json

SKELETON_SUFFIX = """

WORK IN PARTS so every answer stays short.
FIRST answer with the film SKELETON only: the complete timeline.json EXCEPT the scenes. Include every top-level key
(title, color, language, target_minutes, ending, narrator, glow_start, cast, question, thumbnails, youtube, and
safety_card if needed) and "chapters", where each chapter has its own keys (title, mood, and cold_open, title_card,
time_jump, card, outro_mood where needed) and, INSTEAD of "scenes", a "scene_plan": a list of
{"id": "...", "set": "...", "summary": "one line"} for the scenes you will write later. The thumbnails must use those
scene ids. Reply with one ```json block only."""

CHAPTER = """Now write chapter {n} of {total}: "{title}".
Reply with JSON only, {{"scenes": [ ... ]}}, containing the complete scene objects for exactly these scene ids, in
this order: {ids}. Follow the ENGINE REFERENCE and every rule above, and keep all of the script's narration for this
chapter. One ```json block only."""

FIX_CHAPTER = """Chapter {n} ("{title}") has these problems:
{errors}
Reply with the corrected {{"scenes": [ ... ]}} for chapter {n} only, in one ```json block."""

FIX_TOP = """The film skeleton has these problems:
{errors}
Reply with a JSON object that contains ONLY the corrected top-level keys (for example "cast" or "question"), in one
```json block."""


def _ask_json(job, writer, system, msg, history, what, tries=2):
    """Ask, parse JSON; on unreadable JSON ask once more. Returns (data, reply)."""
    for attempt in range(tries):
        job.live = ""
        reply = writer.ask(system, msg, history=history, effort="high", on_text=job.text)
        try:
            return extract_json(reply), reply
        except LLMError as e:
            if attempt == tries - 1:
                raise LLMError(f"The {what} could not be read: {e}")
            job.log(f"The {what} was not valid JSON, asking again ...")
            history.extend([{"role": "user", "content": msg}, {"role": "assistant", "content": reply}])
            msg = "That answer was not valid JSON. Reply again with the same content as ONE valid ```json block only."
    raise LLMError(f"no {what}")


def _scenes_of(data):
    if isinstance(data, list):
        return data
    sc = data.get("scenes")
    if not isinstance(sc, list) or not sc:
        raise LLMError("the answer had no scenes in it")
    return sc


def _errors(e: FilmError):
    lines = [ln.strip()[2:] for ln in str(e).splitlines() if ln.strip().startswith("- ")]
    return lines or [str(e)]


def fix_until_valid(job, writer, system, tl, history, rounds=3):
    """Validate; send scene errors back per chapter and skeleton errors as top-level fixes."""
    for rnd in range(rounds + 1):
        try:
            for w in tlmod.validate(tl):
                job.log(f"  note: {w}")
            return tl
        except FilmError as e:
            if rnd == rounds:
                raise LLMError(f"The film plan still had problems after {rounds} fixes: {e}")
            by_ch, top = {}, []
            for err in _errors(e):
                m = re.match(r"\$\.chapters\[(\d+)\]\.scenes", err)
                (by_ch.setdefault(int(m.group(1)), []).append(err) if m else top.append(err))
            job.log(f"Fixing {len(by_ch)} chapter(s) and {len(top)} other problem(s) (round {rnd + 1}) ...")
            for i, errs in sorted(by_ch.items()):
                ch = tl["chapters"][i]
                msg = FIX_CHAPTER.format(n=i + 1, title=ch.get("title", ""), errors="\n".join("- " + x for x in errs))
                data, reply = _ask_json(job, writer, system, msg, history, f"fix for chapter {i + 1}")
                history.extend([{"role": "user", "content": msg}, {"role": "assistant", "content": reply}])
                ch["scenes"] = _scenes_of(data)
            if top:
                msg = FIX_TOP.format(errors="\n".join("- " + x for x in top))
                data, reply = _ask_json(job, writer, system, msg, history, "skeleton fix")
                history.extend([{"role": "user", "content": msg}, {"role": "assistant", "content": reply}])
                for k, v in data.items():
                    if k == "chapters" and isinstance(v, list):  # chapter-level keys only; keep the written scenes
                        for i, cv in enumerate(v[: len(tl["chapters"])]):
                            if isinstance(cv, dict):
                                tl["chapters"][i].update({kk: vv for kk, vv in cv.items() if kk not in ("scenes", "scene_plan")})
                    else:
                        tl[k] = v
    return tl


def plan_film(job, writer, system, timeline_prompt):
    history = []
    job.log(f"{writer.name}: planning the film skeleton ...")
    msg = timeline_prompt + SKELETON_SUFFIX
    skel, reply = _ask_json(job, writer, system, msg, history, "film skeleton")
    history.extend([{"role": "user", "content": msg}, {"role": "assistant", "content": reply}])
    chapters = skel.get("chapters")
    if not isinstance(chapters, list) or not chapters:
        raise LLMError("The film skeleton had no chapters. Try again.")
    total = len(chapters)
    for i, ch in enumerate(chapters):
        if job.cancel.is_set():
            raise FilmError("cancelled")
        plan = ch.get("scene_plan") or []
        ids = [s.get("id") for s in plan if isinstance(s, dict) and s.get("id")] or [f"c{i}s0"]
        job.set_stage(f"chapter {i + 1}/{total}")
        job.log(f"{writer.name}: writing chapter {i + 1}/{total} — {ch.get('title', '')} ({len(ids)} scenes) ...")
        msg = CHAPTER.format(n=i + 1, total=total, title=ch.get("title", ""), ids=", ".join(ids))
        data, reply = _ask_json(job, writer, system, msg, history, f"chapter {i + 1}")
        history.extend([{"role": "user", "content": msg}, {"role": "assistant", "content": reply}])
        ch["scenes"] = _scenes_of(data)
        ch.pop("scene_plan", None)
    job.set_stage("checking")
    return fix_until_valid(job, writer, system, skel, history)


# ---------------------------------------------------------------- changes in small pieces
WHICH = """Here is an overview of the film (chapter index, title, scenes with their set and first words):
{overview}

The creator asks for this change: "{request}"

Which parts must change? Reply with JSON only: {{"chapters": [chapter indexes], "top_level": [top-level keys such as
"cast", "narrator", "question", "thumbnails", "youtube"]}}. One ```json block."""

CHANGE_CHAPTER = """Change request: "{request}"

Here is chapter {n} ("{title}") as JSON:
```json
{chapter}
```
Apply the change to this chapter only and keep everything else the same. Reply with {{"scenes": [ ... ]}} in one
```json block."""

CHANGE_TOP = """Change request: "{request}"

Here are the top-level parts that may need to change:
```json
{part}
```
Reply with a JSON object containing these same keys, updated, in one ```json block."""


def _overview(tl):
    rows = []
    for i, ch in enumerate(tl["chapters"]):
        scenes = []
        for sc in ch["scenes"]:
            first = next((b.get("say") for b in sc["beats"] if b.get("say")), "") or ""
            scenes.append(f"{sc.get('id', '?')} ({sc.get('set')}): {' '.join(first.split()[:9])}")
        rows.append(f"[{i}] {ch.get('title', '')}: " + " | ".join(scenes))
    return "\n".join(rows)


def change(job, writer, system, tl, request):
    history = []
    msg = WHICH.format(overview=_overview(tl), request=request)
    which, reply = _ask_json(job, writer, system, msg, history, "change plan")
    history.extend([{"role": "user", "content": msg}, {"role": "assistant", "content": reply}])
    chs = [int(i) for i in which.get("chapters", []) if str(i).isdigit() and int(i) < len(tl["chapters"])]
    tops = [k for k in which.get("top_level", []) if k in tl and k != "chapters"]
    if not chs and not tops:
        chs = list(range(len(tl["chapters"])))
    for i in chs:
        ch = tl["chapters"][i]
        job.log(f"{writer.name}: changing chapter {i + 1} — {ch.get('title', '')} ...")
        msg = CHANGE_CHAPTER.format(
            request=request, n=i + 1, title=ch.get("title", ""), chapter=json.dumps(ch, ensure_ascii=False)
        )
        data, reply = _ask_json(job, writer, system, msg, history, f"changed chapter {i + 1}")
        history.extend([{"role": "user", "content": msg}, {"role": "assistant", "content": reply}])
        ch["scenes"] = _scenes_of(data)
    if tops:
        part = json.dumps({k: tl[k] for k in tops}, ensure_ascii=False, indent=1)
        msg = CHANGE_TOP.format(request=request, part=part)
        data, reply = _ask_json(job, writer, system, msg, history, "changed settings")
        history.extend([{"role": "user", "content": msg}, {"role": "assistant", "content": reply}])
        for k in tops:
            if k in data:
                tl[k] = data[k]
    return fix_until_valid(job, writer, system, tl, history)


# ---------------------------------------------------------------- length adjustments as a small patch
RESIZE = """The film is {diff} seconds away from its {minutes}-minute target. Please {direction} about {words} words of
narration so it lands on time, without changing the plot, the twist or the ending.

Narration now (scene id, beat number, text):
{listing}

Reply with JSON only, in one ```json block:
{{"add": [{{"scene": "<scene id>", "after": <beat number>, "say": "new sentences"}}],
  "remove": [{{"scene": "<scene id>", "beat": <beat number>}}]}}
To add: deepen existing moments with concrete, sensory, emotional detail spread over several scenes.
To cut: remove the least important beats; never a reveal or a turn."""


def resize(job, writer, system, tl, words, direction, diff, minutes):
    rows = []
    for ch in tl["chapters"]:
        for sc in ch["scenes"]:
            for k, b in enumerate(sc["beats"]):
                if b.get("say"):
                    rows.append(f"{sc.get('id')} #{k}: {b['say']}")
    msg = RESIZE.format(diff=diff, minutes=minutes, direction=direction, words=words, listing="\n".join(rows))
    data, _ = _ask_json(job, writer, system, msg, [], "length adjustment")
    scenes = {sc.get("id"): sc for ch in tl["chapters"] for sc in ch["scenes"]}
    removes = {}
    for r in data.get("remove", []) or []:
        if r.get("scene") in scenes and isinstance(r.get("beat"), int):
            removes.setdefault(r["scene"], set()).add(r["beat"])
    adds = {}
    for a in data.get("add", []) or []:
        if a.get("scene") in scenes and str(a.get("say", "")).strip():
            adds.setdefault(a["scene"], []).append((int(a.get("after", -1)), a["say"].strip()))
    n_add = n_rm = 0
    for sid, sc in scenes.items():
        beats = sc["beats"]
        out = []
        for k, b in enumerate(beats):
            if k in removes.get(sid, ()) and b.get("say") and not b.get("do") and not b.get("line") and len(beats) > 1:
                n_rm += 1
                continue
            out.append(b)
            for after, say in adds.get(sid, []):
                if after == k:
                    out.append({"say": say, "pause": 0.85})
                    n_add += 1
        for after, say in adds.get(sid, []):
            if after < 0 or after >= len(beats):
                out.append({"say": say, "pause": 0.85})
                n_add += 1
        sc["beats"] = out
    job.log(f"Added {n_add} and removed {n_rm} narration beats.")
    return tl
