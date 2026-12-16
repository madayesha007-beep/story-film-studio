"""Story engine (spec 4): theme -> story.json.

Two writers share one output format:
  * offline_story(): built-in original blueprints, no internet, no key, deterministic per seed
  * ai_story(): any writer exposing ask(system, user, history) -> text (Claude, Gemini, copy & paste)
Both run the retention linter and rewrite automatically (max 3 loops), keeping the best version.
"""

from __future__ import annotations

import json
import random
import re

from . import lint as L
from . import questions as Q
from .blueprint_kit import expand
from .palettes import PALETTES, TONES
from .schema import ACTS, CARDS, MOVES, POSES, PROPS, SCENES, SFX, repair, story_words, validate, words
from .similarity import History

PRE_ACTS = ("hook", "setup", "escalation")
DEFAULT_PARAMS = {
    "theme": None,
    "target_minutes": 3,
    "format": "long_16x9",
    "voice_pov": "first_person",
    "tone": None,
    "language": "en",
    "palette_mode": "auto",
    "seed": 1,
    "allow_repeat": False,
}


class StoryError(Exception):
    pass


def params_of(p: dict | None) -> dict:
    out = dict(DEFAULT_PARAMS)
    out.update({k: v for k, v in (p or {}).items() if v is not None or k == "theme"})
    out["target_minutes"] = max(3, min(11, int(round(float(out["target_minutes"])))))
    if out.get("tone") not in TONES:
        out["tone"] = None
    if out.get("theme") is not None and not str(out["theme"]).strip():
        out["theme"] = None
    return out


# --------------------------------------------------------------------------- offline
def _blueprints():
    from .blueprints import ALL

    return ALL


def pick_blueprint(params: dict, history: History | None = None, learnings: dict | None = None) -> dict:
    used = history.used_blueprints() if history else set()
    pool = [b for b in _blueprints() if params.get("allow_repeat") or b["id"] not in used]
    if not pool:
        raise StoryError(
            "All built-in stories have been used already, and the app never repeats a story. "
            "For new stories, choose an AI writer in Settings (the free Gemini key or copy & paste)."
        )
    theme = (params.get("theme") or "").lower()
    tone = params.get("tone")
    rng = random.Random(params.get("seed", 1))

    def score(b):
        s = 0.0
        if tone and b["tone"] == tone:
            s += 5
        for kw in b["themes"]:
            if kw in theme:
                s += 3
        s += rng.random() * 0.5
        return s

    return max(pool, key=score)


def _est_turn(beats) -> float:
    """Estimated turn position (0..1) of the real runtime: speech + pauses + end cards."""
    tim = L.estimate_timing({"beats": beats})
    i = next((k for k, b in enumerate(beats) if b["act"] == "turn"), None)
    if i is None or not tim:
        return 0.0
    return tim[i][0] / (tim[-1][1] + L.CARD_SECONDS)


def _select(bp: dict, target: int, pre_share: float, prefer: dict | None = None) -> list[dict]:
    """Required beats + optional chunks (a section prefix up to and including its next open loop), balancing
    pre-/post-turn words so the turn lands at 60-80 % of the runtime, and landing within ±3 % of the target."""
    beats = expand(bp)
    W = lambda b: len(words(b["narration"]))  # noqa: E731
    turn_si = next(b["_section"] for b in beats if b["act"] == "turn")
    chosen = {id(b) for b in beats if b["_opt"] == 0}
    prefer = prefer or {}
    units = []  # (priority, section, [beats]) in order inside each section
    sections = {}
    for b in beats:
        if b["_opt"] > 0:
            sections.setdefault(b["_section"], []).append(b)
    for si, bl in sections.items():
        chunk = []
        for b in bl:
            chunk.append(b)
            if b.get("open_loop"):
                units.append((si, chunk))
                chunk = []
        if chunk:
            units.append((si, chunk))

    def order(u):
        b0 = u[1][0]
        return (b0["_opt"] - prefer.get(b0["act"], 0), u[0], b0["_index"])

    pre_units = sorted([u for u in units if u[0] < turn_si], key=order)
    post_units = sorted([u for u in units if u[0] >= turn_si], key=order)

    def words_now():
        return sum(W(b) for b in beats if id(b) in chosen)

    def pre_words():
        return sum(W(b) for b in beats if id(b) in chosen and b["_section"] < turn_si)

    def take(pool):
        for u in pool:
            si, chunk = u
            if id(chunk[0]) in chosen:
                continue
            first_open = next((c for c in sections[si] if id(c) not in chosen), None)
            if first_open is None or first_open is not chunk[0]:
                continue  # keep each section a prefix
            add = sum(W(b) for b in chunk)
            if words_now() + add > target * 1.03:
                continue
            for b in chunk:
                chosen.add(id(b))
            return True
        return False

    def fill():
        while words_now() < target * 0.97:
            want_pre = pre_words() < pre_share * (words_now() + 1)
            if not (take(pre_units if want_pre else post_units) or take(post_units if want_pre else pre_units)):
                break

    fill()
    # short films: the full aftermath does not fit -> trim late required consequence beats, refill before the turn
    for _ in range(8):
        cur = [b for b in beats if id(b) in chosen]
        if _est_turn(cur) >= 0.62:
            break
        drop = [b for b in cur if b["act"] == "consequence" and b["_opt"] == 0 and b["_index"] > 0 and not b.get("keep")]
        if not drop:
            break
        chosen.discard(id(max(drop, key=lambda b: (b["_section"], b["_index"]))))
        while words_now() < target * 0.97 and take(pre_units):
            pass
    return [b for b in beats if id(b) in chosen]


def offline_story(params: dict, history: History | None = None, learnings: dict | None = None, log=print) -> dict:
    p = params_of(params)
    if p["language"] not in ("en", "en-gb"):
        raise StoryError("The built-in offline stories are in English. For Urdu or Hindi, choose an AI writer in Settings.")
    bp = pick_blueprint(p, history, learnings)
    target = L.target_words(p["target_minutes"])
    prefer = (learnings or {}).get("prefer_acts") or {}
    best, best_rep = None, None
    for attempt, share in enumerate((0.70, 0.73, 0.67, 0.76, 0.64)):
        sel = _select(bp, target, share, prefer)
        st = _assemble(bp, sel, p)
        rep = L.lint(st, p["target_minutes"], history_check=history.check(st) if history else None)
        if best is None or sum(not c["ok"] for c in rep["checks"]) < sum(not c["ok"] for c in best_rep["checks"]):
            best, best_rep = st, rep
        if rep["passed"]:
            break
        log(f"  offline story attempt {attempt + 1}: {', '.join(c['name'] for c in rep['checks'] if not c['ok'])}; re-balancing")
    best["lint"] = best_rep
    return best


def _assemble(bp: dict, sel: list[dict], p: dict) -> dict:
    clean = []
    for b in sel:
        nb = {k: v for k, v in b.items() if not k.startswith("_") and k != "keep"}
        if p.get("palette_mode") in PALETTES:
            nb["palette"] = p["palette_mode"]
        clean.append(nb)
    text = " ".join(b["narration"] for b in clean)
    ranked_q = Q.rank_questions(bp["question"], bp["anchor"]["text"], text)
    ranked_t = Q.rank_titles(bp["titles"])
    ranked_h = Q.rank_hooks(bp["hooks"], bp["anchor"]["text"])
    st = {
        "version": 1,
        "writer": "offline",
        "blueprint": bp["id"],
        "title": bp["title"],
        "tone": bp["tone"],
        "theme": p.get("theme"),
        "voice_pov": "first_person",
        "language": p["language"],
        "format": p["format"],
        "target_minutes": p["target_minutes"],
        "true_story": False,
        "anchor": dict(bp["anchor"]),
        "characters": [dict(c) for c in bp["characters"]],
        "beats": clean,
        "question": {"text": ranked_q[0]["text"], "candidates": [r["text"] for r in ranked_q[1:]], "scores": ranked_q},
        "titles": [r["text"] for r in ranked_t],
        "hooks": [r["text"] for r in ranked_h],
        "thumbs": list(bp.get("thumbs", [])),
        "cta": "Subscribe for the next story.",
        "seed": p["seed"],
    }
    st = repair(st)
    st["blueprint"], st["writer"] = bp["id"], "offline"
    st["question"]["scores"] = ranked_q
    return st


# --------------------------------------------------------------------------- AI writer
SYSTEM = """You write ORIGINAL short motivational / emotional story films for YouTube, narrated by one voice over
glowing stick-figure animation on a dark background. Colour shows emotion. You write only the story data; software
draws, voices and edits it.

WRITING RULES (a linter enforces them):
- Written for the ear: average sentence 16 words or fewer, none over 28, no semicolons, contractions, concrete nouns,
  no lecturing. One idea per sentence. Vary sentence length. Put a one- or two-word line (e.g. "Then.") before each twist.
- Original only: no real people, brands, song lyrics, famous quotes, or known stories retold. No medical, financial,
  political or real-person content. Do not claim it is a true story.
- Beat 1 is the HOOK: at most 14 words, contains a specific number or object, or a contradiction, and raises ONE question.
  Plant that number/object as "anchor" and pay it off again in a payoff beat near the end.
- At least one open loop (a new unanswered question or reversal) per minute: put it in the beat's "open_loop".
- The emotional turn (act "turn") starts at 60-80 % of the runtime. The consequence section is the slowest and saddest,
  with the shortest sentences. The payoff pays off the hook.
- The LAST beat is the final question (act "question"): second person, 10 words or fewer, cannot be answered yes/no,
  tied to the story's object or number. No "like and subscribe" anywhere in the narration.
- Length: about {words} words of narration in total (150 words per minute).

OUTPUT: one ```json block with this shape:
{{
 "title": "...", "titles": [5 YouTube titles, each 60 characters or fewer], "hooks": [3 hook variants],
 "anchor": {{"text": "the planted number/object", "kind": "number|object|contradiction"}},
 "tone": "{tone}", "voice_pov": "{pov}", "language": "{lang}",
 "characters": [{{"id": "me", "name": "I", "role": "protagonist", "markers": [], "age": "adult"}},
                {{"id": "dad", "name": "Dad", "role": "support", "markers": ["cap"], "age": "old"}},
                {{"id": "ego", "name": "Ego", "role": "concept", "label": "EGO", "palette": "ego_red"}}],
 "beats": [{{"act": "hook", "narration": "...", "emotion": "guilt", "open_loop": "...", "scene": "city_night_rain",
            "characters": ["me"], "poses": {{"me": "phone_to_ear"}}, "moves": {{}}, "props": ["phone"], "camera": "push_in",
            "caption_accent": ["thirty-seven"], "sfx": ["phone_ring"], "music_intensity": 0.4,
            "card": {{"type": "counter", "value": 37, "label": "MISSED CALLS"}}}}],
 "question": {{"text": "Whose call are you ignoring?", "candidates": [4 more final questions]}}
}}
Beats: 1-3 sentences each (about 6-12 seconds). acts in order: hook, setup, escalation, turn, consequence, payoff, question.
emotion: {emotions}
scene: {scenes}
poses: {poses}
moves: {moves}
props: {props}
camera: {cameras}
card types (optional UI overlay on a beat): {cards}
sfx: {sfx}
characters: "concept" role = an abstract idea shown as a labelled glowing figure (FEAR, TIME, EGO, DISCIPLINE, REGRET).
markers tell people apart: long_hair, dress, cap, tie, bun, bow, glasses, beard, cane. ages: child, adult, old.
palettes (optional per character or beat): {palettes}"""

USER = """Write the story now.
Theme: {theme}
Tone: {tone}
Length: {minutes} minutes = about {words} words of narration.
Point of view: {pov}. Language of the narration: {lang_name}.
{learnings}Reply with the ```json block only."""

LANG_NAMES = {"en": "English", "en-gb": "British English", "hi": "Hindi (Devanagari script)", "ur": "Urdu (Urdu script)"}


def extract_json(text: str):
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    raw = m.group(1) if m else text[text.find("{") : text.rfind("}") + 1]
    if not raw:
        raise ValueError("no JSON object in the answer")
    try:
        return json.loads(raw)
    except ValueError:
        cleaned = re.sub(r",\s*([}\]])", r"\1", raw)  # trailing commas
        cleaned = cleaned.replace("“", '"').replace("”", '"')
        return json.loads(cleaned)


def system_prompt(p: dict) -> str:
    from .palettes import EMOTIONS

    return SYSTEM.format(
        words=L.target_words(p["target_minutes"]),
        tone=p.get("tone") or "redemption",
        pov=p["voice_pov"],
        lang=p["language"],
        emotions=", ".join(sorted(EMOTIONS)),
        scenes=", ".join(sorted(SCENES)),
        poses=", ".join(sorted(POSES)),
        moves=", ".join(MOVES),
        props=", ".join(sorted(PROPS)),
        cameras="push_in, drift_left, drift_right, hold, pull_back, shake, close, rack_focus",
        cards="; ".join(f"{k} ({v})" for k, v in CARDS.items()),
        sfx=", ".join(SFX),
        palettes=", ".join(PALETTES),
    )


def user_prompt(p: dict, learnings: dict | None) -> str:
    notes = ""
    if learnings and learnings.get("notes"):
        notes = "Lessons from this channel's audience retention (apply them):\n- " + "\n- ".join(learnings["notes"][:6]) + "\n"
    return USER.format(
        theme=p.get("theme") or "your choice: an evergreen, relatable everyday situation",
        tone=p.get("tone") or "your choice among regret, redemption, discipline, gratitude, humility, resilience",
        minutes=p["target_minutes"],
        words=L.target_words(p["target_minutes"]),
        pov=p["voice_pov"].replace("_", " "),
        lang_name=LANG_NAMES.get(p["language"], "English"),
        learnings=notes,
    )


def ai_story(params: dict, ask, history: History | None = None, learnings: dict | None = None, log=print, max_rounds=3) -> dict:
    """ask(system, user, history_messages) -> str. Schema errors and lint failures are sent back for rewriting."""
    p = params_of(params)
    system = system_prompt(p)
    msg = user_prompt(p, learnings)
    convo = []
    best, best_rep = None, None

    def get_story(msg):
        for _attempt in range(3):
            reply = ask(system, msg, list(convo))
            convo.extend([{"role": "user", "content": msg}, {"role": "assistant", "content": reply}])
            try:
                data = extract_json(reply)
            except ValueError as e:
                log(f"  the answer was not valid JSON ({e}); asking again ...")
                msg = f"That answer was not valid JSON ({e}). Reply again with the same story as ONE valid ```json block only."
                continue
            st = repair(data)
            errs = validate(st)
            if not errs:
                return st
            log(f"  story format problems: {'; '.join(errs[:3])}; asking for a fix ...")
            msg = (
                "The story JSON has these problems:\n- "
                + "\n- ".join(errs)
                + "\nReply with the corrected complete ```json block."
            )
        st = repair(data) if "data" in locals() and isinstance(data, dict) else None
        if st and not validate(st):
            return st
        raise StoryError("The AI writer could not produce a valid story after 3 tries. Try again, or use the offline writer.")

    st = get_story(msg)
    for rnd in range(max_rounds + 1):
        st.update({"writer": "ai", "target_minutes": p["target_minutes"], "format": p["format"], "theme": p.get("theme")})
        if p.get("palette_mode") in PALETTES:
            for b in st["beats"]:
                b["palette"] = p["palette_mode"]
        text = " ".join(b["narration"] for b in st["beats"])
        cands = [st["question"]["text"]] + st["question"].get("candidates", [])
        ranked = Q.rank_questions(cands, st["anchor"]["text"], text)
        st["question"] = {"text": ranked[0]["text"], "candidates": [r["text"] for r in ranked[1:]], "scores": ranked}
        st["titles"] = [r["text"] for r in Q.rank_titles(st.get("titles") or [st["title"]])]
        st["hooks"] = [r["text"] for r in Q.rank_hooks(st.get("hooks") or [st["beats"][0]["narration"]], st["anchor"]["text"])]
        rep = L.lint(st, p["target_minutes"], history_check=history.check(st) if history else None)
        if best is None or sum(not c["ok"] for c in rep["checks"]) <= sum(not c["ok"] for c in best_rep["checks"]):
            best, best_rep = st, rep
        if rep["passed"] or rnd == max_rounds:
            break
        log(f"  lint round {rnd + 1}: fixing {', '.join(c['name'] for c in rep['checks'] if not c['ok'])} ...")
        msg = (
            "The retention linter found these problems. Rewrite the story to fix ALL of them, keeping everything else:\n- "
            + "\n- ".join(rep["fixes"])
            + f"\nCurrent length: {story_words(st)} words; target {L.target_words(p['target_minutes'])}. "
            "Reply with the complete corrected ```json block."
        )
        try:
            st = get_story(msg)
        except StoryError:
            break
    best["lint"] = best_rep
    if not best_rep["passed"]:
        log("  warning: the story still has lint problems after 3 rewrites; using the best version.")
    return best


ALL_ACTS = ACTS
