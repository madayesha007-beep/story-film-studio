"""Fast engine tests (no voice model needed: narration is stubbed with silence)."""

import json
import math
from pathlib import Path

import numpy as np
import pytest

from engine import rig, sets, sfx, timeline
from engine.common import GROUND, SR, FilmError, parse_colors

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = json.loads((ROOT / "reference" / "example_timeline.json").read_text())


def test_colors():
    assert parse_colors("Gold") == [(255, 215, 0)]
    assert parse_colors("red and purple") == [(255, 42, 42), (166, 77, 255)]
    assert parse_colors("#7DF9FF") == [(125, 249, 255)]
    assert len(parse_colors("rose gold")) == 1
    with pytest.raises(FilmError):
        parse_colors("blurple-ish")
    with pytest.raises(FilmError):
        parse_colors("red, green, blue")


def test_caption_chunks_keep_words_and_fit():
    s = (
        "She laughed at my terrible jokes, and when the rain came down on the old roof she would sing "
        "the songs her mother taught her as a little girl."
    )
    chunks = timeline.caption_chunks(s)
    assert " ".join(" ".join(c) for c in chunks).split() == s.split()
    assert all(len(c) <= 2 for c in chunks)
    assert all(len(line) <= 48 for c in chunks for line in c)


def test_example_timeline_is_valid():
    assert isinstance(timeline.validate(json.loads(json.dumps(EXAMPLE))), list)


@pytest.mark.parametrize(
    "mutate, needle",
    [
        (lambda t: t["chapters"][0]["scenes"][0].update(set="moon"), "set must be one of"),
        (lambda t: t["question"].update(key="NOPE"), "does not appear"),
        (lambda t: t["cast"]["ali"].update(protagonist=False), "protagonist"),
        (lambda t: t["chapters"][0]["scenes"][0]["beats"][0].update(sfx=["laser"]), "unknown sfx"),
    ],
)
def test_validation_errors_are_clear(mutate, needle):
    tl = json.loads(json.dumps(EXAMPLE))
    mutate(tl)
    with pytest.raises(FilmError) as e:
        timeline.validate(tl)
    assert needle in str(e.value)


@pytest.mark.parametrize("name", sfx.NAMES)
def test_every_sound_effect_renders(name):
    x, gain, align = sfx.render(name, np.random.default_rng(3))
    assert x.size > 0 and np.all(np.isfinite(x))
    assert 0.05 < float(np.max(np.abs(x))) <= 1.0


@pytest.mark.parametrize("pose", rig.POSE_NAMES)
def test_every_pose_rests_on_the_floor(pose):
    pts = rig.place(rig.POSES[pose], 960, 1, 1.0, GROUND)
    body = {k: v for k, v in pts.items() if not k.startswith("ha") and k != "sh"}
    low = max(y + (rig.HEAD_R if k == "head" else rig.LW / 2) for k, (_x, y) in body.items())
    assert math.isclose(low, GROUND, abs_tol=0.6)


@pytest.mark.parametrize("name", sets.SET_NAMES)
def test_every_set_prerenders(name):
    im = sets.prerender(name, "neutral", "landscape", 0.12)
    assert im.size[0] > 100 and np.asarray(im).mean() > 2


@pytest.fixture
def silent_voice(monkeypatch):
    from engine import tts

    def fake(text, voice, speed, lang, cache_dir):
        return np.zeros(int(SR * 0.33 * max(1, len(text.split())) / speed), np.float32)

    monkeypatch.setattr(tts, "synth", fake)


def test_compile_and_render_frames(tmp_path, silent_voice):
    from engine import render

    tl = json.loads(json.dumps(EXAMPLE))
    tl["color"] = "red and purple"
    plan, clips = timeline.compile_plan(tl, tmp_path, log=lambda m: None)
    assert plan["color2"] == [166, 77, 255]
    assert plan["events"] and plan["captions"]
    assert all(a["t"] <= b["t"] for a, b in zip(plan["events"], plan["events"][1:]))
    R = render.Renderer(plan, 480, 270)
    for t in (2.0, plan["duration"] / 2):
        assert np.asarray(R.frame(t)).mean() > 3
    from engine import qc

    ok, detail = qc.check_question_no_glow(plan, 960, 540)
    assert ok, detail
