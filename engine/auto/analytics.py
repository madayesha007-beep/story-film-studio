"""Feedback loop (spec 9): YouTube Studio CSV -> drop-off moments -> beats -> learnings.json for the next story.

Accepts the audience-retention export (a position column in % or seconds, a retention column in %) and, optionally,
the overview export (impressions CTR, average view duration). Column names vary by Studio language and version,
so columns are found by keywords and by their numbers.
"""

from __future__ import annotations

import csv
import io
import json
import re
import time
from pathlib import Path

POS_KEYS = ("position", "video position", "time", "moment", "elapsed", "posición", "posição", "position de la vidéo")
RET_KEYS = ("retention", "audience", "watching", "retención", "retenção", "rétention")
CTR_KEYS = ("click-through", "ctr", "impressions click")
AVD_KEYS = ("average view duration", "avg view duration", "duración media", "average percentage viewed")


def _num(s: str):
    s = (s or "").strip().replace("%", "").replace(",", ".")
    m = re.fullmatch(r"(\d+):(\d{2})(?::(\d{2}))?", s)
    if m:
        a, b, c = m.groups()
        return int(a) * 3600 + int(b) * 60 + int(c) if c else int(a) * 60 + int(b)
    try:
        return float(s)
    except ValueError:
        return None


def parse_retention(text: str, duration: float) -> list[tuple[float, float]]:
    """-> [(seconds, retention 0..1+)] sorted by time."""
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    if not rows:
        raise ValueError("the CSV file is empty")
    head = [h.strip().lower() for h in rows[0]]
    pi = next((i for i, h in enumerate(head) if any(k in h for k in POS_KEYS)), None)
    ri = next((i for i, h in enumerate(head) if any(k in h for k in RET_KEYS) and i != pi), None)
    data = rows[1:]
    if pi is None or ri is None:  # fall back to the first two numeric columns
        numeric = [
            i for i in range(len(head)) if sum(_num(r[i]) is not None for r in data if i < len(r)) >= max(3, len(data) // 2)
        ]
        if len(numeric) < 2:
            raise ValueError("could not find a position column and a retention column in this CSV")
        pi, ri = numeric[0], numeric[1]
    pts = []
    for r in data:
        if max(pi, ri) >= len(r):
            continue
        p, v = _num(r[pi]), _num(r[ri])
        if p is None or v is None:
            continue
        pts.append((p, v))
    if len(pts) < 5:
        raise ValueError("the CSV has too few retention points")
    pmax = max(p for p, _ in pts)
    is_pct = pmax <= 100.5 and (":" not in "".join(r[pi] for r in data[:3] if pi < len(r)))
    vmax = max(v for _, v in pts)
    out = [((p / 100.0 * duration) if is_pct else p, v / 100.0 if vmax > 1.5 else v) for p, v in pts]
    return sorted(out)


def drops(curve, min_drop=0.035, window=6.0) -> list[dict]:
    """Moments where retention falls faster than the video's normal slope."""
    if len(curve) < 4:
        return []
    total = curve[0][1] - curve[-1][1]
    T = curve[-1][0] - curve[0][0] or 1.0
    base = total / T  # normal loss per second
    out = []
    for i in range(1, len(curve)):
        t0, v0 = curve[i - 1]
        t1, v1 = curve[i]
        dt = max(1e-3, t1 - t0)
        loss = v0 - v1
        excess = loss - base * dt
        if excess >= min_drop * max(1.0, dt / window):
            out.append({"t": round(t0, 1), "loss": round(loss, 3), "excess": round(excess, 3)})
    out.sort(key=lambda d: -d["excess"])
    return out[:8]


ADVICE = {
    "hook": "viewers left during the hook: open on the most surprising image and the number in the first sentence",
    "setup": "dips in the setup: shorten it and add an open loop in the first 20 seconds",
    "escalation": "dips in the escalation: raise the stakes sooner and add a reversal every 45 seconds",
    "turn": "dips at the turn: make the 'Then.' moment sharper and shorter",
    "consequence": "dips after the turn: keep the aftermath shorter and more concrete",
    "payoff": "dips before the payoff: bring the hook's object back sooner",
    "question": "most people leave before the question: shorten the payoff so the question comes earlier",
}
PREFER = {
    "setup": {"escalation": 2, "setup": -2},
    "escalation": {"escalation": -1, "consequence": 1},
    "consequence": {"consequence": -2, "escalation": 1},
    "hook": {},
    "turn": {},
    "payoff": {},
    "question": {},
}


def analyse(csv_text: str, project_dir: Path, overview_text: str | None = None) -> dict:
    """Map drop-offs of one published video to its story beats."""
    pdir = Path(project_dir)
    plan = json.loads((pdir / "4_timeline" / "plan.json").read_text())
    curve = parse_retention(csv_text, plan["duration"])
    beats = plan.get("story_beats") or []
    found = []
    for d in drops(curve):
        b = next((x for x in beats if x["t0"] <= d["t"] < x["t1"]), beats[-1] if beats else None)
        if not b:
            continue
        found.append({**d, "beat": b["id"], "act": b["act"], "text": b["text"]})
    rep = {
        "video": pdir.name,
        "time": int(time.time()),
        "drops": found,
        "points": len(curve),
        "end_retention": round(curve[-1][1], 3),
        "start_retention": round(curve[0][1], 3),
    }
    if overview_text:
        rep.update(parse_overview(overview_text))
    return rep


def parse_overview(text: str) -> dict:
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    out = {}
    if len(rows) >= 2:
        head = [h.lower() for h in rows[0]]
        vals = rows[-1] if not rows[-1][0].lower().startswith("total") else rows[-1]
        for i, h in enumerate(head):
            if any(k in h for k in CTR_KEYS) and i < len(vals):
                out["ctr"] = _num(vals[i])
            if any(k in h for k in AVD_KEYS) and i < len(vals):
                out["avg_view"] = _num(vals[i])
    return out


def update_learnings(path: Path, report: dict) -> dict:
    """Fold one report into learnings.json: counts per act, plain-English notes, preferences for the offline writer."""
    path = Path(path)
    L = json.loads(path.read_text()) if path.exists() else {"reports": [], "act_drops": {}, "notes": [], "prefer_acts": {}}
    L["reports"] = (L.get("reports", []) + [{k: report[k] for k in ("video", "time", "end_retention") if k in report}])[-30:]
    for d in report["drops"]:
        L["act_drops"][d["act"]] = L["act_drops"].get(d["act"], 0) + 1
    ranked = sorted(L["act_drops"].items(), key=lambda kv: -kv[1])
    L["notes"] = [ADVICE[a] for a, n in ranked if n > 0 and a in ADVICE][:4]
    prefer = {}
    for a, _n in ranked[:2]:
        for k, v in PREFER.get(a, {}).items():
            prefer[k] = prefer.get(k, 0) + v
    L["prefer_acts"] = prefer
    if report.get("ctr") is not None:
        L["last_ctr"] = report["ctr"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(L, indent=1))
    return L
