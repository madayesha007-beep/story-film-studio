"""Duplicate guard (spec 10): every video must differ meaningfully from the user's earlier ones."""

from __future__ import annotations

import json
import time
from pathlib import Path

from .schema import words

SHINGLE = 5
BLOCK_AT = 0.45  # share of the new story's 5-word shingles already used in one earlier story


def shingles(text: str, n: int = SHINGLE) -> set:
    w = [x.lower() for x in words(text)]
    return {" ".join(w[i : i + n]) for i in range(max(0, len(w) - n + 1))}


def story_text(story: dict) -> str:
    return " ".join(b.get("narration", "") for b in story.get("beats", []))


def containment(new: set, old: set) -> float:
    return len(new & old) / len(new) if new else 0.0


class History:
    """history.jsonl in the app data folder: one line per finished story (id, title, blueprint, shingles)."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
        return out

    def used_blueprints(self) -> set:
        return {e.get("blueprint") for e in self.entries() if e.get("blueprint")}

    def check(self, story: dict, ignore_id: str | None = None) -> dict:
        new = shingles(story_text(story))
        worst = {"score": 0.0, "title": None, "id": None}
        for e in self.entries():
            if ignore_id and e.get("id") == ignore_id:
                continue
            sc = containment(new, set(e.get("shingles", [])))
            if sc > worst["score"]:
                worst = {"score": round(sc, 3), "title": e.get("title"), "id": e.get("id")}
        worst["duplicate"] = worst["score"] >= BLOCK_AT
        return worst

    def add(self, project_id: str, story: dict):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        keep = [e for e in self.entries() if e.get("id") != project_id]
        keep.append(
            {
                "id": project_id,
                "title": story.get("title"),
                "blueprint": story.get("blueprint"),
                "time": int(time.time()),
                "shingles": sorted(shingles(story_text(story))),
            }
        )
        self.path.write_text("".join(json.dumps(e) + "\n" for e in keep), encoding="utf-8")
