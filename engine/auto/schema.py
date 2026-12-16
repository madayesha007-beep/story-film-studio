"""story.json: the small format a writer (offline generator or AI) produces.

The timeline builder turns it into the engine's timeline, so a writer never has to know about anchors, frames
or sound design. `repair()` fixes the mistakes AI writers make most (synonyms, case, missing defaults) and
`validate()` reports what is still wrong with a path, so an AI can be asked to fix exactly that.
"""

from __future__ import annotations

import copy
import re

from .palettes import EMOTIONS, PALETTES, TONES, normalize_emotion

ACTS = ["hook", "setup", "escalation", "turn", "consequence", "payoff", "question"]
FORMATS = ["long_16x9", "vertical_9x16", "both"]
POVS = ["first_person", "third_person"]
LANGUAGES = ["en", "en-gb", "hi", "ur"]

# story scene -> (engine set, light, weather)
SCENES = {
    "city_night_rain": ("street", "night", "rain"),
    "empty_street": ("street", "cold", "fog"),
    "room_lamp": ("room", "warm", "none"),
    "kitchen_table": ("kitchen", "warm", "none"),
    "track_stadium": ("track", "night", "none"),
    "road": ("road", "night", "none"),
    "hospital": ("hospital", "hospital", "none"),
    "classroom": ("classroom", "neutral", "dust"),
    "office": ("office", "cold", "none"),
    "mountain_top": ("mountain", "sunrise", "rays"),
    "bridge": ("bridge", "night", "none"),
    "bedroom": ("bedroom", "night", "none"),
    "park": ("park", "neutral", "leaves"),
    "rooftop": ("rooftop", "night", "none"),
    "station": ("station", "cold", "none"),
    "cafe": ("cafe", "warm", "none"),
    "grave": ("grave", "cold", "fog"),
    "house": ("house", "night", "none"),
    "concept_space": ("void", "neutral", "fireflies"),
}
SCENE_SYNONYMS = {
    "street": "empty_street",
    "city": "city_night_rain",
    "rain": "city_night_rain",
    "room": "room_lamp",
    "living_room": "room_lamp",
    "home": "room_lamp",
    "kitchen": "kitchen_table",
    "track": "track_stadium",
    "stadium": "track_stadium",
    "race": "track_stadium",
    "highway": "road",
    "car": "road",
    "school": "classroom",
    "mountain": "mountain_top",
    "summit": "mountain_top",
    "river": "bridge",
    "bed": "bedroom",
    "garden": "park",
    "roof": "rooftop",
    "train": "station",
    "restaurant": "cafe",
    "cemetery": "grave",
    "graveyard": "grave",
    "porch": "house",
    "door": "house",
    "void": "concept_space",
    "mind": "concept_space",
    "dream": "concept_space",
    "black": "concept_space",
}

# story pose -> engine pose (standing variant, seated variant)
POSES = {
    "stand": ("stand", "sit"),
    "sad": ("sad", "sit_sad"),
    "walk": ("stand", "sit"),
    "run": ("stand", "stand"),
    "sit": ("sit_floor", "sit"),
    "kneel": ("kneel", "kneel"),
    "head_in_hands": ("head_hands", "sit_head_hands"),
    "cry": ("cry", "sit_cry"),
    "phone_to_ear": ("phone", "sit_phone"),
    "look_at_phone": ("read", "sit_read"),
    "hug": ("hug", "hug"),
    "hold_hands": ("hold_hand", "hold_hand"),
    "arms_up": ("celebrate", "celebrate"),
    "fall": ("lie", "lie"),
    "lie_in_bed": ("lie", "lie"),
    "point": ("point", "point"),
    "shrug": ("shrug", "shrug"),
    "look_back": ("stand", "sit"),
    "look_up": ("look_up", "sit_look_up"),
    "hold_chest": ("hold_chest", "hold_chest"),
    "reach": ("reach", "kneel_reach"),
    "angry": ("angry", "angry"),
    "arms_crossed": ("arms_crossed", "arms_crossed"),
    "pray": ("kneel_pray", "kneel_pray"),
    "type": ("stand", "sit_type"),
    "read": ("read", "sit_read"),
    "hunch": ("hunch", "sit_sad"),
    "wave": ("wave", "wave"),
    "hold_out": ("hold_out", "hold_out"),
}
POSE_SYNONYMS = {
    "head-in-hands": "head_in_hands",
    "headinhands": "head_in_hands",
    "phone": "phone_to_ear",
    "phone-to-ear": "phone_to_ear",
    "calling": "phone_to_ear",
    "texting": "look_at_phone",
    "hold-hands": "hold_hands",
    "arms-up": "arms_up",
    "celebrate": "arms_up",
    "lie": "lie_in_bed",
    "lying": "lie_in_bed",
    "lie-in-bed": "lie_in_bed",
    "look-back": "look_back",
    "sitting": "sit",
    "standing": "stand",
    "kneeling": "kneel",
    "crying": "cry",
    "running": "run",
    "walking": "walk",
    "falling": "fall",
}
MOVES = ["walk_in", "walk_out", "walk_left", "walk_right", "run", "enter", "exit", "fall", "turn"]

PROPS = {
    # story prop -> engine item, or a set feature / vehicle
    "phone": "phone",
    "letter": "letter",
    "photo": "photo",
    "ring": "ring",
    "flowers": "flowers",
    "gift": "gift",
    "teddy": "teddy",
    "cash": "cash",
    "bills": "bills",
    "suitcase": "suitcase",
    "bag": "bag",
    "candle": "candle",
    "cup": "cup",
    "keys": "keys",
    "umbrella": "umbrella",
    "ball": "ball",
    "medicine": "medicine",
    "trophy": "trophy",
    "medal": "medal",
    "book": "book",
    "shoes": "shoes",
    "pickup_truck": "@truck",
    "truck": "@truck",
    "car": "@car",
    "door": "@door",
    "clock": "@clock",
    "bed": "@bed",
    "chair": "@chair",
    "empty_chair": "@chair",
}
CAMERAS = ["push_in", "drift_left", "drift_right", "hold", "pull_back", "shake", "close", "rack_focus"]
CAMERA_SYNONYMS = {
    "zoom_in": "push_in",
    "push": "push_in",
    "drift": "drift_left",
    "pan_left": "drift_left",
    "pan_right": "drift_right",
    "static": "hold",
    "wide": "hold",
    "zoom_out": "pull_back",
    "pull_out": "pull_back",
    "closeup": "close",
    "close_up": "close",
    "focus": "rack_focus",
}
CARDS = {
    "phone": "phone screen: title, lines (messages/missed calls), optional count",
    "comments": "social post: handle, followers, lines (comments)",
    "scoreboard": "race positions: rows [[pos, name]], highlight row index",
    "thought": "thought bubble over the protagonist: words (2-4 short phrases)",
    "counter": "big number + label, counts up (e.g. 37 MISSED CALLS)",
    "clock": "big clock text (e.g. 2:47 AM)",
    "word": "one-word full-screen card (pattern interrupt)",
    "tag": "small stamp next to the protagonist (e.g. PASSED)",
}
SFX = [
    "rain",
    "phone_ring",
    "phone_vibrate",
    "notification",
    "tire_screech",
    "heartbeat",
    "whoosh",
    "clock_tick",
    "door_knock",
    "thunder",
    "crowd",
    "car_pass",
    "siren",
    "monitor_beep",
    "flatline",
    "sigh",
    "gasp",
    "sub_hit",
    "boom",
    "shimmer",
    "riser",
    "paper",
    "keys",
    "glass_break",
    "wind_gust",
    "bird",
    "typing",
    "church_bell",
    "train_horn",
    "sob",
]
ROLES = ["protagonist", "support", "concept"]
MARKERS = ["long_hair", "dress", "cap", "tie", "bun", "bow", "glasses", "beard", "cane"]
AGES = ["child", "adult", "old"]


def words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9ऀ-ॿ؀-ۿ'’-]+", text or "")


def story_words(story: dict) -> int:
    return sum(len(words(b.get("narration", ""))) for b in story.get("beats", []))


def _key(v) -> str:
    return re.sub(r"[\s\-]+", "_", str(v or "").strip().lower())


def _norm(v, allowed, synonyms, default):
    k = _key(v)
    if k in allowed:
        return k
    k2 = synonyms.get(k) or synonyms.get(k.replace("_", "-")) or synonyms.get(k.replace("_", ""))
    if k2:
        return k2
    for a in allowed:  # loose containment: "night_city_rain" -> city_night_rain
        parts = set(a.split("_"))
        if parts and parts <= set(k.split("_")):
            return a
    return default


def default_scene(emotion: str) -> str:
    return {
        "warmth": "room_lamp",
        "memory": "kitchen_table",
        "joy": "park",
        "triumph": "track_stadium",
        "pride": "track_stadium",
        "anger": "empty_street",
        "shame": "city_night_rain",
        "guilt": "room_lamp",
        "loneliness": "empty_street",
        "fear": "road",
        "mystery": "concept_space",
        "grief": "hospital",
        "hope": "mountain_top",
        "gratitude": "kitchen_table",
        "determination": "track_stadium",
        "calm": "room_lamp",
    }[normalize_emotion(emotion)]


def repair(story: dict) -> dict:
    """Normalise an AI-written story in place-safe fashion (returns a new dict)."""
    s = copy.deepcopy(story) if isinstance(story, dict) else {}
    s.setdefault("version", 1)
    s["tone"] = _norm(s.get("tone"), TONES, {}, "redemption")
    s["voice_pov"] = _norm(
        s.get("voice_pov") or s.get("pov"), POVS, {"first": "first_person", "third": "third_person"}, "first_person"
    )
    s["language"] = s.get("language") if s.get("language") in LANGUAGES else "en"
    s["format"] = _norm(s.get("format"), FORMATS, {"16x9": "long_16x9", "9x16": "vertical_9x16"}, "long_16x9")
    s["true_story"] = bool(s.get("true_story", False))
    chars = s.get("characters") or []
    if isinstance(chars, dict):
        chars = [dict(v, id=k) for k, v in chars.items()]
    fixed, seen = [], set()
    for i, c in enumerate(chars):
        if not isinstance(c, dict):
            continue
        cid = _key(c.get("id") or c.get("name") or f"c{i}") or f"c{i}"
        if cid in seen:
            continue
        seen.add(cid)
        role = _norm(c.get("role"), ROLES, {"main": "protagonist", "hero": "protagonist", "idea": "concept"}, "support")
        fixed.append(
            {
                "id": cid,
                "name": str(c.get("name") or cid).strip()[:24],
                "role": role,
                "label": (
                    str(c.get("label")).upper()[:14]
                    if c.get("label")
                    else (str(c.get("name")).upper()[:14] if role == "concept" else None)
                ),
                "palette": c.get("palette") if c.get("palette") in PALETTES else None,
                "markers": [m for m in c.get("markers", []) if m in MARKERS][:2],
                "age": c.get("age") if c.get("age") in AGES else "adult",
            }
        )
    if not any(c["role"] == "protagonist" for c in fixed):
        if fixed:
            fixed[0]["role"] = "protagonist"
        else:
            fixed.append(
                {"id": "me", "name": "I", "role": "protagonist", "label": None, "palette": None, "markers": [], "age": "adult"}
            )
    first = True
    for c in fixed:
        if c["role"] == "protagonist":
            if not first:
                c["role"] = "support"
            first = False
    s["characters"] = fixed
    ids = {c["id"] for c in fixed}
    prot = next(c["id"] for c in fixed if c["role"] == "protagonist")
    beats = []
    for i, b in enumerate(s.get("beats") or []):
        if not isinstance(b, dict):
            continue
        nb = dict(b)
        nb["id"] = i + 1
        nb["act"] = _norm(
            b.get("act"),
            ACTS,
            {"climax": "turn", "twist": "turn", "ending": "payoff", "resolution": "payoff", "cta": "question"},
            "setup",
        )
        nb["narration"] = re.sub(r"\s+", " ", str(b.get("narration") or b.get("text") or "")).strip()
        nb["emotion"] = normalize_emotion(b.get("emotion"))
        nb["scene"] = _norm(b.get("scene"), SCENES, SCENE_SYNONYMS, default_scene(nb["emotion"]))
        cs = []
        for c in b.get("characters") or [prot]:
            cid = _key(c.get("id") or c.get("name")) if isinstance(c, dict) else _key(c)
            if cid in ("i", "me", "narrator") and cid not in ids:
                cid = prot
            if cid in ids and cid not in cs:
                cs.append(cid)
        nb["characters"] = cs[:3] or [prot]
        poses = {}
        for k, v in (b.get("poses") or {}).items():
            k = prot if _key(k) in ("i", "me") and _key(k) not in ids else _key(k)
            if k in ids:
                poses[k] = _norm(v, POSES, POSE_SYNONYMS, "stand")
        nb["poses"] = poses
        moves = {}
        for k, v in (b.get("moves") or {}).items():
            k = prot if _key(k) in ("i", "me") and _key(k) not in ids else _key(k)
            mv = _key(v)
            if k in ids and mv in MOVES:
                moves[k] = mv
        nb["moves"] = moves
        nb["props"] = [p for p in (_key(x) for x in b.get("props") or []) if p in PROPS][:3]
        nb["camera"] = _norm(b.get("camera"), CAMERAS, CAMERA_SYNONYMS, "")
        nb["caption_accent"] = [str(x) for x in (b.get("caption_accent") or []) if str(x).strip()][:2]
        nb["sfx"] = [x for x in (_key(v) for v in b.get("sfx") or []) if x in SFX][:3]
        try:
            nb["music_intensity"] = max(0.0, min(1.0, float(b.get("music_intensity", 0.5))))
        except (TypeError, ValueError):
            nb["music_intensity"] = 0.5
        card = b.get("card")
        nb["card"] = card if isinstance(card, dict) and card.get("type") in CARDS else None
        nb["open_loop"] = str(b["open_loop"]).strip() if b.get("open_loop") else None
        if b.get("palette") in PALETTES:
            nb["palette"] = b["palette"]
        else:
            nb.pop("palette", None)
        if nb["narration"]:
            beats.append(nb)
    s["beats"] = beats
    q = s.get("question")
    if isinstance(q, str):
        q = {"text": q}
    q = q if isinstance(q, dict) else {}
    s["question"] = {"text": str(q.get("text") or "").strip(), "candidates": [str(x) for x in q.get("candidates", [])][:8]}
    s["titles"] = [str(t).strip()[:100] for t in (s.get("titles") or []) if str(t).strip()][:8]
    s["hooks"] = [str(t).strip() for t in (s.get("hooks") or []) if str(t).strip()][:5]
    an = s.get("anchor")
    if isinstance(an, str):
        an = {"text": an}
    s["anchor"] = {"text": str((an or {}).get("text") or "").strip(), "kind": (an or {}).get("kind") or "object"}
    s["cta"] = str(s.get("cta") or "Subscribe for the next story.").strip()
    s["title"] = str(s.get("title") or (s["titles"][0] if s["titles"] else "Untitled story")).strip()[:100]
    return s


def validate(story: dict) -> list[str]:
    """Problems that repair() cannot fix by itself, each with a JSON path."""
    e = []
    beats = story.get("beats") or []
    if len(beats) < 6:
        e.append("$.beats: need at least 6 beats (hook, setup, escalation, turn, consequence, payoff, question)")
    acts = [b["act"] for b in beats]
    if beats and acts[0] != "hook":
        e.append("$.beats[0].act: the first beat must be the hook")
    if beats and acts[-1] != "question":
        e.append(f"$.beats[{len(beats) - 1}].act: the last beat must be the final question")
    if "turn" not in acts:
        e.append("$.beats: one beat must have act 'turn' (the emotional pivot)")
    if "payoff" not in acts:
        e.append("$.beats: one beat must have act 'payoff' (pays off the hook)")
    for i, b in enumerate(beats):
        if not b.get("narration"):
            e.append(f"$.beats[{i}].narration: empty")
        if b.get("emotion") not in EMOTIONS:
            e.append(f"$.beats[{i}].emotion: use one of {sorted(EMOTIONS)}")
    q = story.get("question", {}).get("text", "")
    if not q.endswith("?"):
        e.append("$.question.text: the final question must end with '?'")
    if not story.get("anchor", {}).get("text"):
        e.append("$.anchor.text: name the number/object/contradiction planted in the hook (it must return in the payoff)")
    return e
