"""End-to-end app flow with Claude replaced by canned replies (needs the voice model; renders a short video).
Run: pytest -m slow   (or: python tests/test_app_flow.py)"""

import json
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.slow
def test_app_flow(tmp_path=None, monkeypatch=None):
    sys.path.insert(0, str(ROOT))
    from studio.paths import setup_environment

    setup_environment()
    os.environ["STORY_FILM_CACHE"] = os.environ.get("REAL_CACHE", os.environ["STORY_FILM_CACHE"])
    import importlib

    import engine.common as ec

    importlib.reload(ec)

    from studio import llm

    EXAMPLE = json.loads((ROOT / "reference" / "example_timeline.json").read_text())
    calls = []

    def fake_ask(self, system, user, history=None, effort=None, on_text=None, max_tokens=64000):
        calls.append(user[:60])
        self.usage["input"] += 12000
        self.usage["output"] += 3000
        if "10 heartbreak story ideas" in user:
            out = json.dumps({"ideas": [{"title": f"Idea {i}", "category": "regret", "hook": "A hook."} for i in range(10)]})
            out = "```json\n" + out + "\n```"
        elif "Write the outline" in user:
            out = "# The Last Train\n*Logline:* A promise and a train.\n\n**Cast** ..."
        elif "Write the full script" in user:
            out = "1 · 0:00 · Station\n**Narration:** Every night at nine, I sit on this bench."
        elif "Change the outline" in user:
            out = "# The Last Train (revised)\n*Logline:* revised."
        elif "creator asks for this change" in user:
            tl = json.loads(user.split("```json\n", 1)[1].split("\n```", 1)[0])
            tl["chapters"][1]["scenes"][0]["weather"] = "rain"
            out = "```json\n" + json.dumps(tl) + "\n```"
        elif "has these problems" in user:
            out = "```json\n" + json.dumps(EXAMPLE) + "\n```"
        elif "seconds against its" in user:
            tl = json.loads(user.split("```json\n", 1)[1].split("\n```", 1)[0])
            out = "```json\n" + json.dumps(tl) + "\n```"
        elif "timeline.json" in user:
            bad = json.loads(json.dumps(EXAMPLE))
            bad["chapters"][0]["scenes"][0]["set"] = "moon"  # force one fix round
            out = "```json\n" + json.dumps(bad) + "\n```"
        else:
            out = "ready"
        if on_text:
            on_text(out[:200])
        return out

    if monkeypatch:
        monkeypatch.setattr(llm.Claude, "ask", fake_ask)
    else:
        llm.Claude.ask = fake_ask
    from studio.api import Api

    def wait(api, r, label):
        assert r["ok"], r
        while True:
            j = api.job(r["job"])["job"]
            if j["status"] != "running":
                print(f"[{label}] {j['status']} {j['elapsed']}s", (j["error"] or ""))
                assert j["status"] == "done", "\n".join(j["log"][-30:])
                return j["result"]
            time.sleep(0.3)

    api = Api()
    api.save_settings({"writer": "claude", "api_key": "sk-ant-test-0000000000000000", "projects_dir": str(Path.home() / "films")})
    b = api.bootstrap()
    assert b["ok"] and b["settings"]["api_key_set"] and not b["settings"]["api_key"], b["settings"]
    print("templates:", [t["id"] for t in b["templates"]], "voice_ready:", b["voice_ready"])
    p = api.new_project("heartbreak-story")["project"]
    pid = p["id"]
    wait(api, api.ideas(pid), "ideas")
    assert api.choose(pid, {"idea": "The Last Train (love): He waited every night."})["ok"]
    bad = api.choose(pid, {"color": "blurple-ish"})
    assert not bad["ok"]
    print("bad color ->", bad["error"][:60])
    assert api.choose(pid, {"color": "red and purple"})["project"]["color_hex"] == ["#FF2A2A", "#A64DFF"]
    assert (
        api.choose(pid, {"minutes": 1.2, "ending": "Hopeful", "language": "en"})["project"]["minutes"] == 10
    )  # clamped to template min
    api.choose(pid, {"minutes": 10})
    wait(api, api.outline(pid, ""), "outline")
    wait(api, api.outline(pid, "make it sadder"), "outline-rewrite")
    assert "revised" in api.project(pid)["project"]["outline"]
    api.approve(pid, "outline", api.project(pid)["project"]["outline"])
    wait(api, api.script(pid, ""), "script")
    api.approve(pid, "script", api.project(pid)["project"]["script"])
    # short target so tuning runs quickly on the 72-second example
    proj = api._p(pid)
    proj.s["minutes"] = 1.5
    proj.save()
    r = wait(api, api.make_film(pid), "film plan")
    print("timing:", r["timing"]["total_text"], "diff", r["timing"]["diff"], "cost", r["cost"])
    r = wait(api, api.change(pid, "make the park scene rainy"), "change")
    tl = json.loads((Path(proj.dir) / "timeline.json").read_text())
    assert tl["chapters"][1]["scenes"][0]["weather"] == "rain" and tl["color"] == "red and purple"
    r = wait(api, api.render(pid, "preview"), "render preview")
    print("render:", r["seconds"], "s, failures:", r["failures"])
    o = api.outputs(pid)
    assert o["ok"] and o["preview"] and o["meta"]["title"], o.get("error")
    print("outputs ok; sheet:", Path(o["sheet"]).name if o["sheet"] else None, "| claude calls:", len(calls))
    d = api.duplicate_template("heartbreak-story", "My Love Stories")
    print("duplicated:", d["id"], [t["id"] for t in api.templates()["templates"]])
    ex = api.save_template_prompt(d["id"], "ideas", 'Give 10 love story ideas. Reply JSON {"ideas": []}')
    assert ex["ok"]
    assert not api.save_template_prompt("heartbreak-story", "ideas", "x")["ok"]
    print("update check:", api.check_update()["update"].get("reason"))
    print("ALL APP FLOW CHECKS PASSED")


if __name__ == "__main__":
    test_app_flow()
