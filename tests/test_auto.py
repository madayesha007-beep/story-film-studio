"""One-click story videos (v1.2): story engine, linter, builder, voice chain, analytics, packaging helpers.
Fast tests only (no voice model, no rendering); the full pipeline is covered by the acceptance runs and CI self-test."""

import json
import subprocess

import numpy as np
import pytest

from engine import timeline
from engine.auto import analytics, builder, lint, questions, schema, similarity, story, voice
from engine.auto.blueprints import ALL, BY_ID
from engine.auto.package import chapters, srt, tags_for, teaser_beats
from engine.auto.pipeline import check_disk
from engine.common import FilmError


def _offline(bp, minutes, monkeypatch):
    monkeypatch.setattr(story, "pick_blueprint", lambda p, h=None, l=None: bp)
    return story.offline_story({"target_minutes": minutes}, log=lambda *a: None)


@pytest.mark.parametrize("bp", ALL, ids=lambda b: b["id"])
@pytest.mark.parametrize("minutes", [3, 7, 11])
def test_every_blueprint_passes_the_linter(bp, minutes, monkeypatch):
    st = _offline(bp, minutes, monkeypatch)
    rep = st["lint"]
    assert rep["passed"], lint.report_text(rep)
    assert abs(rep["words"] - lint.target_words(minutes)) <= 0.05 * lint.target_words(minutes)
    assert st["beats"][0]["act"] == "hook" and st["beats"][-1]["act"] == "question"
    assert st["question"]["text"].endswith("?") and len(st["question"]["candidates"]) == 4
    assert len(st["titles"]) == 5 and all(len(t) <= 60 for t in st["titles"])


@pytest.mark.parametrize("bp", ALL, ids=lambda b: b["id"])
def test_builder_timelines_validate(bp, monkeypatch):
    for minutes in (3, 11):
        st = _offline(bp, minutes, monkeypatch)
        tl = builder.build_timeline(st, {})
        assert timeline.validate(tl) == []
        scenes = [sc for ch in tl["chapters"] for sc in ch["scenes"]]
        assert any("word_card" in sc for sc in scenes) or minutes == 3
        assert tl["question"]["key"].upper() in tl["question"]["text"].upper()
        assert tl["mix"]["music_duck_db"] == -18.0 and tl["end_text"]
        teaser = builder.build_timeline(dict(st, beats=st["beats"][:5]), {}, teaser=True)
        assert teaser["captions"] == {"position": "top", "mode": "phrase"}


def test_offline_writer_never_repeats(tmp_path, monkeypatch):
    h = similarity.History(tmp_path / "history.jsonl")
    seen = set()
    for i in range(len(ALL)):
        st = story.offline_story({"target_minutes": 3, "seed": i}, history=h, log=lambda *a: None)
        assert st["blueprint"] not in seen
        seen.add(st["blueprint"])
        h.add(f"p{i}", st)
    with pytest.raises(story.StoryError, match="AI writer"):
        story.offline_story({"target_minutes": 3}, history=h, log=lambda *a: None)
    again = story.offline_story({"target_minutes": 3, "allow_repeat": True}, history=h, log=lambda *a: None)
    assert h.check(again)["duplicate"]


def test_theme_and_tone_pick_the_matching_story():
    st = story.offline_story({"target_minutes": 3, "theme": "my dad cleans offices at night"}, log=lambda *a: None)
    assert st["blueprint"] == "fourteenth-floor"
    st = story.offline_story({"target_minutes": 3, "tone": "discipline"}, log=lambda *a: None)
    assert st["blueprint"] == "four-hundred-mornings"


def test_repair_normalises_ai_mistakes():
    raw = {
        "beats": [
            {
                "act": "Hook",
                "narration": "I let it ring 37 times.",
                "emotion": "regret",
                "scene": "night city rain",
                "poses": {"I": "head-in-hands"},
                "camera": "zoom in",
                "props": ["Phone", "spaceship"],
                "sfx": ["Phone Ring"],
            },
            {"act": "climax", "narration": "Then.", "emotion": "???", "scene": "moon"},
        ],
        "question": "Whose call are you ignoring?",
        "anchor": "37",
    }
    s = schema.repair(raw)
    b0, b1 = s["beats"]
    assert (b0["act"], b0["emotion"], b0["scene"], b0["camera"]) == ("hook", "guilt", "city_night_rain", "push_in")
    assert b0["poses"] == {"me": "head_in_hands"} and b0["props"] == ["phone"] and b0["sfx"] == ["phone_ring"]
    assert b1["act"] == "turn" and b1["emotion"] == "calm" and b1["scene"] in schema.SCENES
    assert s["characters"][0]["role"] == "protagonist" and s["question"]["text"].endswith("?")
    assert any("final question" in e for e in schema.validate(s))


def test_ai_writer_loop_fixes_json_then_lint(monkeypatch):
    good = story.offline_story({"target_minutes": 3, "seed": 1}, log=lambda *a: None)
    payload = {k: good[k] for k in ("title", "titles", "hooks", "anchor", "characters", "beats", "question", "tone")}
    too_short = json.loads(json.dumps(payload))
    too_short["beats"] = [too_short["beats"][0]] + too_short["beats"][-7:]
    answers = ["not json at all", "```json\n" + json.dumps(too_short) + "\n```", "```json\n" + json.dumps(payload) + "\n```"]
    prompts = []

    def ask(system, user, history):
        prompts.append(user)
        return answers.pop(0)

    st = story.ai_story({"target_minutes": 3, "tone": "regret"}, ask, log=lambda *a: None)
    assert "not valid JSON" in prompts[1] and "retention linter" in prompts[2]
    assert st["lint"]["passed"] and st["writer"] == "ai"


def test_question_ranking_rejects_yes_no():
    r = questions.rank_questions(
        ["Do you call your mom?", "Whose call are you ignoring?", "What would you say if he called?"], "call"
    )
    assert r[0]["text"] == "Whose call are you ignoring?" and not r[-1]["valid"]


def test_linter_catches_quotes_brands_and_bad_hooks(monkeypatch):
    st = _offline(BY_ID["seven-dollars"], 3, monkeypatch)
    st["beats"][2]["narration"] += " Be the change you wish to see in the world. I wore my Nike shoes."
    st["beats"][0]["narration"] = "This is a very long opening sentence that keeps going and never gets to any point at all."
    rep = lint.lint(st, 3)
    bad = {c["id"] for c in rep["checks"] if not c["ok"]}
    assert {1, 9} <= bad and not rep["passed"] and rep["fixes"]


def test_lint_with_real_timing_moves_the_turn(monkeypatch):
    st = _offline(BY_ID["forty-seconds"], 3, monkeypatch)
    n = len(st["beats"])
    early = [(i * 5.0, i * 5.0 + 5.0) for i in range(n)]
    turn = next(i for i, b in enumerate(st["beats"]) if b["act"] == "turn")
    early = [(t0 * (0.3 if i <= turn else 1.0), t1 * (0.3 if i <= turn else 1.0)) for i, (t0, t1) in enumerate(early)]
    rep = lint.lint(dict(st, _sentence_seconds=[3.0]), 3, timing=early)
    assert rep["timed_from"] == "audio" and not next(c for c in rep["checks"] if c["id"] == 5)["ok"]


def test_loudness_meter_and_normaliser():
    t = np.arange(48000 * 3) / 48000
    x = (0.1 * np.sin(2 * np.pi * 1000 * t)).astype(np.float32)
    # BS.1770 calibration: a mono 1 kHz sine reads 3.01 dB below its peak level (0.1 peak = -20 dBFS -> -23.0 LUFS)
    assert abs(voice.lufs(x) - (-23.01)) < 0.15
    y = voice.normalize(x)
    assert abs(voice.lufs(y) - voice.CLIP_LUFS) < 0.4 and np.abs(y).max() <= 0.9


def test_word_times_are_ordered_and_cover_the_clip():
    rng = np.random.default_rng(1)
    x = np.concatenate([rng.normal(0, 0.1, 24000), np.zeros(9600), rng.normal(0, 0.1, 24000)]).astype(np.float32)
    w = voice.word_times(x, "Hello there, my old friend.")
    assert [a[0] for a in w] == ["Hello", "there,", "my", "old", "friend."]
    starts = [a[1] for a in w]
    assert starts == sorted(starts) and w[-1][2] >= 1.1
    assert 0.45 <= w[2][1] <= 0.75  # snapped to the real pause after the comma (silence 0.5-0.7 s)


class _Fail(voice.TTSProvider):
    name = "fail"

    def synthesize(self, text, v, s, lang):
        raise RuntimeError("down")


class _Tone(voice.TTSProvider):
    name = "tone"

    def synthesize(self, text, v, s, lang):
        t = np.arange(int(48000 * 0.8)) / 48000
        return (0.2 * np.sin(2 * np.pi * 220 * t)).astype(np.float32), None


def test_voice_chain_retries_falls_back_and_never_goes_silent(tmp_path, monkeypatch):
    monkeypatch.setattr(voice.time, "sleep", lambda s: None)
    ch = voice.VoiceChain([_Fail(), _Tone()], tmp_path, log=lambda m: None)
    x, w = ch.synth("Hello again.", "v", 1.0, "en")
    assert x.size > 0 and w and ch.used == {"tone": 1} and "fallback" in ch.warnings[0]
    x2, _ = voice.VoiceChain([_Tone()], tmp_path, log=lambda m: None).synth("Hello again.", "v", 1.0, "en")
    assert x2.size == x.size  # cached
    only_fail = voice.VoiceChain([_Fail()], tmp_path / "f", log=lambda m: None)
    s, w = only_fail.synth("Nobody can say this.", "v", 1.0, "en")
    assert w is None and s.size > 0 and only_fail.failed == 1 and "captions only" in only_fail.warnings[0]


def test_elevenlabs_character_alignment_to_words():
    w = voice.chars_to_words(list("hi you"), [0, 0.1, 0.2, 0.3, 0.4, 0.5], [0.1, 0.2, 0.3, 0.4, 0.5, 0.6])
    assert w == [["hi", 0, 0.2], ["you", 0.3, 0.6]]


def test_analytics_maps_drops_to_beats(tmp_path):
    proj = tmp_path / "p"
    (proj / "4_timeline").mkdir(parents=True)
    beats = [
        {"id": i + 1, "act": a, "t0": i * 20.0, "t1": (i + 1) * 20.0, "text": a}
        for i, a in enumerate(["hook", "setup", "escalation", "turn", "consequence", "payoff", "question"])
    ]
    (proj / "4_timeline" / "plan.json").write_text(json.dumps({"duration": 140.0, "story_beats": beats}))
    rows = ["Video position (%),Absolute audience retention (%)"]
    for pct in range(0, 101, 5):
        ret = 100 - pct * 0.3 - (25 if pct >= 25 else 0)  # a cliff inside the setup (35 s = 25 %)
        rows.append(f"{pct},{ret:.1f}")
    rep = analytics.analyse("\n".join(rows), proj)
    assert rep["drops"] and rep["drops"][0]["act"] == "setup"
    L = analytics.update_learnings(tmp_path / "learnings.json", rep)
    assert "setup" in L["notes"][0] and L["prefer_acts"]["setup"] < 0


def test_secrets_round_trip(monkeypatch):
    from studio import keystore as secrets

    enc = secrets.protect("AIzaTEST-123")
    assert enc and "AIzaTEST" not in enc and secrets.reveal(enc) == "AIzaTEST-123"
    assert secrets.reveal("legacy-plain-key") == "legacy-plain-key" and secrets.reveal("") == ""


def test_disk_check(tmp_path, monkeypatch):
    import shutil

    monkeypatch.setattr(shutil, "disk_usage", lambda p: type("U", (), {"free": 3 * 2**30})())
    check_disk(tmp_path, 1)
    with pytest.raises(FilmError, match="disk space"):
        check_disk(tmp_path, 11)


def test_package_helpers(monkeypatch):
    st = _offline(BY_ID["fifty-two-voice-notes"], 7, monkeypatch)
    t, bt = 0.0, []
    for b in st["beats"]:
        d = len(schema.words(b["narration"])) * 0.4 + 0.5
        bt.append({"id": b["id"], "act": b["act"], "t0": t, "t1": t + d, "text": b["narration"]})
        t += d
    pl = {
        "story_beats": bt,
        "chapters": [
            {"t": 0.0, "title": "Intro"},
            {"t": 40.0, "title": "Setup"},
            {"t": 45.0, "title": "Escalation"},
            {"t": 200.0, "title": "Turn"},
        ],
        "duration": t,
    }
    ts = teaser_beats(st, pl)
    assert len(ts) == 3 and len({tuple(x) for x in ts}) == 3
    for idx in ts:
        assert idx[0] == 0 and 25 <= sum(bt[i]["t1"] - bt[i]["t0"] for i in idx) <= 42.5
    ch = chapters(pl)
    assert ch[0] == (0.0, "Intro") and len(ch) == 3  # "Setup" (5 s) merges away: chapters need >= 10 s
    assert len(tags_for(st)) == 15
    assert srt([{"t0": 1.0, "t1": 2.5, "lines": ["Hi"]}]).startswith("1\n00:00:01,000 --> 00:00:02,500\nHi")


def test_chunk_plan_aligns_to_scene_boundaries():
    from engine import render

    plan = {"segments": [{"t0": 0.0}, {"t0": 7.0}, {"t0": 9.0}, {"t0": 40.0}], "captions": []}
    chunks = render._chunk_plan(plan, 0, 50 * 30)
    assert chunks[0] == (0, 210) and all(b > a for a, b in chunks) and chunks[-1][1] == 1500
    assert all((b - a) <= 16 * 30 for a, b in chunks)


def test_faststart_detection(tmp_path):
    out = tmp_path / "a.mp4"
    base = ["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=64x64:d=0.5", "-pix_fmt", "yuv420p"]
    subprocess.run(base + ["-movflags", "+faststart", str(out)], check=True)
    from engine.auto.verify import faststart

    assert faststart(out)
    slow = tmp_path / "b.mp4"
    subprocess.run(base + [str(slow)], check=True)
    assert not faststart(slow)


def test_palette_and_cards_in_compiled_scene(tmp_path):
    """Compile a tiny timeline with the new fields (palette, card, word card, colour flash, concept label) - no voice."""
    tl = {
        "title": "T",
        "color": "#FFB347",
        "question": {"text": "Who waited for you?", "key": "YOU"},
        "cast": {"me": {"name": "I", "protagonist": True}, "ego": {"name": "Ego", "label": "EGO", "glow": "ego_red"}},
        "chapters": [
            {
                "title": "Intro",
                "cold_open": True,
                "card": False,
                "scenes": [
                    {
                        "id": "a",
                        "set": "track",
                        "palette": "cold_blue",
                        "camera": "rack_focus",
                        "actors": {"me": {"at": "center"}, "ego": {"at": 1300}},
                        "beats": [
                            {
                                "hold": 2.0,
                                "card": {"type": "counter", "value": 37, "label": "CALLS"},
                                "do": [{"fx": "flash", "color": "#FF3B4E"}],
                            }
                        ],
                    },
                    {"word_card": "THIRTY-SEVEN.", "palette": "ego_red"},
                    {"id": "b", "set": "kitchen", "beats": [{"hold": 1.0}]},
                ],
            }
        ],
        "question_seconds": 3.2,
        "end_seconds": 2.0,
        "end_text": "Subscribe for the next story.",
    }
    pl, _ = timeline.compile_plan(tl, tmp_path, log=lambda m: None)
    kinds = [s.get("type") or s["kind"] for s in pl["segments"]]
    assert kinds == ["scene", "word", "scene", "question", "end"]
    sc = pl["segments"][0]["scene"]
    assert sc["palette"]["name"] == "cold_blue" and sc["cards"][0][2]["type"] == "counter" and sc["rack"]
    assert sc["actors"]["ego"]["label"] == "EGO" and sc["actors"]["ego"]["glow_color"] == [255, 59, 78]
    from engine.render import Renderer

    img = Renderer(pl, 480, 270).frame(1.0)
    assert img.size == (480, 270)
    Renderer(pl, 270, 480, vertical=True).frame(2.5)  # the word card, vertical
