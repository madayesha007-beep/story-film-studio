"""Timeline builder (spec 4 -> 7): story.json -> engine timeline.

Everything visual is derived here, deterministically: sets, light, palettes, staging, poses, moves, props,
camera, pattern interrupts, the turning-point flash, chapter music, captions, cards and thumbnails.
Durations are never estimated here: the compiler voices each sentence and times the timeline from the real audio.
"""

from __future__ import annotations

import re

from ..rig import POSES as ENGINE_POSES
from ..sets import SETS
from .palettes import PALETTES, mood_for, palette_for
from .schema import POSES, PROPS, SCENES, words

TONE_COLOR = {
    "regret": "#5AA9FF",
    "redemption": "#FF8FB1",
    "discipline": "#3DFFA0",
    "gratitude": "#FFB347",
    "humility": "#FFD84A",
    "resilience": "#FF8FB1",
}
GLOW_BY_EMOTION = {
    "joy": 0.95,
    "triumph": 1.0,
    "hope": 0.9,
    "warmth": 0.8,
    "gratitude": 0.85,
    "determination": 0.75,
    "calm": 0.6,
    "memory": 0.7,
    "pride": 0.7,
    "anger": 0.55,
    "mystery": 0.5,
    "fear": 0.4,
    "loneliness": 0.3,
    "shame": 0.3,
    "guilt": 0.3,
    "grief": 0.15,
}
DEFAULT_POSE = {
    "grief": "sad",
    "guilt": "sad",
    "shame": "hunch",
    "loneliness": "sad",
    "fear": "hold_chest",
    "anger": "angry",
    "joy": "arms_up",
    "triumph": "arms_up",
    "hope": "look_up",
    "gratitude": "hold_chest",
    "pride": "arms_crossed",
    "determination": "stand",
    "calm": "stand",
    "memory": "stand",
    "warmth": "stand",
    "mystery": "stand",
}
CAMERA_MAP = {
    "push_in": "push_in",
    "drift_left": "drift",
    "drift_right": "drift_right",
    "hold": "hold",
    "pull_back": "pull_out",
    "shake": "hold",
    "close": "close",
    "rack_focus": "rack_focus",
}
CAMERA_CYCLE = ["push_in", "drift", "slow_push", "drift_right", "pull_out", "push_in", "hold"]
HOLD_POSES = {"phone_to_ear": "phone", "look_at_phone": "phone", "read": "book"}
SEATED_STORY = {"sit", "type"}
SFX_MAP = {"rain": None, "crowd": "crowd", "tire_screech": "tire_screech"}
INTERRUPT_EVERY = 36.0  # seconds (spec: every 30-45 s)
SEC_PER_WORD = 60.0 / 150


def _seats(setname):
    return [k for k, a in SETS[setname].anchors.items() if a.get("seat")]


def _face(setname, anchor, default="right"):
    a = SETS[setname].anchors.get(anchor, {})
    f = a.get("face")
    return default if f is None else ("right" if f > 0 else "left")


def _sentences(text):
    return [p for p in re.split(r"(?<=[.!?…])\s+", text.strip()) if p.strip()]


def _engine_pose(story_pose, seated):
    pair = POSES.get(story_pose, ("stand", "sit"))
    p = pair[1] if seated else pair[0]
    return p if p in ENGINE_POSES else ("sit" if seated else "stand")


def _key_word(question: str, anchor: str) -> str:
    q = question.upper()
    for w in words(anchor.upper()):
        if len(w) > 2 and w in q:
            return w
    for cand in ("YOU", "YOUR", "YOURS"):
        if re.search(rf"\b{cand}\b", q):
            return cand
    ws = [w for w in words(q) if len(w) > 3]
    return ws[-1] if ws else words(q)[-1]


STOP_END = {"I", "A", "AN", "THE", "TO", "OF", "MY", "AND", "BUT", "FOR", "IN", "ON", "AT", "WITH", "HIS", "HER", "WAS"}


def headline(story, which=0):
    """2-5 big words for a thumbnail: the blueprint's own line, else the shortest complete clause of a title."""
    if story.get("thumbs") and len(story["thumbs"]) > which:
        return story["thumbs"][which].upper()
    clauses = []
    for t in story.get("titles") or [story["title"]]:
        for c in re.split(r"[.?!:|,]", t):
            ws = words(c.upper().replace("'", "’"))
            if 2 <= len(ws) <= 5:
                clauses.append(" ".join(ws).replace("’", "'"))
    if len(clauses) > which:
        return clauses[which]
    ws = words((story.get("titles") or [story["title"]])[0].upper())[:5]
    while len(ws) > 2 and ws[-1] in STOP_END:
        ws.pop()
    return " ".join(ws)


class Builder:
    def __init__(self, story: dict, settings: dict | None = None, teaser: bool = False):
        self.st = story
        self.s = settings or {}
        self.teaser = teaser
        self.chars = {c["id"]: c for c in story["characters"]}
        self.prot = next(c["id"] for c in story["characters"] if c["role"] == "protagonist")
        self.cam_i = 0
        self.since_interrupt = 0.0
        self.interrupt_i = 0
        self.scene_ids = []

    # ------------------------------------------------------------ cast
    def cast(self):
        out = {}
        for c in self.st["characters"]:
            e = {"name": c["name"], "markers": list(c.get("markers") or []), "age": c.get("age") or "adult"}
            if c["role"] == "protagonist":
                e["protagonist"] = True
            if c["role"] == "concept":
                e["label"] = c.get("label") or c["name"].upper()
                e["glow"] = c.get("palette") or "violet_mystery"
                e["cane"] = False
            elif c.get("palette"):
                e["glow"] = c["palette"]
            out[c["id"]] = e
        return out

    # ------------------------------------------------------------ staging
    def stage(self, b, setname):
        who = [c for c in b["characters"] if c in self.chars] or [self.prot]
        if self.prot in who:
            who = [self.prot] + [c for c in who if c != self.prot]
        poses = {
            c: b.get("poses", {}).get(c) or (DEFAULT_POSE.get(b["emotion"], "stand") if c == self.prot else "stand") for c in who
        }
        actors, acts = {}, []
        seats = _seats(setname)
        free_seats = list(seats)
        people = [c for c in who if self.chars[c]["role"] != "concept"]
        concepts = [c for c in who if self.chars[c]["role"] == "concept"]
        base_x = {1: [900], 2: [800, 1100], 3: [700, 960, 1220]}[max(1, min(3, len(people)))]
        if any(poses[c] == "hug" for c in people) and len(people) >= 2:
            base_x = [925, 995] + base_x[2:]
        if any(poses[c] == "hold_hands" for c in people) and len(people) >= 2:
            base_x = [880, 970] + base_x[2:]
        for i, c in enumerate(people):
            sp = poses[c]
            a = {}
            if sp == "lie_in_bed" and "bed" in SETS[setname].anchors:
                a.update(at="bed", on="bed", pose="lie", face=_face(setname, "bed"))
            elif sp in SEATED_STORY and free_seats:
                seat = free_seats.pop(0)
                a.update(at=seat, pose=_engine_pose(sp, True), face=_face(setname, seat))
            else:
                face = "right" if (i == 0 or len(people) == 1) else "left"
                if sp == "hold_hands" or (sp == "look_back" and i == 0):
                    face = "right" if sp == "hold_hands" else "left"
                a.update(at=base_x[min(i, len(base_x) - 1)], pose=_engine_pose(sp, False), face=face)
            hold = HOLD_POSES.get(sp)
            props = b.get("props") or []
            if c == self.prot:
                for pr in props:
                    item = PROPS.get(pr, "")
                    if not item.startswith("@") and (hold is None or pr == hold):
                        if hold or pr in (
                            "phone",
                            "letter",
                            "photo",
                            "trophy",
                            "medal",
                            "book",
                            "flowers",
                            "gift",
                            "cash",
                            "keys",
                            "umbrella",
                            "cup",
                        ):
                            if a.get("pose") not in ("lie",):
                                a["hold"] = item
                            break
            actors[c] = a
        px = (
            actors[self.prot]["at"]
            if self.prot in actors and isinstance(actors[self.prot]["at"], (int, float))
            else (SETS[setname].anchors.get(actors.get(self.prot, {}).get("at", "center"), {}).get("x", 960))
        )
        for j, c in enumerate(concepts):
            x = px + (320 + 140 * j) * (1 if px < 1150 else -1)
            sp = poses[c]
            actors[c] = {"at": max(260, min(1660, x)), "pose": _engine_pose(sp, False), "face": "left" if x > px else "right"}
        # moves
        for c, mv in (b.get("moves") or {}).items():
            if c not in actors:
                continue
            a = actors[c]
            x = a["at"] if isinstance(a["at"], (int, float)) else SETS[setname].anchors.get(a["at"], {}).get("x", 960)
            if mv == "walk_in":
                a["at"] = "offscreen_left" if x < 960 else "offscreen_right"
                a["face"] = "right" if x < 960 else "left"
                acts.append({"actor": c, "do": "walk", "to": x, "speed": "normal"})
            elif mv == "walk_out":
                acts.append({"actor": c, "do": "walk", "to": "offscreen_right", "speed": "normal", "at": 0.6})
            elif mv in ("walk_left", "walk_right"):
                acts.append(
                    {
                        "actor": c,
                        "do": "walk",
                        "to": max(300, min(1620, x + (-300 if mv == "walk_left" else 300))),
                        "speed": "slow",
                    }
                )
            elif mv == "run":
                a["at"] = max(260, x - 420)
                a["face"] = "right"
                acts.append({"actor": c, "do": "walk", "to": min(1660, x + 420), "speed": "run"})
            elif mv == "enter":
                a["opacity"] = 0
                acts.append({"actor": c, "do": "enter", "dur": 1.0})
            elif mv == "exit":
                acts.append({"actor": c, "do": "exit", "dur": 1.2, "at": 1.0})
            elif mv == "fall":
                acts.append({"actor": c, "do": "pose", "pose": "lie", "dur": 0.35, "at": 0.6})
                acts.append({"fx": "shake", "amp": 1.0, "at": 0.85})
            elif mv == "turn":
                acts.append(
                    {"actor": c, "do": "turn", "face": "left" if a.get("face", "right") == "right" else "right", "at": 0.5}
                )
        if poses.get(self.prot) == "fall" and self.prot in actors:  # a fall pose = the act of falling
            actors[self.prot]["pose"] = "stand"
            acts.append({"actor": self.prot, "do": "pose", "pose": "lie", "dur": 0.35, "at": 0.4})
            acts.append({"fx": "shake", "amp": 1.0, "at": 0.65})
        for c in people:
            if c != self.prot and poses.get(c) == "fall":
                actors[c]["pose"] = "stand"
                acts.append({"actor": c, "do": "pose", "pose": "lie", "dur": 0.35, "at": 0.4})
        return actors, acts

    def objects(self, b, setname, actors):
        objs, acts = [], []
        sd = SETS[setname]
        held = {a.get("hold") for a in actors.values()}
        surf = next((s for s in ("table", "desk", "counter", "nightstand", "bench") if s in sd.surfaces), "ground")
        x_anchor = {"table": "table", "desk": "desk", "counter": "counter", "nightstand": "nightstand"}.get(surf)
        for i, pr in enumerate(b.get("props") or []):
            item = PROPS.get(pr)
            if not item:
                continue
            if item.startswith("@"):
                kind = item[1:]
                if kind in ("car", "truck", "bus") and setname in ("street", "road", "bridge"):
                    acts.append({"set": "car", "do": "pass", "dir": "right", "kind": kind, "at": 0.6})
                elif kind == "door" and setname == "house":
                    acts.append({"set": "door", "do": "open", "at": 0.5})
                continue
            if item in held:
                continue
            at = x_anchor if x_anchor and x_anchor in sd.anchors else 1180 + 60 * i
            objs.append({"id": f"p{i}", "type": item, "at": at, "dx": -30 + 50 * i, "on": surf if x_anchor else "ground"})
        return objs, acts

    # ------------------------------------------------------------ scenes
    def camera(self, b, i_in_story):
        c = CAMERA_MAP.get(b.get("camera") or "")
        if c:
            return c
        if b["act"] in ("turn",):
            return "hold"
        if b["act"] == "consequence":
            return ["push_in", "close", "slow_push"][i_in_story % 3]
        c = CAMERA_CYCLE[self.cam_i % len(CAMERA_CYCLE)]
        self.cam_i += 1
        return c

    def scenes_for(self, bi, b, prev_palette):
        setname, light, weather = SCENES[b["scene"]]
        pal = b.get("palette") or palette_for(
            b["emotion"], self.s.get("palette_mode") if self.s.get("palette_mode") in PALETTES else None
        )
        if pal == "dawn_pink" and SETS[setname].exterior:
            light = "sunrise"
        if "rain" in (b.get("sfx") or []) and SETS[setname].exterior and weather == "none":
            weather = "rain"
        actors, acts = self.stage(b, setname)
        objs, oacts = self.objects(b, setname, actors)
        acts += oacts
        sents = _sentences(b["narration"])
        groups = [sents]
        est = len(words(b["narration"])) * SEC_PER_WORD
        if est > 12.5 and len(sents) >= 2:  # scene change every 6-12 s
            half = max(1, len(sents) // 2)
            groups = [sents[:half], sents[half:]]
        out = []
        for gi, g in enumerate(groups):
            sid = f"b{bi:03d}" + ("" if gi == 0 else chr(ord("a") + gi))
            cam = self.camera(b, bi + gi)
            sc = {
                "id": sid,
                "set": setname,
                "light": light,
                "weather": weather,
                "camera": cam,
                "focus": self.prot if self.prot in actors else None,
                "palette": pal,
                "transition": "fade",
                "glow": GLOW_BY_EMOTION.get(b["emotion"], 0.6) if gi == 0 else None,
                "actors": {k: dict(v) for k, v in actors.items()},
                "objects": [dict(o) for o in objs],
                "beats": [],
            }
            if sc["glow"] is None:
                sc.pop("glow")
            if sc["focus"] is None:
                sc.pop("focus")
            if gi > 0:  # second half: same place, new framing, people settled where the first half left them
                for a in sc["actors"].values():
                    a.pop("opacity", None)
            for si, sent in enumerate(g):
                eb = {"say": sent, "accent": b.get("caption_accent") or [], "gap_scale": 1.3}
                if len(words(sent)) <= 2 and not sent.endswith("?"):
                    eb["lead"] = 0.9  # pause before a twist line
                    eb["hold"] = 1.2
                if b["act"] == "consequence":
                    eb["speed_scale"] = 0.91  # slowest, most emotional section
                if si == 0 and gi == 0:
                    eb["do"] = [a for a in acts]
                    sfx = []
                    for x in b.get("sfx") or []:
                        m = SFX_MAP.get(x, x)
                        if m:
                            sfx.append(m)
                    if sfx:
                        eb["sfx"] = sfx
                    if b.get("card") and not self.teaser:
                        eb["card"] = b["card"]
                    if b.get("camera") == "shake":
                        eb["do"].append({"fx": "shake", "amp": 0.8, "at": 0.3})
                    if b["music_intensity"] >= 0.85:
                        eb["music"] = "swell"
                out_b = sc["beats"]
                out_b.append(eb)
            out.append(sc)
        return out, pal

    def interrupt(self, b, pal, prev_pal):
        """Every 30-45 s: palette flash, zoom punch, prop pop-in or a one-word card (cycled)."""
        kind = ["flash", "zoom", "word", "pop"][self.interrupt_i % 4]
        self.interrupt_i += 1
        accent = (b.get("caption_accent") or [None])[0] or self.st["anchor"]["text"]
        return kind, accent

    def build(self) -> dict:
        st = self.st
        chapters, cur = [], None
        prev_pal = None
        turn_done = False
        beats = st["beats"]
        for bi, b in enumerate(beats):
            if b["act"] == "question" and bi == len(beats) - 1:
                pass
            if cur is None or cur["_act"] != b["act"]:
                cur = {
                    "_act": b["act"],
                    "title": b["act"].title() if b["act"] != "hook" else "Intro",
                    "card": False,
                    "scenes": [],
                    "_moods": [],
                }
                if not chapters:
                    cur["cold_open"] = True
                chapters.append(cur)
            scenes, pal = self.scenes_for(bi, b, prev_pal)
            first = scenes[0]
            est = len(words(b["narration"])) * SEC_PER_WORD
            # turning point: full-frame flash to the new colour, music cut, glow drops
            if b["act"] == "turn" and not turn_done and len(words(b["narration"])) > 2:
                turn_done = True
                first["beats"][0].setdefault("do", []).append({"fx": "flash", "color": PALETTES[pal]["glow"], "at": 0.1})
                first["beats"][0]["music"] = "cut"
                first["transition"] = "cut"
            elif b["act"] == "turn" and not turn_done:
                first["transition"] = "cut"
            # pattern interrupts
            if self.since_interrupt >= INTERRUPT_EVERY and b["act"] not in ("hook", "question") and bi > 0:
                kind, accent = self.interrupt(b, pal, prev_pal)
                if kind == "word" and not self.teaser:
                    cur["scenes"].append({"word_card": accent.upper().rstrip(".") + ".", "dur": 1.1, "palette": pal})
                elif kind == "flash":
                    first["beats"][0].setdefault("do", []).append({"fx": "flash", "color": PALETTES[pal]["glow"], "at": 0.05})
                elif kind == "zoom":
                    first["beats"][0]["camera"] = {
                        "zoom": 1.24,
                        "focus": self.prot if self.prot in first["actors"] else None,
                        "time": 0.5,
                    }
                    if first["beats"][0]["camera"]["focus"] is None:
                        first["beats"][0]["camera"].pop("focus")
                elif kind == "pop" and not first["beats"][0].get("card"):
                    first["beats"][0]["card"] = {"type": "word", "text": accent.upper()}
                self.since_interrupt = 0.0
            self.since_interrupt += est
            cur["scenes"].extend(scenes)
            cur["_moods"].append(mood_for(b["emotion"]))
            prev_pal = pal
        for ch in chapters:
            moods = ch.pop("_moods")
            act = ch.pop("_act")
            mood = max(set(moods), key=moods.count)
            if act == "turn":
                mood = "heartbreak"
            elif act in ("payoff", "question"):
                mood = "hope"
            ch["mood"] = mood
        chapters[-1]["outro_mood"] = "hope"
        q = st["question"]["text"]
        color = TONE_COLOR.get(st.get("tone"), "#FFB347")
        if self.s.get("palette_mode") in PALETTES:
            color = PALETTES[self.s["palette_mode"]]["glow"]
        hook_scene = chapters[0]["scenes"][0]["id"]
        pay_scene = next(
            (sc["id"] for ch in chapters if ch["title"] == "Payoff" for sc in ch["scenes"] if "id" in sc), hook_scene
        )
        turn_scene = next((sc["id"] for ch in chapters if ch["title"] == "Turn" for sc in ch["scenes"] if "id" in sc), pay_scene)
        tl = {
            "title": st["title"],
            "color": color,
            "language": st.get("language", "en"),
            "target_minutes": st.get("target_minutes"),
            "ending": "hopeful",
            "narrator": {"voice": self.s.get("voice") or "am_michael", "speed": float(self.s.get("speed", 0.9))},
            "glow_start": 0.7,
            "cast": self.cast(),
            "chapters": chapters,
            "question": {"text": q, "key": _key_word(q, st["anchor"]["text"])},
            "question_seconds": 3.2,
            "end_seconds": 2.0,
            "end_text": st.get("cta") or "Subscribe for the next story.",
            "end_sub": self.s.get("channel_name") or "",
            "channel": self.s.get("watermark") or None,
            "xfade": 0.6,
            "grade": True,
            "gap_scale": 1.3,
            "captions": {"position": "top" if self.teaser else "bottom", "mode": "phrase" if self.teaser else "sentence"},
            "mix": {"music_duck_db": -18.0, "attack": 0.12, "release": 0.6, "music_db": 1.0},
            "thumbnails": [
                {
                    "scene": hook_scene,
                    "at": 0.6,
                    "text": headline(st, 0),
                    "key": _thumb_key(headline(st, 0), st["anchor"]["text"]),
                },
                {
                    "scene": turn_scene,
                    "at": 0.5,
                    "text": headline(st, 1),
                    "key": _thumb_key(headline(st, 1), st["anchor"]["text"]),
                },
            ],
            "youtube": {"title": (st.get("titles") or [st["title"]])[0][:100]},
        }
        return tl


def _thumb_key(text, anchor):
    ws = words(text.upper())
    for w in words(anchor.upper()):
        if w in ws:
            return w
    return max(ws, key=len) if ws else text.split()[0]


def build_timeline(story: dict, settings: dict | None = None, teaser: bool = False) -> dict:
    return Builder(story, settings, teaser).build()
