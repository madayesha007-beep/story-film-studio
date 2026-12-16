"""Packager (spec 9): titles, description, tags, thumbnails A/B, subtitles, Shorts teasers, licences, output folder."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from ..common import fmt_time
from .builder import build_timeline
from .questions import rank_titles
from .schema import words

ACT_NAMES = {
    "Intro": "Intro",
    "Setup": "Where it started",
    "Escalation": "It gets harder",
    "Turn": "The turn",
    "Consequence": "After",
    "Payoff": "The answer",
    "Question": "Your turn",
}
GENERIC_TAGS = [
    "motivational story",
    "emotional story",
    "stickman animation",
    "animated short film",
    "life lessons",
    "inspirational story",
    "story time",
    "short film",
    "sad story",
    "family story",
    "glow animation",
]
TONE_TAGS = {
    "regret": ["regret", "call your family", "too late"],
    "redemption": ["redemption", "second chance", "making it right"],
    "discipline": ["discipline", "consistency", "habits"],
    "gratitude": ["gratitude", "kindness", "unsung heroes"],
    "humility": ["humility", "ego", "respect your parents"],
    "resilience": ["resilience", "never give up", "rejection"],
}


def srt(captions) -> str:
    def ts(t):
        ms = int(round(t * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

    out = []
    for i, c in enumerate(captions, 1):
        out.append(f"{i}\n{ts(c['t0'])} --> {ts(max(c['t1'], c['t0'] + 0.3))}\n" + "\n".join(c["lines"]) + "\n")
    return "\n".join(out)


def chapters(pl) -> list[tuple[float, str]]:
    """YouTube chapters: first at 0:00, each at least 10 s (short ones merge into the previous)."""
    marks = []
    for m in pl["chapters"]:
        name = ACT_NAMES.get(m["title"], m["title"])
        if marks and (m["t"] - marks[-1][0] < 10 or name == marks[-1][1]):
            continue
        marks.append((0.0 if not marks else m["t"], name))
    return marks if len(marks) >= 3 else []


def tags_for(st) -> list[str]:
    tags = []
    tags += TONE_TAGS.get(st.get("tone"), [])
    if st.get("theme"):
        tags.append(str(st["theme"]).strip().lower()[:30])
    anchor = st["anchor"]["text"]
    tags.append(st["title"].lower()[:30])
    if anchor:
        tags.append(f"{anchor} story"[:30])
    tags += GENERIC_TAGS
    seen, out = set(), []
    for t in tags:
        t = t.strip()
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out[:15]


def description(st, pl) -> str:
    q = st["question"]["text"]
    hook = st["beats"][0]["narration"]
    lines = [q, "", hook, ""]
    ch = chapters(pl)
    if ch:
        lines += [f"{fmt_time(t)} {name}" for t, name in ch] + [""]
    if not st.get("true_story"):
        lines.append("This story is fiction. Any resemblance to real people is coincidental.")
    lines.append("Narration: AI-generated voice. Story, animation, music and sound effects are original.")
    lines += ["", "Subscribe for the next story."]
    return "\n".join(lines)


def pinned_comment(st) -> str:
    return f"{st['question']['text']} I'll read every answer. 👇"


def teaser_beats(st, pl) -> list[list[int]]:
    """Three 30-45 s teasers: hook + opening, hook + the build-up to the turn (cliffhanger), hook + a mid-story card."""
    bt = pl["story_beats"]
    dur = [max(0.5, b["t1"] - b["t0"]) for b in bt]
    acts = [b["act"] for b in st["beats"]]
    turn = acts.index("turn") if "turn" in acts else len(acts) // 2

    def fill(idx, budget=34.0, cap=40.0):  # + 2.5 s end card -> 30-45 s
        out, tot = [0], dur[0]
        for i in idx:
            if i == 0 or i in out:
                continue
            if tot + dur[i] > cap:
                break
            out.append(i)
            tot += dur[i]
            if tot >= budget:
                break
        return sorted(out)

    cards = [i for i, b in enumerate(st["beats"]) if b.get("card") and 0 < i < turn]
    mid = cards[len(cards) // 2] if cards else max(1, turn // 2)
    cands = [
        fill(range(1, turn)),  # the opening
        fill(range(turn - 1, 0, -1)),  # the build-up right before the turn (cliffhanger)
        fill([mid] + list(range(mid + 1, turn)) + list(range(mid - 1, 0, -1))),  # around a visual card
    ]
    for start in (turn // 3, turn // 2, (2 * turn) // 3, 1):  # sliding windows when the first three overlap
        cands.append(fill(list(range(max(1, start), turn)) + list(range(max(1, start) - 1, 0, -1))))
    seen, out = set(), []
    for t in cands:
        k = tuple(t)
        if k not in seen and len(t) > 1:
            seen.add(k)
            out.append(t)
    return out[:3]


def make_teasers(af, st, pl, pdir: Path) -> list[str]:
    sdir = pdir / "shorts"
    sdir.mkdir(parents=True, exist_ok=True)
    paths = []
    tuning = json.loads((af.d("timeline") / "tuning.json").read_text())
    for k, idx in enumerate(teaser_beats(st, pl), 1):
        af.check_cancel()
        sub = dict(st, beats=[dict(st["beats"][i]) for i in idx])
        for b in sub["beats"]:
            b.pop("card", None)
        sub["beats"][-1]["open_loop"] = sub["beats"][-1].get("open_loop") or "?"
        tl = build_timeline(sub, {**af.s, "speed": tuning["speed"], "palette_mode": af.p.get("palette_mode")}, teaser=True)
        for ch in tl["chapters"]:
            for sc in ch["scenes"]:
                if "beats" in sc:
                    sc["cut_every"] = 1.8
                    sc["transition"] = "cut"
        tl.update(
            {
                "question_seconds": 0.0,
                "end_seconds": 2.5,
                "end_text": "Full story on the channel",
                "end_sub": "",
                "lead": 0.12,
                "pause": max(0.0, tuning["pause"] - 0.12),
            }
        )
        wd = sdir / f"teaser_{k:02d}"
        pl_t, _clips, _ = af._compile(tl, wd)
        W, H = (540, 960) if af.preview else (1080, 1920)
        out = sdir / f"teaser_{k:02d}.mp4"
        af.render_one(pl_t, out, "9x16", W, H, True, wd, label=f"Shorts teaser {k}", frac=(0.9, 0.95), workers=2)
        paths.append(str(out))
        af.log(f"  teaser {k}: {fmt_time(pl_t['duration'])}")
    return paths


def licenses_text(af, st) -> str:
    voice_info = {}
    vj = af.d("voice") / "voice.json"
    if vj.exists():
        voice_info = json.loads(vj.read_text()).get("providers", {})
    lines = [
        "SOURCES AND LICENCES",
        "",
        "Story: original, written by "
        + (
            f"the built-in offline writer (blueprint {st.get('blueprint', '')})"
            if st.get("writer") == "offline"
            else "an AI writer"
        )
        + " for this video. No real people, brands, lyrics or quotes.",
        "Animation: drawn by Story Film Studio (your output).",
        "Music: generated procedurally by Story Film Studio for this video (no samples, no third-party recordings).",
        "Sound effects and ambience: synthesised in code by Story Film Studio (no samples).",
        f"Narration: AI voice ({', '.join(voice_info) or 'kokoro'}).",
        "  - Kokoro-82M voice model: Apache-2.0 (hexgrad/Kokoro-82M); runtime kokoro-onnx: MIT.",
    ]
    if "edge" in voice_info:
        lines.append("  - edge-tts online voice (unofficial Microsoft Edge service): check the terms before commercial use.")
    if "elevenlabs" in voice_info:
        lines.append("  - ElevenLabs: your ElevenLabs plan terms apply.")
    lines += [
        "Fonts: Anton, Poppins, Hind, Gulzar - SIL Open Font License 1.1.",
        "",
        "Disclosure: the narration voice is synthetic. If you add realistic imagery, "
        "use YouTube's altered/synthetic content setting.",
    ]
    return "\n".join(lines) + "\n"


def package(af, st, pl, outs, tuning, pdir: Path, key: str) -> dict:
    from .. import thumbs

    af.log("Packaging: thumbnails, subtitles, description, tags, Shorts teasers ...")
    af.progress("package", 0.05, "thumbnails")
    thumbs_out = []
    for spec, name in zip(pl.get("thumbnails") or [], ("A", "B")):
        jpg = pdir / f"thumbnail_{name}.jpg"
        im = thumbs.make(pl, spec, jpg)
        png = pdir / f"thumbnail_{name}.png"
        im.convert("RGB").resize((1280, 720)).save(png)
        jpg.unlink(missing_ok=True)
        thumbs_out.append(str(png))
    (pdir / "subtitles.srt").write_text(srt(pl["captions"]), encoding="utf-8")
    titles = [r["text"] for r in rank_titles(st["titles"])][:5]
    while len(titles) < 5:
        titles.append(
            (st["title"] + " " + ["(Full Story)", "| Animated", "| Short Film", "- A Story", "(Animated)"][len(titles)])[:60]
        )
    desc = description(st, pl)
    questions = [st["question"]["text"]] + list(st["question"].get("candidates", []))
    while len(questions) < 5:
        questions.append(
            ["What would you have done?", "Who came to mind first?", "What will you do tonight?", "Who do you need to call?"][
                len(questions) - 1
            ]
        )
    teasers = []
    if af.p.get("teasers", True):
        af.progress("package", 0.3, "Shorts teasers")
        teasers = make_teasers(af, st, pl, pdir)
    pk = {
        "title": titles[0],
        "titles": titles,
        "description": desc,
        "tags": tags_for(st),
        "final_question": questions[0],
        "question_variants": questions[:5],
        "question_scores": st["question"].get("scores"),
        "hooks": st.get("hooks", [])[:3],
        "pinned_comment": pinned_comment(st),
        "chapters": [[fmt_time(t), n] for t, n in chapters(pl)],
        "duration": round(pl["duration"], 2),
        "duration_text": fmt_time(pl["duration"]),
        "target_minutes": af.p["target_minutes"],
        "tuning": tuning,
        "thumbnails": thumbs_out,
        "videos": {k: v["path"] for k, v in outs.items()},
        "shorts": teasers,
        "subtitles": str(pdir / "subtitles.srt"),
        "ab_used": {"title": 0, "thumbnail": "A", "question": 0},
        "ai_narration": True,
        "true_story": bool(st.get("true_story")),
        "warnings": af.warnings,
        "words": len(words(" ".join(b["narration"] for b in st["beats"]))),
    }
    (pdir / "package.json").write_text(json.dumps(pk, indent=1, ensure_ascii=False), encoding="utf-8")
    (pdir / "description.txt").write_text(desc + "\n", encoding="utf-8")
    (pdir / "sources_and_licenses.txt").write_text(licenses_text(af, st), encoding="utf-8")
    out = af.dir / "output"
    out.mkdir(exist_ok=True)
    for v in outs.values():
        shutil.copy2(v["path"], out / Path(v["path"]).name)
    for f in thumbs_out + [
        str(pdir / "subtitles.srt"),
        str(pdir / "package.json"),
        str(pdir / "description.txt"),
        str(pdir / "sources_and_licenses.txt"),
    ]:
        shutil.copy2(f, out / Path(f).name)
    if teasers:
        (out / "shorts").mkdir(exist_ok=True)
        for t in teasers:
            shutil.copy2(t, out / "shorts" / Path(t).name)
    af.mark("package", key)
    af.progress("package", 1.0, "done")
    return pk


def safe_name(s: str) -> str:
    return re.sub(r"[^\w\- ]+", "", s).strip()[:60] or "story"
