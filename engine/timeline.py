"""timeline.json -> validated, fully-timed production plan.

The plan holds everything the renderer and the audio mixer need, in absolute seconds:
segments (scenes and cards), actor/object/feature tracks, captions, voice clips,
sound-effect events, ambience beds and the music map. Picture and sound are derived
from the same tracks, so they cannot drift apart."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np

from . import catalog, rig, tts
from .common import GROUND, FilmError, parse_colors, stable_seed
from .scene import CAR_DUR, SceneRT, walk_dist
from .sets import LIGHT_NAMES, SET_NAMES, SETS, anchor_x

CHAPTER_CARD = 2.6
TIME_CARD = 1.9
TITLE_CARD = 3.4
QUESTION = 5.0
END_CARD = 4.0
BEAT_LEAD = 0.25
SENT_GAP = 0.34
LONG_GAP = 0.7
CAPTION_CHARS = 42

# --------------------------------------------------------------------------- validation


class _V:
    def __init__(self):
        self.errors, self.warnings = [], []

    def err(self, path, msg):
        self.errors.append(f"{path}: {msg}")

    def warn(self, path, msg):
        self.warnings.append(f"{path}: {msg}")


def _anchor_ok(setname, v):
    return isinstance(v, (int, float)) or (isinstance(v, str) and v in SETS[setname].anchors)


def validate(tl: dict) -> list[str]:
    """Return warnings; raise FilmError listing every error."""
    v = _V()
    if not isinstance(tl, dict):
        raise FilmError("timeline must be a JSON object")
    for k in ("title", "color", "cast", "chapters", "question"):
        if k not in tl:
            v.err("$", f"missing required key '{k}'")
    if v.errors:
        raise FilmError("\n".join(v.errors))
    try:
        parse_colors(tl["color"])
    except FilmError as e:
        v.err("$.color", str(e))
    lang = tl.get("language", "en")
    if lang not in tts.LANG_CODES:
        v.err("$.language", f"use one of {sorted(tts.LANG_CODES)}")
    q = tl["question"]
    if not isinstance(q, dict) or not q.get("text") or not q.get("key"):
        v.err("$.question", "needs 'text' and 'key' (the word shown in the selected colour)")
    elif q["key"].upper() not in q["text"].upper():
        v.err("$.question.key", f"'{q['key']}' does not appear in '{q['text']}'")
    cast = tl["cast"]
    if not isinstance(cast, dict) or not cast:
        v.err("$.cast", "must be an object of actor-id -> {...}")
        cast = {}
    prot = [k for k, c in cast.items() if isinstance(c, dict) and c.get("protagonist")]
    if len(prot) != 1:
        v.err("$.cast", f'exactly one actor needs "protagonist": true (found {len(prot)})')
    for aid, c in cast.items():
        p = f"$.cast.{aid}"
        if not re.fullmatch(r"[a-z][a-z0-9_]*", aid):
            v.err(p, "actor ids are lowercase letters/digits/underscore")
        for m in c.get("markers", []):
            if m not in catalog.MARKERS:
                v.err(p, f"unknown marker '{m}' (use {catalog.MARKERS})")
        if c.get("age", "adult") not in catalog.AGES:
            v.err(p, f"age must be one of {catalog.AGES}")
    chapters = tl["chapters"]
    if not isinstance(chapters, list) or not chapters:
        v.err("$.chapters", "needs at least one chapter")
        raise FilmError("\n".join(v.errors))
    scene_ids = set()
    for ci, ch in enumerate(chapters):
        cp = f"$.chapters[{ci}]"
        if not ch.get("title"):
            v.err(cp, "missing 'title'")
        if ch.get("mood", "heartbreak") not in catalog.MOODS:
            v.err(cp, f"mood must be one of {list(catalog.MOODS)}")
        scenes = ch.get("scenes") or []
        if not scenes:
            v.err(cp, "needs at least one scene")
        for si, sc in enumerate(scenes):
            sp = f"{cp}.scenes[{si}]"
            if sc.get("word_card") is not None:
                if not str(sc["word_card"]).strip():
                    v.err(sp, "word_card needs text")
                continue
            if sc.get("palette") is not None and _palette(sc["palette"]) is None:
                v.err(sp, "palette must be a palette name or {'glow': '#hex', 'bg': '#hex'}")
            sid = sc.get("id", f"c{ci}s{si}")
            if sid in scene_ids:
                v.err(sp, f"duplicate scene id '{sid}'")
            scene_ids.add(sid)
            st = sc.get("set")
            if st not in SETS:
                v.err(sp, f"set must be one of {SET_NAMES}")
                continue
            if sc.get("light", "neutral") not in LIGHT_NAMES:
                v.err(sp, f"light must be one of {LIGHT_NAMES}")
            if sc.get("weather", "none") not in catalog.WEATHERS:
                v.err(sp, f"weather must be one of {catalog.WEATHERS}")
            if sc.get("camera", "wide") not in catalog.CAMERAS:
                v.err(sp, f"camera must be one of {list(catalog.CAMERAS)}")
            actors = sc.get("actors", {})
            for aid, a in actors.items():
                ap = f"{sp}.actors.{aid}"
                if aid not in cast:
                    v.err(ap, "not in cast")
                if not _anchor_ok(st, a.get("at", "center")):
                    v.err(ap, f"unknown anchor '{a.get('at')}' for set {st}: {sorted(SETS[st].anchors)}")
                if a.get("pose", "stand") not in rig.POSES:
                    v.err(ap, f"unknown pose '{a.get('pose')}'")
                if a.get("face", "right") not in ("left", "right"):
                    v.err(ap, "face must be left or right")
                if a.get("on") and a["on"] not in SETS[st].anchors:
                    v.err(ap, f"'on' must be an anchor with a floor (e.g. bed): {sorted(SETS[st].anchors)}")
                if a.get("hold") and a["hold"] not in _item_types():
                    v.err(ap, f"unknown item '{a['hold']}'")
            foc = sc.get("focus")
            if foc is not None and foc not in actors and not _anchor_ok(st, foc):
                v.err(sp, f"focus '{foc}' is not an actor in this scene or an anchor")
            objs = sc.get("objects", [])
            oids = set()
            for oi, o in enumerate(objs):
                op = f"{sp}.objects[{oi}]"
                if o.get("type") not in _item_types():
                    v.err(op, f"type must be one of {_item_types()}")
                if not o.get("id"):
                    v.err(op, "needs an 'id'")
                oids.add(o.get("id"))
                if not _anchor_ok(st, o.get("at", "center")):
                    v.err(op, f"unknown anchor '{o.get('at')}'")
                if o.get("on", "ground") not in SETS[st].surfaces:
                    v.err(op, f"'on' must be one of {sorted(SETS[st].surfaces)}")
            beats = sc.get("beats") or []
            if not beats:
                v.err(sp, "needs at least one beat")
            for bi, b in enumerate(beats):
                bp = f"{sp}.beats[{bi}]"
                if not (b.get("say") or b.get("line") or b.get("hold")):
                    v.err(bp, "a beat needs 'say', 'line' or 'hold'")
                ln = b.get("line")
                if ln:
                    if ln.get("via"):
                        if ln["via"] not in ("phone", "voiceover"):
                            v.err(bp + ".line", "via must be 'phone' or 'voiceover'")
                        if ln.get("actor") not in cast:
                            v.err(bp + ".line", "actor must be in the cast")
                    elif ln.get("actor") not in actors:
                        v.err(bp + ".line", 'actor must be in this scene (or use "via": "phone"/"voiceover")')
                    if not ln.get("via") and len((ln.get("text") or "").split()) > 9:
                        v.warn(bp + ".line", "keep on-screen lines to 6-8 words")
                for ai, act in enumerate(b.get("do", [])):
                    _validate_action(v, f"{bp}.do[{ai}]", act, st, actors, oids)
                for xi, s in enumerate(b.get("sfx", [])):
                    name = s if isinstance(s, str) else s.get("name")
                    if name not in catalog.SFX:
                        v.err(f"{bp}.sfx[{xi}]", f"unknown sfx '{name}'. Use one of {sorted(catalog.SFX)}")
                if "glow" in b and not (0 <= float(b["glow"]) <= 1):
                    v.err(bp, "glow must be 0..1")
                if b.get("music") not in (None, "cut", "swell"):
                    v.err(bp, "music must be 'cut' or 'swell'")
                cam = b.get("camera")
                if cam and cam.get("focus") is not None and cam["focus"] not in actors and not _anchor_ok(st, cam["focus"]):
                    v.err(bp + ".camera", "focus must be an actor in this scene or an anchor")
    if v.errors:
        raise FilmError("timeline has errors:\n  - " + "\n  - ".join(v.errors))
    return v.warnings


def _item_types():
    from .draw import ITEM_TYPES

    return ITEM_TYPES


def _validate_action(v, p, act, st, actors, oids):
    if "actor" in act:
        if act["actor"] not in actors:
            v.err(p, f"actor '{act['actor']}' is not in this scene's actors")
        d = act.get("do")
        if d not in catalog.ACTOR_ACTIONS:
            v.err(p, f"actor action must be one of {catalog.ACTOR_ACTIONS}")
        elif d == "walk":
            if not _anchor_ok(st, act.get("to")):
                v.err(p, f"walk 'to' must be an anchor of {st} or a number: {sorted(SETS[st].anchors)}")
            if act.get("speed", "normal") not in catalog.GAITS:
                v.err(p, f"speed must be one of {catalog.GAITS}")
        elif d == "pose":
            if act.get("pose") not in rig.POSES:
                v.err(p, f"unknown pose '{act.get('pose')}'. Poses: {rig.POSE_NAMES}")
            if act.get("on") and act["on"] not in SETS[st].anchors:
                v.err(p, "'on' must be an anchor name")
        elif d == "turn" and act.get("face") not in ("left", "right"):
            v.err(p, "turn needs face: left|right")
        elif d == "hold" and act.get("item") not in _item_types():
            v.err(p, f"hold needs a valid item: {_item_types()}")
        elif d == "give" and act.get("to") not in actors:
            v.err(p, "give needs 'to': an actor in this scene")
    elif "object" in act:
        if act["object"] not in oids:
            v.err(p, f"object '{act['object']}' is not declared in this scene's objects")
        if act.get("do") not in catalog.OBJECT_ACTIONS:
            v.err(p, f"object action must be one of {catalog.OBJECT_ACTIONS}")
    elif "set" in act:
        feat = act["set"]
        if feat not in catalog.SET_ACTIONS:
            v.err(p, f"set feature must be one of {list(catalog.SET_ACTIONS)}")
        elif st not in catalog.SET_FEATURE_OF[feat]:
            v.err(p, f"'{feat}' only exists in sets {catalog.SET_FEATURE_OF[feat]}")
        elif act.get("do") not in catalog.SET_ACTIONS[feat]:
            v.err(p, f"{feat} action must be one of {catalog.SET_ACTIONS[feat]}")
    elif "fx" in act:
        if act["fx"] not in catalog.FX_ACTIONS:
            v.err(p, f"fx must be one of {catalog.FX_ACTIONS}")
    else:
        v.err(p, "an action needs one of: actor, object, set, fx")


def _palette(v):
    """Palette name (engine.auto.palettes) or {"glow": "#hex", "bg": "#hex"} -> {"glow": rgb, "bg": rgb, "name"}."""
    from .auto.palettes import PALETTES, hex_rgb

    try:
        if isinstance(v, str) and v in PALETTES:
            d = PALETTES[v]
            return {"name": v, "glow": list(hex_rgb(d["glow"])), "bg": list(hex_rgb(d["bg"]))}
        if isinstance(v, dict) and v.get("glow"):
            return {
                "name": v.get("name", "custom"),
                "glow": list(parse_colors(v["glow"])[0]),
                "bg": list(parse_colors(v.get("bg", "#07090F"))[0]),
            }
    except Exception:
        return None
    return None


def _color(v):
    if v is None:
        return None
    p = _palette(v)
    if p:
        return p["glow"]
    try:
        return list(parse_colors(v)[0])
    except Exception:
        return None


def _place_captions(captions, chunks, start, dur, words_rel, accent=None):
    """Time caption chunks inside one voiced sentence: by word timestamps when known, else by characters."""
    accent = [a for a in (accent or []) if a]
    n_words = [len(" ".join(c).split()) for c in chunks]
    if words_rel and sum(n_words) == len(words_rel):
        i = 0
        bounds = []
        for k in n_words:
            bounds.append((words_rel[i][1], words_rel[i + k - 1][2]))
            i += k
        for j, (c, (a, _b)) in enumerate(zip(chunks, bounds)):
            t0 = start + max(0.0, a - 0.04)  # appear with the first word (40 ms early reads as in sync)
            t1 = start + (bounds[j + 1][0] if j + 1 < len(bounds) else dur)
            captions.append({"t0": round(t0, 3), "t1": round(t1, 3), "lines": c, "accent": accent})
        return
    total_chars = sum(len(" ".join(c)) for c in chunks) or 1
    ct = start
    for c in chunks:
        cd = dur * len(" ".join(c)) / total_chars
        captions.append({"t0": round(ct, 3), "t1": round(ct + cd, 3), "lines": c, "accent": accent})
        ct += cd


def phrase_chunks(sentence, max_words=4):
    """Shorts captions: one short phrase at a time (break at commas, else every ~4 words)."""
    out = []
    for part in re.split(r"(?<=[,;:—])\s+", sentence.strip()):
        ws = part.split()
        while len(ws) > max_words + 1:
            out.append(ws[:max_words])
            ws = ws[max_words:]
        if ws:
            out.append(ws)
    return [[" ".join(c)] for c in out]


# --------------------------------------------------------------------------- text helpers
def split_sentences(text):
    text = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?<=[.!?…।۔])\s+", text)
    return [p for p in parts if p.strip()]


def _balanced_two(words):
    """Best split of words into two lines (minimise the longer line)."""
    best, cut = None, 1
    for i in range(1, len(words)):
        m = max(len(" ".join(words[:i])), len(" ".join(words[i:])))
        if best is None or m < best:
            best, cut = m, i
    return [" ".join(words[:cut]), " ".join(words[cut:])]


def caption_chunks(sentence, max_chars=CAPTION_CHARS):
    """Split one sentence into caption chunks of at most 2 balanced lines x max_chars."""
    words = sentence.split()
    if len(sentence) <= max_chars:
        return [[sentence]]
    # group words into chunks of <= 2*max_chars, then balance each chunk over two lines
    chunks, cur = [], []
    for w in words:
        trial = " ".join(cur + [w])
        if len(trial) <= max_chars * 2 - 4 or not cur:
            cur.append(w)
        else:
            chunks.append(cur)
            cur = [w]
    if cur:
        chunks.append(cur)
    if len(chunks) >= 2 and len(" ".join(chunks[-1])) < 16:
        chunks[-2] = chunks[-2] + chunks[-1]
        chunks.pop()
    out = []
    for c in chunks:
        txt = " ".join(c)
        out.append([txt] if len(txt) <= max_chars or len(c) < 2 else _balanced_two(c))
    return out


def _gap_after(sentence):
    s = sentence.rstrip()
    return LONG_GAP if s.endswith(("...", "…", "—", "-")) else SENT_GAP


# --------------------------------------------------------------------------- compile
def compile_plan(tl: dict, project: Path, log=print) -> dict:
    warnings = validate(tl)
    for w in warnings:
        log(f"  warning {w}")
    lang = tl.get("language", "en")
    colors = parse_colors(tl["color"])
    color = colors[0]
    narrator = tl.get("narrator", {})
    n_voice = narrator.get("voice", tts.DEFAULT_VOICES.get(lang, "am_michael"))
    n_speed = float(narrator.get("speed", 0.92))
    cache = project / "build" / "tts"
    cast = tl["cast"]
    protagonist = next(k for k, c in cast.items() if c.get("protagonist"))

    q_secs = float(tl.get("question_seconds", QUESTION))
    end_secs = float(tl.get("end_seconds", END_CARD))
    cap_style = tl.get("captions", {}) or {}
    voice_clips, captions, events, segments = [], [], [], []
    music_map, music_marks, ambience, chapter_marks = [], [], [], []
    clips_audio = {}

    provider = tl.get("_voice_provider")  # engine.auto.voice provider chain (optional)

    def add_clip(text, voice, speed, t, kind, actor=None, pan=0.0):
        if provider is not None:
            x, words_t = provider.synth(text, voice, speed, lang, cache)
        else:
            x = tts.synth(text, voice, speed, lang, cache)
            words_t = None
        cid = f"v{len(voice_clips):04d}"
        clips_audio[cid] = x
        dur = len(x) / 48000.0
        voice_clips.append(
            {
                "id": cid,
                "t": round(t, 4),
                "dur": round(dur, 4),
                "kind": kind,
                "actor": actor,
                "pan": pan,
                "text": text,
                "voice": voice,
                "speed": speed,
            }
        )
        if words_t:
            voice_clips[-1]["words"] = [[w, round(t + a, 3), round(t + b, 3)] for w, a, b in words_t]
        add_clip.last = words_t
        return dur

    def ev(t, name, gain=0.0, pan=0.0, env="room", **params):
        events.append({"t": round(float(t), 4), "name": name, "gain": gain, "pan": round(float(pan), 3), "env": env, "p": params})

    # count spoken text for progress
    total_sent = sum(
        len(split_sentences(b.get("say", "")))
        + (
            len(split_sentences(b["line"]["text"]))
            if b.get("line", {}).get("via")
            else 1
            if b.get("line", {}).get("speak")
            else 0
        )
        for ch in tl["chapters"]
        for sc in ch["scenes"]
        for b in sc.get("beats", [])
    )
    done = [0]

    t = 0.0
    chap_no = 0
    glow_now = float(tl.get("glow_start", 0.7))
    for ci, ch in enumerate(tl["chapters"]):
        mood = ch.get("mood", "heartbreak")
        ch_start = t
        if ch.get("time_jump"):
            segments.append({"kind": "card", "type": "time", "t0": t, "t1": t + TIME_CARD, "text": ch["time_jump"]})
            ev(t + 0.55, "swell", -3, env="none", align="end")
            t += TIME_CARD
        if not ch.get("cold_open") and ch.get("card", True):
            chap_no += 1
            segments.append(
                {"kind": "card", "type": "chapter", "t0": t, "t1": t + CHAPTER_CARD, "number": chap_no, "text": ch["title"]}
            )
            ev(t + 0.02, "whoosh", -4, env="none")
            ev(t + 0.42, "boom", -5, env="none")
            t += CHAPTER_CARD
        chapter_marks.append(
            {
                "t": ch_start,
                "title": ch["title"].title() if not ch.get("cold_open") else "Intro",
                "chapter": None if ch.get("cold_open") else chap_no,
            }
        )
        for si, sc in enumerate(ch["scenes"]):
            if sc.get("word_card") is not None:
                dur = float(sc.get("dur", 1.1))
                segments.append(
                    {
                        "kind": "card",
                        "type": "word",
                        "t0": t,
                        "t1": t + dur,
                        "text": str(sc["word_card"]),
                        "color": _color(sc.get("palette")) or None,
                    }
                )
                ev(t + 0.02, "whoosh", -6, env="none")
                ev(t + 0.12, "sub_hit", -9, env="none")
                t += dur
                continue
            seg, t, glow_now = _compile_scene(
                tl,
                sc,
                ci,
                si,
                t,
                glow_now,
                protagonist,
                cast,
                lang,
                n_voice,
                n_speed,
                add_clip,
                captions,
                ev,
                music_marks,
                log,
                done,
                total_sent,
            )
            segments.append(seg)
            ambience.append(
                {"t0": seg["t0"], "t1": seg["t1"], "set": seg["set"], "light": seg["light"], "weather": seg["weather"]}
            )
        if ch.get("title_card"):
            segments.append({"kind": "card", "type": "title", "t0": t, "t1": t + TITLE_CARD, "text": tl["title"]})
            ev(t + 0.05, "whoosh", -6, env="none")
            ev(t + 0.5, "boom", -3, env="none")
            t += TITLE_CARD
        music_map.append({"t0": ch_start, "t1": t, "mood": mood, "chapter": ci})
    q = tl["question"]
    segments.append({"kind": "card", "type": "question", "t0": t, "t1": t + q_secs, "text": q["text"], "key": q["key"]})
    ev(t + 0.25, "boom", -8, env="none")
    music_map.append(
        {
            "t0": t,
            "t1": t + q_secs + end_secs,
            "mood": tl["chapters"][-1].get("outro_mood", tl["chapters"][-1].get("mood", "hope")),
            "chapter": "outro",
        }
    )
    t += q_secs
    segments.append({"kind": "card", "type": "end", "t0": t, "t1": t + end_secs})
    t += end_secs
    total = t

    plan = {
        "version": 1,
        "title": tl["title"],
        "language": lang,
        "color": list(color),
        "color2": list(colors[1]) if len(colors) > 1 else None,
        "color_name": tl["color"],
        "duration": round(total, 3),
        "target_minutes": tl.get("target_minutes"),
        "ending": tl.get("ending"),
        "protagonist": protagonist,
        "segments": segments,
        "captions": captions,
        "voice_clips": voice_clips,
        "events": sorted(events, key=lambda e: e["t"]),
        "music": music_map,
        "music_marks": music_marks,
        "ambience": ambience,
        "chapters": chapter_marks,
        "question": q,
        "thumbnail": tl.get("thumbnail"),
        "thumbnails": tl.get("thumbnails"),
        "youtube": tl.get("youtube", {}),
        "safety_card": bool(tl.get("safety_card", False)),
        "end_text": tl.get("end_text"),
        "end_sub": tl.get("end_sub"),
        "channel": tl.get("channel"),
        "xfade": float(tl.get("xfade", 0.7)),
        "captions_style": {"position": cap_style.get("position", "bottom"), "mode": cap_style.get("mode", "sentence")},
        "mix": tl.get("mix") or {},
        "grade": bool(tl.get("grade", False)),
    }
    return plan, clips_audio


def _resolve_floor(setname, on):
    if not on:
        return GROUND
    an = SETS[setname].anchors.get(on, {})
    return float(an.get("floor", GROUND))


def _compile_scene(
    tl,
    sc,
    ci,
    si,
    t,
    glow_now,
    protagonist,
    cast,
    lang,
    n_voice,
    n_speed,
    add_clip,
    captions,
    ev,
    music_marks,
    log,
    done,
    total_sent,
):
    st = sc["set"]
    sd = SETS[st]
    sid = sc.get("id", f"c{ci}s{si}")
    t0 = t
    actors = {}
    for aid, a in sc.get("actors", {}).items():
        c = cast[aid]
        age = a.get("age", c.get("age", "adult"))
        markers = list(c.get("markers", []))
        if age == "old" and "cane" not in markers and c.get("cane", True):
            markers.append("cane")
        actors[aid] = {
            "label": c.get("label"),
            "glow_color": _color(c.get("glow")),
            "x": anchor_x(st, a.get("at", "center")),
            "pose": a.get("pose", "stand"),
            "face": -1.0 if a.get("face", "right") == "left" else 1.0,
            "opacity": float(a.get("opacity", 1.0)),
            "hold": a.get("hold"),
            "markers": markers,
            "scale": {"child": 0.68, "adult": 1.0, "old": 0.96}[age],
            "age": age,
            "protagonist": aid == protagonist,
            "surface": _resolve_floor(st, a.get("on")),
            "walks": [],
            "poses": [],
            "turns": [],
            "fades": [],
            "holds": [],
            "surfaces": [],
            "knocks": [],
            "phase": (stable_seed(aid) % 1000) / 1000 * 2 * math.pi,
        }
    objects = {}
    for o in sc.get("objects", []):
        on = o.get("on", "ground")
        objects[o["id"]] = {
            "type": o["type"],
            "x": anchor_x(st, o.get("at", "center")) + float(o.get("dx", 0)),
            "y": float(sd.surfaces[on]),
            "visible": bool(o.get("visible", True)),
            "events": [],
        }
    scd = {
        "id": sid,
        "set": st,
        "light": sc.get("light", "neutral"),
        "weather": sc.get("weather", "none"),
        "t0": t0,
        "t1": None,
        "transition": sc.get("transition", "fade"),
        "actors": actors,
        "objects": objects,
        "transfers": [],
        "drops": [],
        "door": [],
        "monitor": [],
        "cars": [],
        "trains": [],
        "shakes": [],
        "flashes": [],
        "lines": [],
        "glow_kf": [],
        "camera_kf": [],
        "chapter": ci,
        "palette": _palette(sc.get("palette")) if sc.get("palette") is not None else None,
        "cards": [],
        "rack": None,
    }
    g0 = float(sc.get("glow", glow_now))
    scd["glow_kf"].append([t0, g0])
    glow_now = g0

    actions = []  # (abs_t, seq, act)
    seq = 0
    pan_of = lambda aid: max(-1.0, min(1.0, (actors[aid]["x"] - 960) / 960)) * 0.6 if aid in actors else 0.0
    beat_marks = []
    for _bi, b in enumerate(sc["beats"]):
        tb = t
        cur = tb + float(b.get("lead", tl.get("lead", BEAT_LEAD)))
        gscale = float(b.get("gap_scale", tl.get("gap_scale", 1.0)))
        say = b.get("say", "")
        if say:
            for sent in split_sentences(say):
                dur = add_clip(sent, n_voice, round(n_speed * float(b.get("speed_scale", 1.0)), 3), cur, "narration")
                done[0] += 1
                if done[0] % 10 == 0 or done[0] == total_sent:
                    log(f"  narration {done[0]}/{total_sent}")
                mode = (tl.get("captions") or {}).get("mode", "sentence")
                chunks = phrase_chunks(sent) if mode == "phrase" else caption_chunks(sent)
                _place_captions(captions, chunks, cur, dur, getattr(add_clip, "last", None), b.get("accent"))
                cur += dur + _gap_after(sent) * gscale
            cur -= _gap_after(split_sentences(say)[-1]) * gscale
        ln = b.get("line")
        if ln and ln.get("via"):
            aid = ln["actor"]
            c = cast[aid]
            voice = c.get("voice") or (
                "af_heart" if set(c.get("markers", [])) & {"long_hair", "dress", "bun", "bow"} else "am_adam"
            )
            cur += 0.2 if say else 0.0
            sents = split_sentences(ln["text"])
            for si_, sent in enumerate(sents):
                dur = add_clip(sent, voice, float(c.get("speed", 0.95)), cur, ln["via"], actor=aid)
                done[0] += 1
                shown = ("\u201c" if si_ == 0 else "") + sent + ("\u201d" if si_ == len(sents) - 1 else "")
                chunks = caption_chunks(shown)
                total_chars = sum(len(" ".join(cc)) for cc in chunks) or 1
                ct = cur
                for cc in chunks:
                    cd = dur * len(" ".join(cc)) / total_chars
                    captions.append({"t0": round(ct, 3), "t1": round(ct + cd, 3), "lines": cc, "quote": True})
                    ct += cd
                cur += dur + _gap_after(sent)
            cur -= SENT_GAP
            ln = None
        if ln:
            aid = ln["actor"]
            if ln.get("speak"):
                c = cast[aid]
                voice = c.get("voice") or (
                    "af_heart" if set(c.get("markers", [])) & {"long_hair", "dress", "bun", "bow"} else "am_adam"
                )
                if lang == "hi" and not c.get("voice"):
                    voice = "hf_alpha" if voice.startswith("af") else "hm_psi"
                cur += 0.2 if say else 0.0
                dur = add_clip(ln["text"], voice, float(c.get("speed", 0.95)), cur, "line", actor=aid, pan=pan_of(aid))
                done[0] += 1
                scd["lines"].append([round(cur - 0.15, 3), round(cur + dur + 0.45, 3), aid, ln["text"]])
                cur += dur
            else:
                pass  # placed after beat end is known
        end = cur + float(b.get("pause", tl.get("pause", 0.5)))
        if b.get("hold"):
            end = max(end, tb + float(b["hold"]))
        if ln and not ln.get("speak"):
            scd["lines"].append([round(tb + 0.2, 3), round(end - 0.1, 3), ln["actor"], ln["text"]])
        beat_marks.append((tb, end))
        for act in b.get("do", []):
            actions.append((tb + float(act.get("at", 0.0)), seq, act))
            seq += 1
        for s in b.get("sfx", []):
            s = {"name": s} if isinstance(s, str) else s
            pan = pan_of(s["actor"]) if s.get("actor") in actors else 0.0
            extra = {k: v for k, v in s.items() if k not in ("name", "at", "actor", "gain")}
            ev(tb + float(s.get("at", 0.0)), s["name"], float(s.get("gain", 0.0)), pan, _env(st), **extra)
        if "glow" in b:
            gv = float(b["glow"])
            scd["glow_kf"].append([tb, glow_now])
            scd["glow_kf"].append([tb + float(b.get("glow_time", 2.0)), gv])
            glow_now = gv
        if b.get("music"):
            music_marks.append({"t": tb + float(b.get("music_at", 0.0)), "kind": b["music"]})
        if b.get("camera"):
            scd.setdefault("_cam_overrides", []).append((tb, b["camera"], end))
        if isinstance(b.get("card"), dict):
            scd["cards"].append([round(tb + 0.15, 3), round(end, 3), b["card"]])
        t = end
    scd["t1"] = t
    scd["glow_kf"].sort(key=lambda k: k[0])

    _build_camera(scd, sc, t0, t)
    _apply_actions(scd, sorted(actions, key=lambda a: (a[0], a[1])), st)
    rt = SceneRT(scd)
    _blocking_warnings(scd, rt, st, log)
    _derive_events(scd, rt, ev, st)
    scd.pop("_cam_overrides", None)
    seg = {"kind": "scene", "t0": t0, "t1": t, "set": st, "light": scd["light"], "weather": scd["weather"], "scene": scd}
    return seg, t, glow_now


def _env(setname):
    if setname in ("hospital", "station"):
        return "hall"
    return "outdoor" if SETS[setname].exterior else "room"


def _build_camera(scd, sc, t0, t1):
    preset = sc.get("camera", "wide")
    focus = sc.get("focus")
    if isinstance(focus, str) and focus not in scd["actors"]:
        focus = anchor_x(scd["set"], focus)
    kf = []
    if preset == "wide":
        kf = [[t0, 1.0, focus, 0.0, 0.0], [t1, 1.0, focus, 0.0, 0.0]]
    elif preset == "push_in":
        kf = [[t0, 1.0, focus, 0.0, 0.0], [t1, 1.16, focus, 0.6, 0.0]]
    elif preset == "slow_push":
        kf = [[t0, 1.0, focus, 0.0, 0.0], [t1, 1.08, focus, 0.45, 0.0]]
    elif preset == "close":
        kf = [[t0, 1.22, focus, 0.75, 0.0], [t1, 1.24, focus, 0.75, 0.0]]
    elif preset == "pull_out":
        kf = [[t0, 1.22, focus, 0.75, 0.0], [t1, 1.0, focus, 0.0, 0.0]]
    elif preset == "pan_left":
        kf = [[t0, 1.1, None, 0.0, 170.0], [t1, 1.1, None, 0.0, -170.0]]
    elif preset == "pan_right":
        kf = [[t0, 1.1, None, 0.0, -170.0], [t1, 1.1, None, 0.0, 170.0]]
    elif preset == "drift":
        kf = [[t0, 1.05, focus, 0.2, -50.0], [t1, 1.06, focus, 0.2, 50.0]]
    elif preset == "drift_right":
        kf = [[t0, 1.06, focus, 0.2, 50.0], [t1, 1.05, focus, 0.2, -50.0]]
    elif preset == "hold":
        kf = [[t0, 1.06, focus, 0.35, 0.0], [t1, 1.07, focus, 0.35, 0.0]]
    elif preset == "rack_focus":
        kf = [[t0, 1.1, focus, 0.5, 0.0], [t1, 1.12, focus, 0.5, 0.0]]
        scd["rack"] = [t0, 1.2]
    if sc.get("cut_every"):  # Shorts: hard cuts between framings every <= cut_every seconds
        step = float(sc["cut_every"])
        frames = [(1.0, focus, 0.0, 0.0), (1.2, focus, 0.75, 0.0), (1.1, focus, 0.5, -60.0), (1.24, focus, 0.8, 40.0)]
        kf, tt, k = [], t0, 0
        while tt < t1:
            z, f, w, dx = frames[k % len(frames)]
            if kf:
                kf.append([tt - 0.001] + kf[-1][1:])
            kf.append([tt, z, f, w, dx])
            tt += step
            k += 1
        kf.append([t1] + kf[-1][1:])
    for tb, cam, tend in scd.get("_cam_overrides", []):
        rt = SceneRT({**scd, "camera_kf": kf})
        z, cx, _ = rt.camera(tb)
        foc = cam.get("focus", focus)
        if isinstance(foc, str) and foc not in scd["actors"]:
            foc = anchor_x(scd["set"], foc)
        zoom = float(cam.get("zoom", 1.18))
        w = float(cam.get("weight", 0.7 if foc is not None else 0.0))
        dur = float(cam.get("time", max(1.2, min(3.0, tend - tb))))
        kf = [k for k in kf if k[0] < tb]
        kf.append([tb, z, None, 0.0, cx - 960.0])
        kf.append([tb + dur, zoom, foc, w, 0.0])
        kf.append([max(t1, tb + dur + 0.01), zoom, foc, w, 0.0])
    kf.sort(key=lambda k: k[0])
    scd["camera_kf"] = kf


def _apply_actions(scd, actions, st):
    A = scd["actors"]
    state = {aid: {"pose": a["pose"], "face": a["face"], "op": a["opacity"], "hold": a["hold"]} for aid, a in A.items()}
    rt = SceneRT(scd)
    for t, _, act in actions:
        if "actor" in act:
            aid = act["actor"]
            a, s = A[aid], state[aid]
            d = act["do"]
            if d == "walk":
                tx = anchor_x(st, act["to"])
                start = t
                cur_pose = s["pose"]
                if set(rig.POSES[cur_pose]["tags"]) & {"sit", "kneel", "floor", "lie"}:
                    a["poses"].append([t, 0.8, cur_pose, "stand"])
                    s["pose"] = "stand"
                    if a["surfaces"] or a["surface"] != GROUND:
                        a["surfaces"].append([t + 0.4, GROUND])
                    start = t + 0.8
                x0 = rt.actor_x(a, start)
                if abs(tx - x0) < 1:
                    continue
                dirn = 1.0 if tx > x0 else -1.0
                if s["face"] != dirn:
                    a["turns"].append([start, s["face"], dirn])
                    s["face"] = dirn
                    start += 0.12
                gait = act.get("speed", "slow" if a["age"] == "old" else "normal")
                speed = rig.GAITS[gait][0] * (0.75 if a["age"] == "old" else 1.0) * (0.8 if a["age"] == "child" else 1.0)
                T = abs(tx - x0) / speed + 0.35
                a["walks"].append([start, start + T, x0, tx, gait])
                a["walks"].sort(key=lambda w: w[0])
            elif d == "pose":
                dur = float(act.get("dur", 0.8))
                a["poses"].append([t, dur, s["pose"], act["pose"]])
                s["pose"] = act["pose"]
                if "on" in act:
                    a["surfaces"].append([t, _resolve_floor(st, act["on"])])
                elif rig.POSES[act["pose"]]["tags"] & {"lie"} and False:
                    pass
            elif d == "turn":
                f = -1.0 if act["face"] == "left" else 1.0
                if f != s["face"]:
                    a["turns"].append([t, s["face"], f])
                    s["face"] = f
            elif d in ("enter", "exit"):
                target = 1.0 if d == "enter" else 0.0
                a["fades"].append([t, float(act.get("dur", 1.0)), s["op"], target])
                s["op"] = target
            elif d == "hold":
                a["holds"].append([t, act["item"]])
                s["hold"] = act["item"]
            elif d == "drop":
                if s["hold"]:
                    a["holds"].append([t, None])
                    scd["_pending_drops"] = scd.get("_pending_drops", []) + [(t, s["hold"], aid, False)]
                    s["hold"] = None
            elif d == "put":
                if s["hold"]:
                    a["holds"].append([t, None])
                    scd["_pending_drops"] = scd.get("_pending_drops", []) + [(t, s["hold"], aid, True)]
                    s["hold"] = None
            elif d == "give":
                to = act["to"]
                item = act.get("item") or s["hold"]
                if item:
                    a["holds"].append([t, None])
                    A[to]["holds"].append([t + 0.6, item])
                    A[to]["holds"].sort(key=lambda h: h[0])
                    state[to]["hold"] = item
                    scd["transfers"].append([t, t + 0.6, item, aid, to])
                    s["hold"] = None
            elif d == "knock":
                ks = [t + 0.35, t + 0.68, t + 1.01]
                a["knocks"].extend(ks)
                prev = s["pose"]
                a["poses"].append([t, 0.3, prev, "knock"])
                a["poses"].append([t + 1.35, 0.4, "knock", prev])
        elif "object" in act:
            o = scd["objects"][act["object"]]
            d = act["do"]
            dur = float(act.get("dur", {"show": 0.8, "hide": 0.8, "drop": 0.6, "ring": 4.0, "vibrate": 3.0, "notify": 1.4}[d]))
            o["events"].append([t, d, dur])
        elif "set" in act:
            feat, d = act["set"], act["do"]
            if feat == "door":
                scd["door"].append([t, d])
            elif feat == "monitor":
                bpm = float(act.get("bpm", 72 if d == "beat" else 44))
                scd["monitor"].append([t, d, bpm])
            elif feat == "car":
                scd["cars"].append([t, act.get("dir", "right"), act.get("kind", "car")])
            elif feat == "train":
                scd["trains"].append([t, d])
        elif "fx" in act:
            if act["fx"] == "lightning":
                scd["flashes"].append([t, None, "lightning"])
            elif act["fx"] == "shake":
                scd["shakes"].append([t, float(act.get("amp", 1.0))])
            elif act["fx"] == "flash":
                scd["flashes"].append([t, _color(act.get("color")), "flash"])
    for a in A.values():
        for k in ("poses", "turns", "fades", "holds", "surfaces"):
            a[k].sort(key=lambda e: e[0])
        a["knocks"].sort()
    for o in scd["objects"].values():
        o["events"].sort(key=lambda e: e[0])
    rt = SceneRT(scd)
    for t, item, aid, put in scd.pop("_pending_drops", []):
        pts, _, _ = rt.actor_pts(aid, t)
        x, y = pts["haF"]
        if put:
            scd["drops"].append([t, item, x, GROUND, GROUND, t, True])
            continue
        tl = t + math.sqrt(max(0.0, GROUND - y) / 1300.0)
        scd["drops"].append([t, item, x, y, GROUND, tl, False])


# --------------------------------------------------------------------------- automatic sound events
ITEM_SOUND = {
    "letter": "paper",
    "photo": "paper",
    "bills": "paper",
    "cash": "cash",
    "flowers": "paper_soft",
    "ring": "ring_tink",
    "keys": "keys",
    "phone": "phone_handle",
    "gift": "paper_soft",
    "teddy": "cloth_small",
    "suitcase": "bag_handle",
    "bag": "bag_handle",
    "cup": "cup_down",
    "medicine": "pill_rattle",
    "umbrella": "cloth_small",
    "ball": "cloth_small",
    "candle": "cloth_small",
    "trophy": "cup_down",
    "medal": "keys",
    "book": "paper",
    "shoes": "cloth_small",
}
DROP_SOUND = {
    "ring": "ring_drop",
    "keys": "keys_drop",
    "phone": "phone_drop",
    "letter": "paper_fall",
    "photo": "paper_fall",
    "bills": "paper_fall",
    "cash": "paper_fall",
    "flowers": "flowers_drop",
    "cup": "glass_break",
    "medicine": "pill_drop",
}


def _derive_events(scd, rt, ev, st):
    sd = SETS[st]
    env = _env(st)
    wet = scd["weather"] in ("rain", "heavy_rain") and sd.exterior
    surface = "wet" if wet else sd.floor
    pan = lambda x: max(-1.0, min(1.0, (x - 960) / 960)) * 0.6
    t0s, t1s = scd["t0"], scd["t1"]
    for _aid, a in scd["actors"].items():
        heavy = 0.0 if a["age"] != "child" else -5.0
        # footsteps on every heel strike
        for w in a["walks"]:
            amp = rig.GAITS[w[4]][1]
            sl = rig.step_len(amp)
            D = abs(w[3] - w[2])
            k = 0
            T = w[1] - w[0]
            taus = np.linspace(0, T, max(2, int(T * 400)))
            ds = np.array([walk_dist(w, x) for x in taus])
            while True:
                dk = sl * (k + 0.5)
                if dk > D + 1e-6:
                    break
                tau = float(np.interp(dk, ds, taus))
                x = w[2] + math.copysign(dk, w[3] - w[2])
                ev(
                    w[0] + tau,
                    "footstep",
                    heavy + (2.0 if w[4] == "run" else 0.0) - (3.0 if w[4] == "slow" else 0.0),
                    pan(x),
                    env,
                    surface=surface,
                    idx=k,
                    run=w[4] == "run",
                )
                k += 1
        # pose transition sounds
        for t, dur, src, dst in a["poses"]:
            ts, td = rig.POSES[src]["tags"], rig.POSES[dst]["tags"]
            x = rt.actor_x(a, t)
            seat = _seat_kind(st, x)
            if "sit" in td and "sit" not in ts:
                ev(t + dur * 0.8, "sit_down", heavy, pan(x), env, seat=seat)
            elif "sit" in ts and "sit" not in td:
                ev(t + 0.05, "stand_up", heavy, pan(x), env, seat=seat)
            elif "kneel" in td and "kneel" not in ts:
                ev(t + dur * 0.78, "knees_down", heavy, pan(x), env)
            elif "floor" in td and "floor" not in ts:
                ev(t + dur * 0.8, "sit_floor", heavy, pan(x), env)
            elif "lie" in td and "lie" not in ts:
                ev(t + dur * 0.85, "lie_down", heavy, pan(x), env, bed=a["surface"] < GROUND - 5)
            elif "hug" in td:
                ev(t + dur * 0.6, "hug", 0.0, pan(x), env)
            else:
                ev(t + 0.05, "cloth_small", -8.0, pan(x), env)
            if "cry" in td and "cry" not in ts:
                ev(t + dur, "sob", -4.0, pan(x), env)
        # crying: breath catches synced with the visible sob bursts
        cry_spans = _pose_spans(a, t0s, t1s, lambda p: "cry" in rig.POSES[p]["tags"])
        for c0, c1 in cry_spans:
            k0 = math.ceil((c0 + 1.0) * 0.31 + a["phase"] / (2 * math.pi))
            k = k0
            while True:
                tb = (k - a["phase"] / (2 * math.pi)) / 0.31
                if tb > c1 - 0.5:
                    break
                ev(tb + 0.1, "sob_catch" if k % 2 else "sniff", -7.0, pan(rt.actor_x(a, tb)), env)
                k += 1
        # typing while in a typing pose
        for c0, c1 in _pose_spans(a, t0s, t1s, lambda p: "type" in rig.POSES[p]["tags"]):
            ev(c0 + 0.4, "typing", -6.0, pan(rt.actor_x(a, c0)), env, dur=max(0.5, c1 - c0 - 0.6))
        for kt in a["knocks"]:
            ev(kt, "knock_one", 0.0, pan(rt.actor_x(a, kt) + 60 * a["face"]), env)
        for t, item in a["holds"]:
            if item:
                ev(t + 0.05, ITEM_SOUND.get(item, "cloth_small"), -4.0, pan(rt.actor_x(a, t)), env)
    for t, _t1, item, _src, _dst in scd["transfers"]:
        ev(t + 0.25, ITEM_SOUND.get(item, "cloth_small"), -3.0, 0.0, env)
    for t, item, x, _y0, _y1, tl, put in scd["drops"]:
        if put:
            ev(t, "cup_down" if item == "cup" else ITEM_SOUND.get(item, "thud_soft"), -4.0, pan(x), env)
        else:
            ev(tl, DROP_SOUND.get(item, "thud_soft"), 0.0, pan(x), env)
    for _oid, o in scd["objects"].items():
        for t, kind, dur in o["events"]:
            if kind == "ring":
                ev(t, "phone_ring", -2.0, pan(o["x"]), env, dur=dur)
            elif kind == "vibrate":
                ev(t, "phone_vibrate", -2.0, pan(o["x"]), env, dur=dur, surface=o["y"] < GROUND - 5)
            elif kind == "notify":
                ev(t, "notification", -3.0, pan(o["x"]), env)
            elif kind == "drop":
                fall = math.sqrt(max(0.0, 2 * (GROUND - o["y"]) / 2600.0))
                ev(t + fall, DROP_SOUND.get(o["type"], "thud_soft"), 0.0, pan(o["x"]), env)
    for t, state in scd["door"]:
        name = {"open": "door_open", "close": "door_close", "slam": "door_slam"}[state]
        ev(t + (0.18 if state == "slam" else 0.0), name, 0.0, pan(1120), env)
    for tb in rt.beep_times(t0s, t1s):
        ev(tb, "monitor_beep", -9.0, pan(1440), env)
    for t, state, _bpm in scd["monitor"]:
        if state == "flatline":
            ev(t, "flatline", -6.0, pan(1440), env, dur=6.0)
    for t, d, *_k in scd["cars"]:
        ev(t, "car_pass", -2.0 + (2.0 if _k and _k[0] in ("truck", "bus") else 0.0), 0.0, "outdoor", dir=d, dur=CAR_DUR)
    for t, kind in scd["trains"]:
        ev(t, "train_" + kind, -1.0, 0.0, "hall")
    for t, _col, kind in scd["flashes"]:
        if kind == "lightning":
            ev(t + 0.7, "thunder", 0.0, 0.0, "outdoor")
        else:
            ev(t, "whoosh", -6.0, 0.0, "none")
    for t, amp in scd["shakes"]:
        ev(t, "sub_hit", -4.0 + 3 * min(1.0, amp), 0.0, "none")


def _blocking_warnings(scd, rt, st, log):
    """Catch staging mistakes that would look wrong: sitting on air, lying on nothing."""
    seats = [a["x"] for a in SETS[st].anchors.values() if a.get("seat")]
    for aid, a in scd["actors"].items():
        checks = [(scd["t0"], a["pose"])] + [(p[0] + p[1], p[3]) for p in a["poses"]]
        for t, pose in checks:
            tags = rig.POSES[pose]["tags"]
            x = rt.actor_x(a, t)
            if "sit" in tags and not any(abs(x - sx) < 45 for sx in seats):
                log(
                    f"  warning scene {scd['id']}: {aid} uses '{pose}' at x={x:.0f} but no seat is there "
                    f"(seats in {st}: {[k for k, v in SETS[st].anchors.items() if v.get('seat')]}); use sit_floor or move"
                )
            if (
                "lie" in tags
                and rt.surface(a, t) == GROUND
                and st in ("bedroom", "hospital")
                and abs(x - SETS[st].anchors["bed"]["x"]) < 120
            ):
                log(f'  warning scene {scd["id"]}: {aid} lies at the bed without "on": "bed"')


def _pose_spans(a, t0, t1, pred):
    spans, cur = [], (t0 if pred(a["pose"]) else None)
    for t, dur, _src, dst in a["poses"]:
        if pred(dst) and cur is None:
            cur = t + dur
        elif not pred(dst) and cur is not None:
            spans.append((cur, t))
            cur = None
    if cur is not None:
        spans.append((cur, t1))
    return spans


def _seat_kind(st, x):
    if st in ("park", "station"):
        return "bench"
    if st in ("bedroom",):
        return "bed"
    if st == "rooftop":
        return "stone"
    if st == "office":
        return "office"
    return "chair"


def load(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise FilmError(f"{path} is not valid JSON: line {e.lineno} col {e.colno}: {e.msg}")
