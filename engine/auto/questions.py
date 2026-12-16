"""Final-question and title/hook ranking (spec 4.5, 4.6). Heuristic, deterministic, explainable."""

from __future__ import annotations

import re

from .schema import words

YES_NO_STARTS = (
    "do ",
    "did ",
    "does ",
    "are ",
    "is ",
    "was ",
    "were ",
    "can ",
    "could ",
    "would ",
    "will ",
    "have ",
    "has ",
    "should ",
    "shall ",
)
OPEN_STARTS = ("who", "whose", "what", "which", "how", "where", "when", "why")
EMOTION_WORDS = {
    "never",
    "last",
    "too late",
    "secret",
    "ignored",
    "proud",
    "cried",
    "waited",
    "pretended",
    "stole",
    "quit",
    "no",
    "lost",
    "saved",
    "forgot",
}

NUMBER_WORDS = {
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
    "twenty",
    "thirty",
    "forty",
    "fifty",
    "sixty",
    "seventy",
    "eighty",
    "ninety",
    "hundred",
    "thousand",
    "first",
    "second",
    "third",
    "fourth",
    "fifth",
    "tenth",
    "fourteenth",
    "twentieth",
}


def has_number(text: str) -> bool:
    t = text.lower()
    if re.search(r"\d", t):
        return True
    return any(w.strip("-") in NUMBER_WORDS or any(p in NUMBER_WORDS for p in w.split("-")) for w in words(t))


def score_question(q: str, anchor: str = "", story_text: str = "") -> dict:
    t = q.strip()
    low = t.lower()
    n = len(words(t))
    s = {"curiosity": 0.0, "relevance": 0.0, "brevity": 0.0, "tie": 0.0}
    if low.endswith("?"):
        s["curiosity"] += 1
    if low.startswith(OPEN_STARTS) or re.search(r"\b(who|whose|what|which|how)\b", low):
        s["curiosity"] += 2
    if low.startswith(YES_NO_STARTS):
        s["curiosity"] -= 3
    yous = len(re.findall(r"\byou(r|rs|rself)?\b", low))
    s["relevance"] = min(3.0, yous * 1.5)
    s["brevity"] = 3.0 if n <= 7 else 2.0 if n <= 10 else -2.0
    a = [w for w in words(anchor.lower()) if len(w) > 2]
    if a and any(w in low for w in a):
        s["tie"] += 2
    common = {w for w in words(story_text.lower()) if len(w) > 4}
    s["tie"] += min(1.5, 0.5 * sum(1 for w in set(words(low)) if w in common))
    total = round(sum(s.values()), 2)
    ok = low.endswith("?") and not low.startswith(YES_NO_STARTS) and n <= 10 and yous > 0
    return {"text": t, "score": total, "parts": s, "valid": ok}


def rank_questions(candidates, anchor="", story_text="") -> list[dict]:
    seen, out = set(), []
    for c in candidates:
        c = str(c).strip()
        if c and c.lower() not in seen:
            seen.add(c.lower())
            out.append(score_question(c, anchor, story_text))
    return sorted(out, key=lambda r: (not r["valid"], -r["score"]))


def score_title(t: str) -> float:
    n = len(t)
    s = 0.0
    s += 2 if 30 <= n <= 60 else 1 if n < 30 else -3
    s += 2 if has_number(t) else 0
    s += 1.5 if re.search(r"\b(I|My|Me)\b", t) else 0
    s += sum(1 for w in EMOTION_WORDS if w in t.lower())
    s += 1 if "." in t.strip(".") or "?" in t else 0  # two-beat titles ("X. Y.") read as a story
    return round(s, 2)


def rank_titles(titles) -> list[dict]:
    out = [{"text": t[:60].rstrip(), "score": score_title(t[:60])} for t in dict.fromkeys(x.strip() for x in titles if x.strip())]
    return sorted(out, key=lambda r: -r["score"])


def rank_hooks(hooks, anchor="") -> list[dict]:
    out = []
    for h in dict.fromkeys(x.strip() for x in hooks if x.strip()):
        n = len(words(h))
        s = (3 if n <= 14 else -5) + (2 if has_number(h) else 0) + (2 if anchor and anchor.lower() in h.lower() else 0)
        s += 1 if re.search(r"\b(never|but|only|instead|not)\b", h.lower()) else 0
        out.append({"text": h, "score": s, "words": n})
    return sorted(out, key=lambda r: -r["score"])
