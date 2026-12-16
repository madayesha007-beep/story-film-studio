"""Tiny authoring kit for offline story blueprints.

A blueprint is a list of sections. Each section has defaults (act, emotion, scene, cast, poses) and a list of beats.
A beat is a narration string, or (narration, overrides). Sections with opt=0 form a complete 3-minute story;
optional sections (opt 1..9, lower = added first) deepen it and are always included as a prefix of their beats,
so a later beat never depends on an earlier one that was left out.
"""

from __future__ import annotations


def sec(act, emotion, scene, beats, *, opt=0, who=None, pose=None, cam=None, mus=None, name=None):
    return {
        "act": act,
        "emotion": emotion,
        "scene": scene,
        "beats": beats,
        "opt": opt,
        "who": who,
        "pose": pose or {},
        "cam": cam,
        "mus": mus,
        "name": name or act,
    }


def expand(blueprint: dict) -> list[dict]:
    """Flatten sections into beat dicts carrying their section key and optional level."""
    from .blueprints.loops import EXTRA_LOOPS

    extra = EXTRA_LOOPS.get(blueprint["id"], {})
    out = []
    for si, s in enumerate(blueprint["sections"]):
        for bi, b in enumerate(s["beats"]):
            text, ov = (b, {}) if isinstance(b, str) else (b[0], dict(b[1]))
            beat = {
                "act": ov.pop("act", s["act"]),
                "narration": text,
                "emotion": ov.pop("emotion", s["emotion"]),
                "scene": ov.pop("scene", s["scene"]),
                "characters": ov.pop("who", s["who"] or ["me"]),
                "poses": {**s["pose"], **ov.pop("pose", {})},
                "camera": ov.pop("cam", s["cam"] or ""),
                "music_intensity": ov.pop("mus", s["mus"] if s["mus"] is not None else 0.5),
                "_section": si,
                "_index": bi,
                "_opt": int(ov.pop("opt", s["opt"])),
            }
            if si in extra and extra[si][0] == bi and "loop" not in ov:
                ov["loop"] = extra[si][1]
            if "accent" in ov:
                beat["caption_accent"] = ov.pop("accent")
            if "loop" in ov:
                beat["open_loop"] = ov.pop("loop")
            if ov.pop("keep", False):
                beat["keep"] = True
            for k in ("props", "sfx", "card", "moves", "palette"):
                if k in ov:
                    beat[k] = ov.pop(k)
            if ov:
                raise ValueError(f"unknown beat keys {sorted(ov)} in {blueprint['id']} section {si}")
            out.append(beat)
    return out
