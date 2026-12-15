"""Fast desktop-app tests: templates, settings, JSON parsing, updater versions, project choices."""

import json
import zipfile

import pytest

from studio import settings as cfg
from studio import templates as tpl
from studio import updater
from studio.llm import LLMError, extract_json


def test_builtin_templates_load_and_render():
    ids = [t["id"] for t in tpl.list_all()]
    assert "heartbreak-story" in ids and "shorts-story" in ids
    t = tpl.Template("shorts-story")
    assert t.setting("vertical") is True
    text = t.render("outline", IDEA="X", COLOR="Gold", MINUTES=1, WORDS=130, ENDING="Twist", LANGUAGE="English")
    assert "{{IDEA}}" not in text and "Gold" in text
    assert "ENGINE REFERENCE" in t.system_prompt("KHANOO")
    assert "10 heartbreak story ideas" in t.render("ideas")  # falls back to the base template


def test_user_template_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(tpl, "USER_TEMPLATES", tmp_path / "user")
    (tmp_path / "user").mkdir()
    d = tpl.duplicate("heartbreak-story", "My Love Stories")
    assert d["id"] == "my-love-stories"
    assert tpl.Template("my-love-stories").builtin is False
    zp = tmp_path / "t.zip"
    tpl.export_zip("my-love-stories", str(zp))
    tpl.delete("my-love-stories")
    info = tpl.import_zip(str(zp))
    assert info["id"] == "my-love-stories"
    with pytest.raises(tpl.TemplateError):
        tpl.delete("heartbreak-story")


def test_zip_with_path_traversal_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(tpl, "USER_TEMPLATES", tmp_path / "user")
    (tmp_path / "user").mkdir()
    zp = tmp_path / "evil.zip"
    with zipfile.ZipFile(zp, "w") as z:
        z.writestr("evil/template.json", json.dumps({"id": "evil", "name": "Evil"}))
        z.writestr("evil/../../escape.md", "x")
    with pytest.raises(tpl.TemplateError):
        tpl.import_zip(str(zp))


def test_settings_mask_the_key():
    pub = cfg.public({**cfg.DEFAULTS, "api_key": "sk-ant-api03-abcdefghijklmnop1234"})
    assert pub["api_key"] == "" and pub["api_key_set"] and pub["api_key_hint"].endswith("1234")


def test_extract_json():
    assert extract_json('Here:\n```json\n{"a": 1}\n```')["a"] == 1
    assert extract_json('noise {"b": [1, 2]} trailing')["b"] == [1, 2]
    with pytest.raises(LLMError):
        extract_json("no json here")


def test_update_versions():
    assert updater._ver("v1.2.10") > updater._ver("1.2.9")
    assert updater._ver("v2.0") == (2, 0, 0)


def test_project_choices(tmp_path):
    from studio import workflow as wf

    p = wf.new_project(tmp_path, "heartbreak-story")
    s = wf.set_choice(p, color="red and purple", minutes=99, idea="The Last Train: a promise")
    assert s["color_hex"] == ["#FF2A2A", "#A64DFF"]
    assert s["minutes"] == 15  # clamped to the template's range
    assert s["title"] == "The Last Train"
    from engine.common import FilmError

    with pytest.raises(FilmError):
        wf.set_choice(p, color="not-a-color-at-all")


def test_pause_tuner_moves_toward_target():
    from studio.workflow import _tune_pauses

    tl = {"chapters": [{"scenes": [{"beats": [{"say": "a"}, {"say": "b", "pause": 0.5}, {"hold": 3.0}]}]}]}
    applied = _tune_pauses(tl, 3.0)
    assert 2.5 <= applied <= 3.0
    assert all(b.get("pause", 0) <= 2.6 for b in tl["chapters"][0]["scenes"][0]["beats"])
