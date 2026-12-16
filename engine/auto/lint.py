"""Retention linter: the automatic quality gate of spec section 5.

lint(story, minutes) checks the written story (durations estimated at 150 words/min).
lint(story, minutes, timing=...) re-checks with the REAL beat times from the plan after voicing.
Each check returns ok/fail with a human-readable detail; `fixes` lists what a writer should change.
"""

from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from pathlib import Path

from .questions import has_number
from .schema import story_words, words

WPM = 150
DATA = Path(__file__).resolve().parent / "data"
CARD_SECONDS = 5.2  # question card (3.2 s) + CTA card (2 s) after the last spoken beat
SPEECH_WPM = 182  # spoken rate the tuner aims for (pauses come on top)
PAUSE = 0.45  # pause after each sentence
CONTRADICTION = re.compile(r"\b(never|but|yet|only|instead|not|no one|nobody|pretended|still)\b", re.I)


def target_words(minutes: float) -> int:
    """150 words per minute of narration, after the fixed card time (question, CTA, about one 1 s word card
    per minute and the twist pauses) is taken out: 3 min -> 426, 7 min -> 1014, 11 min -> 1602."""
    return int(round((minutes * 60 - 6.0 - minutes * 1.2) * WPM / 60))


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?…])\s+", re.sub(r"\s+", " ", text or "").strip())
    return [p for p in parts if words(p)]


def syllables(word: str) -> int:
    w = word.lower().strip("'’-")
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    return max(1, len(re.findall(r"[aeiouy]{1,2}", w)))


def grade_level(text: str) -> float:
    sents = sentences(text)
    ws = words(text)
    if not sents or not ws:
        return 0.0
    syl = sum(syllables(w) for w in ws)
    return round(0.39 * len(ws) / len(sents) + 11.8 * syl / len(ws) - 15.59, 1)


@lru_cache(maxsize=1)
def _quotes() -> list[list[str]]:
    out = []
    for line in (DATA / "famous_quotes.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip().lower()
        if line and not line.startswith("#"):
            out.append([w.lower().replace("’", "'") for w in words(line)])
    return out


@lru_cache(maxsize=1)
def _blocklist() -> dict:
    return json.loads((DATA / "blocklist.json").read_text(encoding="utf-8"))


def _norm_words(text):
    return [w.lower().replace("’", "'").replace("'", "") for w in words(text)]


def quote_overlap(text: str, n: int = 8) -> list[str]:
    tw = _norm_words(text)
    grams = {" ".join(tw[i : i + n]) for i in range(max(0, len(tw) - n + 1))}
    hits = []
    for q in _quotes():
        qn = [w.replace("'", "") for w in q]
        for i in range(max(0, len(qn) - n + 1)):
            if " ".join(qn[i : i + n]) in grams:
                hits.append(" ".join(q))
                break
    return hits


def blocked_names(text: str) -> list[str]:
    bl = _blocklist()
    hits = []
    for group in ("brands", "people", "sensitive"):
        for name in bl[group]:
            if re.search(r"(?<![\w])" + re.escape(name) + r"(?![\w])", text, re.I):
                hits.append(f"{group[:-1] if group != 'sensitive' else 'topic'}: {name}")
    return hits


def estimate_timing(story: dict) -> list[tuple[float, float]]:
    """Beat start/end in seconds: speech at the tuned rate plus a pause after every sentence."""
    t, out = 0.0, []
    for b in story["beats"]:
        ss = sentences(b["narration"])
        d = len(words(b["narration"])) * 60.0 / SPEECH_WPM + PAUSE * len(ss)
        d += sum(1.3 for x in ss if len(words(x)) <= 2)  # twist lines get a longer lead + hold
        out.append((t, t + d))
        t += d
    return out


def lint(story: dict, minutes: float, timing: list | None = None, history_check: dict | None = None) -> dict:
    beats = story.get("beats", [])
    tim = timing or estimate_timing(story)
    total = (tim[-1][1] if tim else 0.0) + CARD_SECONDS
    real = timing is not None
    checks, fixes = [], []

    def add(cid, name, ok, detail, fix=None, warn_only=False):
        checks.append({"id": cid, "name": name, "ok": bool(ok), "detail": detail, "warn_only": warn_only})
        if not ok and fix:
            fixes.append(fix)

    # 1 hook
    hook = beats[0]["narration"] if beats else ""
    hw = len(words(hook))
    anchor = story.get("anchor", {}).get("text", "")
    hooky = has_number(hook) or (anchor and anchor.lower() in hook.lower()) or bool(CONTRADICTION.search(hook))
    add(
        1,
        "Hook",
        hw <= 14 and hooky and beats and beats[0]["act"] == "hook",
        f"{hw} words; number/object/contradiction: {'yes' if hooky else 'no'}",
        "Rewrite beat 1 (the hook): at most 14 words, with a specific number or object, or a contradiction, "
        "that raises one question.",
    )

    # 2 open loops per minute
    loops = sum(1 for b in beats if b.get("open_loop"))
    need = max(1, math.ceil((total - CARD_SECONDS) / 60.0))
    gaps = []
    last = 0.0
    for (t0, _t1), b in zip(tim, beats):
        if b.get("open_loop"):
            gaps.append(t0 - last)
            last = t0
    gaps.append((tim[-1][1] if tim else 0) - last)
    add(
        2,
        "Open loops",
        loops >= need,
        f"{loops} open loops for {need} minute(s)",
        "Add open loops (a new unanswered question or reversal, field open_loop) so there is at least one per minute: "
        f"need {need}, have {loops}.",
    )

    # 3 sentence length
    sl = [len(words(s)) for b in beats for s in sentences(b["narration"])]
    avg = sum(sl) / len(sl) if sl else 0.0
    mx = max(sl) if sl else 0
    semis = sum(b["narration"].count(";") for b in beats)
    add(
        3,
        "Sentence length",
        avg <= 16 and mx <= 28 and semis == 0,
        f"average {avg:.1f} words, longest {mx}, semicolons {semis}",
        "Shorten sentences: average 16 words or fewer, none over 28, no semicolons.",
    )

    # 4 no beat longer than 12 s without a change (captions change per sentence, scenes per beat)
    longest_sentence_s = mx * 60.0 / WPM
    if real:
        longest_sentence_s = max((x for x in story.get("_sentence_seconds", []) or [0]), default=0)
    add(
        4,
        "Visual change ≤ 12 s",
        longest_sentence_s <= 12.0,
        f"longest single caption ≈ {longest_sentence_s:.1f} s",
        "Split any sentence that takes longer than 12 seconds to say.",
    )

    # 5 turning point position
    turn_i = next((i for i, b in enumerate(beats) if b["act"] == "turn"), None)
    pos = (tim[turn_i][0] / total) if (turn_i is not None and total) else 0.0
    add(
        5,
        "Turning point 60-80 %",
        0.6 <= pos <= 0.8,
        f"turn starts at {pos:.0%} of the runtime",
        f"Move the turning point to 60-80 % of the runtime (now {pos:.0%}): "
        f"{'lengthen' if pos < 0.6 else 'shorten'} the setup/escalation.",
    )

    # 6 anchor returns in the payoff
    pay = " ".join(b["narration"] for b in beats if b["act"] == "payoff").lower()
    aw = [w for w in words(anchor.lower()) if len(w) > 2]
    ok6 = bool(anchor) and (anchor.lower() in pay or (aw and all(w in pay for w in aw)))
    add(
        6,
        "Hook pays off",
        ok6,
        f"anchor '{anchor}' {'appears' if ok6 else 'missing'} in the payoff",
        f"Mention the hook's anchor '{anchor}' again in a payoff beat.",
    )

    # 7 question last, CTA after
    q = story.get("question", {}).get("text", "")
    ok7 = bool(beats) and beats[-1]["act"] == "question" and q.endswith("?") and bool(story.get("cta"))
    add(
        7,
        "Question last, then CTA",
        ok7,
        f"last beat: {beats[-1]['act'] if beats else '-'}; question: '{q}'",
        "Make the last beat the final question (ending with '?'); keep the CTA for after it.",
    )

    # 8 word count
    tw = target_words(minutes)
    n = story_words(story)
    add(
        8,
        "Length ±5 %",
        abs(n - tw) <= 0.05 * tw,
        f"{n} words, target {tw} ({(n - tw) / tw:+.1%})",
        f"{'Add' if n < tw else 'Remove'} about {abs(n - tw)} words by {'adding' if n < tw else 'removing'} whole sentences "
        "in setup/escalation/consequence beats (keep the hook, turn and payoff).",
    )

    # 9 originality
    text = " ".join(b["narration"] for b in beats) + " " + story.get("title", "") + " " + q
    qhits = quote_overlap(text)
    bhits = blocked_names(text)
    dup = history_check or {}
    ok9 = not qhits and not bhits and not dup.get("duplicate")
    det = []
    if qhits:
        det.append("quotes: " + "; ".join(qhits[:3]))
    if bhits:
        det.append("names/topics: " + ", ".join(bhits[:6]))
    if dup.get("duplicate"):
        det.append(f"too similar to your earlier story '{dup.get('title')}' ({dup.get('score'):.0%})")
    add(
        9,
        "Originality",
        ok9,
        "; ".join(det) or "no known quotes, brands, real people or sensitive topics",
        "Remove known quotes, brand names, real people and medical/financial/political content; write it in your own words.",
    )

    # 10 reading level
    g = grade_level(" ".join(b["narration"] for b in beats))
    add(
        10,
        "Reading level",
        g <= 8.0,
        f"grade {g} (target about 5-7; easier is fine for listening)",
        "Use simpler, shorter words.",
        warn_only=False,
    )

    failed = [c for c in checks if not c["ok"] and not c["warn_only"]]
    return {
        "passed": not failed,
        "checks": checks,
        "fixes": fixes,
        "words": n,
        "target_words": tw,
        "seconds": round(total, 1),
        "timed_from": "audio" if real else "estimate",
    }


def report_text(rep: dict) -> str:
    lines = [f"Retention lint ({rep['timed_from']}): {'PASS' if rep['passed'] else 'FAIL'}"]
    for c in rep["checks"]:
        lines.append(f"  {'✓' if c['ok'] else '✗'} {c['id']:>2}. {c['name']}: {c['detail']}")
    return "\n".join(lines)
