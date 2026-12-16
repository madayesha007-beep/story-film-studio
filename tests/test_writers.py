"""Free AI writers (Gemini, copy & paste) and chapter-by-chapter planning, with no network."""

import io
import json
import threading
import time
import urllib.error
from pathlib import Path

import pytest

from engine import timeline as tlmod
from studio import chunked, llm
from studio.jobs import Job

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = json.loads((ROOT / "reference" / "example_timeline.json").read_text())


def fenced(obj):
    return "Here you go:\n```json\n" + json.dumps(obj) + "\n```"


class ScriptedWriter(llm._Base):
    """Answers in order from a list of callables(msg, history) -> text."""

    name = "Test"

    def __init__(self, answers):
        super().__init__()
        self.answers = list(answers)
        self.prompts = []

    def ask(self, system, user, history=None, effort=None, on_text=None, max_tokens=64000):
        self.prompts.append(user)
        return self.answers.pop(0)(user, history)


def skeleton_of(tl):
    sk = json.loads(json.dumps(tl))
    for ch in sk["chapters"]:
        ch["scene_plan"] = [{"id": sc["id"], "set": sc["set"], "summary": "..."} for sc in ch.pop("scenes")]
    return sk


def test_plan_film_in_parts_with_fixes():
    tl = json.loads(json.dumps(EXAMPLE))
    sk = skeleton_of(tl)
    sk["question"]["key"] = "NOPE"  # a top-level problem to fix
    bad_ch2 = json.loads(json.dumps(tl["chapters"][2]["scenes"]))
    bad_ch2[0]["set"] = "moon"  # a chapter problem to fix
    answers = [lambda m, h: fenced(sk)]
    for i, ch in enumerate(tl["chapters"]):
        scenes = bad_ch2 if i == 2 else ch["scenes"]
        answers.append(lambda m, h, s=scenes: fenced({"scenes": s}))
    answers.append(lambda m, h: fenced({"scenes": tl["chapters"][2]["scenes"]}))  # fix for chapter 3
    answers.append(lambda m, h: fenced({"question": EXAMPLE["question"]}))  # top-level fix
    w = ScriptedWriter(answers)
    job = Job("film", "p")
    out = chunked.plan_film(job, w, "system", "TIMELINE PROMPT")
    assert tlmod.validate(out) is not None
    assert all("scene_plan" not in ch for ch in out["chapters"])
    assert "SKELETON" in w.prompts[0] and "chapter 1 of 4" in w.prompts[1]
    assert any("Chapter 3" in p for p in w.prompts) and not w.answers


def test_unreadable_json_is_requested_again():
    sk = skeleton_of(EXAMPLE)
    answers = [lambda m, h: "sorry, here it is: {broken", lambda m, h: fenced(sk)]
    answers += [lambda m, h, s=ch["scenes"]: fenced({"scenes": s}) for ch in EXAMPLE["chapters"]]
    w = ScriptedWriter(answers)
    out = chunked.plan_film(Job("film", "p"), w, "system", "TIMELINE PROMPT")
    assert len(out["chapters"]) == len(EXAMPLE["chapters"])
    assert "not valid JSON" in w.prompts[1]


def test_change_touches_only_named_chapters():
    tl = json.loads(json.dumps(EXAMPLE))
    rainy = json.loads(json.dumps(tl["chapters"][1]["scenes"]))
    rainy[0]["weather"] = "rain"
    w = ScriptedWriter([lambda m, h: fenced({"chapters": [1], "top_level": []}), lambda m, h: fenced({"scenes": rainy})])
    out = chunked.change(Job("change", "p"), w, "system", tl, "make the park rainy")
    assert out["chapters"][1]["scenes"][0]["weather"] == "rain"
    assert out["chapters"][0] == EXAMPLE["chapters"][0]
    assert "[1] The Promise" in w.prompts[0]


def test_resize_patch_adds_and_removes_beats():
    tl = json.loads(json.dumps(EXAMPLE))
    sid = tl["chapters"][1]["scenes"][0]["id"]
    n_before = len(tl["chapters"][1]["scenes"][0]["beats"])
    patch = {"add": [{"scene": sid, "after": 0, "say": "The air smelled of rain and popcorn."}], "remove": []}
    out = chunked.resize(Job("film", "p"), ScriptedWriter([lambda m, h: fenced(patch)]), "s", tl, 40, "add", "-20", 2)
    beats = out["chapters"][1]["scenes"][0]["beats"]
    assert len(beats) == n_before + 1 and beats[1]["say"].startswith("The air")
    tlmod.validate(out)


def test_manual_writer_waits_for_paste_and_can_cancel():
    job = Job("ideas", "p")
    w = llm.ManualWriter(job)

    def paste_later():
        while not job.paste:
            time.sleep(0.02)
        assert "YOUR TASK" in job.paste["prompt"] and job.paste["fresh"]
        job.submit_paste('{"ideas": []}')

    threading.Thread(target=paste_later).start()
    assert w.ask("SYS", "give ideas") == '{"ideas": []}'
    assert job.paste is None
    job2 = Job("ideas", "p")
    w2 = llm.ManualWriter(job2)
    threading.Timer(0.2, job2.cancel.set).start()
    with pytest.raises(llm.LLMError):
        w2.ask("SYS", "x", history=[{"role": "user", "content": "a"}])


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_gemini_streams_text(monkeypatch):
    events = [
        {"candidates": [{"content": {"parts": [{"text": "Hello "}]}}]},
        {
            "candidates": [{"content": {"parts": [{"text": "world"}]}, "finishReason": "STOP"}],
            "usageMetadata": {"promptTokenCount": 9},
        },
    ]
    body = "".join("data: " + json.dumps(e) + "\r\n\r\n" for e in events).encode()
    seen = {}

    def fake_urlopen(req, timeout=0):
        seen["url"], seen["key"], seen["body"] = req.full_url, req.get_header("X-goog-api-key"), json.loads(req.data)
        return FakeResp(body)

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)
    w = llm.GeminiWriter({"gemini_key": "AIzaTEST", "gemini_model": "gemini-flash-latest"})
    chunks = []
    out = w.ask(
        "SYS", "hi", history=[{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}], on_text=chunks.append
    )
    assert out == "Hello world" and chunks == ["Hello ", "world"]
    assert seen["key"] == "AIzaTEST" and ":streamGenerateContent" in seen["url"]
    assert [c["role"] for c in seen["body"]["contents"]] == ["user", "model", "user"]
    assert seen["body"]["systemInstruction"]["parts"][0]["text"] == "SYS"


def _sse(text):
    ev = {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}]}
    return FakeResp(("data: " + json.dumps(ev) + "\n\n").encode())


def _http(req, code, msg="busy"):
    return urllib.error.HTTPError(req.full_url, code, "x", {}, io.BytesIO(json.dumps({"error": {"message": msg}}).encode()))


def test_gemini_retries_a_busy_server(monkeypatch):
    """Regression: one 503 during the film plan used to end the whole job."""
    calls, sleeps = [], []

    def flaky(req, timeout=0):
        calls.append(req.full_url)
        if len(calls) < 3:
            raise _http(req, 503, "This model is currently experiencing high demand.")
        return _sse("ok")

    monkeypatch.setattr(llm.urllib.request, "urlopen", flaky)
    monkeypatch.setattr(llm.time, "sleep", sleeps.append)
    assert llm.GeminiWriter({"gemini_key": "k"}).ask("s", "u") == "ok"
    assert len(calls) == 3 and sleeps == list(llm.GEMINI_BACKOFF[:2])


def test_gemini_falls_back_to_another_model(monkeypatch):
    seen = []

    def busy_main(req, timeout=0):
        seen.append(req.full_url)
        if "gemini-flash-latest" in req.full_url:
            raise _http(req, 503)
        return _sse("from lite")

    monkeypatch.setattr(llm.urllib.request, "urlopen", busy_main)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    notes = []
    w = llm.GeminiWriter({"gemini_key": "k", "gemini_model": "gemini-flash-latest"})
    w.log = notes.append
    assert w.ask("s", "u") == "from lite"
    assert "gemini-flash-lite-latest" in seen[-1] and any("switching" in n for n in notes)


def test_gemini_busy_everywhere_is_explained(monkeypatch):
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda req, timeout=0: (_ for _ in ()).throw(_http(req, 503)))
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    with pytest.raises(llm.GeminiBusy, match="busy"):
        llm.GeminiWriter({"gemini_key": "k"}).ask("s", "u")


def test_gemini_errors_are_friendly(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)

    def limit(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many", {}, io.BytesIO(b'{"error": {"message": "quota"}}'))

    monkeypatch.setattr(llm.urllib.request, "urlopen", limit)
    with pytest.raises(llm.LLMError, match="free limit"):
        llm.GeminiWriter({"gemini_key": "k"}).ask("s", "u")
    with pytest.raises(llm.LLMError, match="No Gemini key"):
        llm.GeminiWriter({"gemini_key": ""})


def test_gemini_model_list(monkeypatch):
    data = {
        "models": [
            {"name": "models/gemini-2.5-pro", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/gemini-flash-latest", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/gemini-2.5-flash-preview-tts", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]},
        ]
    }
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda req, timeout=0: FakeResp(json.dumps(data).encode()))
    assert llm.gemini_models("k") == ["gemini-flash-latest", "gemini-2.5-pro"]


def test_writer_choice():
    assert isinstance(llm.make_writer({"writer": "manual"}, Job("x", None)), llm.ManualWriter)
    assert isinstance(llm.make_writer({"writer": "gemini", "gemini_key": "k"}), llm.GeminiWriter)
    assert llm.make_writer({}, Job("x", None)).free
