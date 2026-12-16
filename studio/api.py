"""Everything the window (ui/app.js) can call: window.pywebview.api.<method>(...) -> Promise."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from pathlib import Path

from engine.common import parse_colors

from . import APP_NAME, __version__, updater, voice
from . import autofilm as af
from . import settings as cfg
from . import templates as tpl
from . import workflow as wf
from .jobs import JobManager
from .paths import LOGS


def _ok(**kw):
    return dict(ok=True, **kw)


def _err(e):
    return {"ok": False, "error": str(e)}


def _img(path: Path, max_bytes=3_000_000):
    if not path.exists() or path.stat().st_size > max_bytes:
        return None
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def _open(path):
    path = str(path)
    if os.name == "nt":
        os.startfile(path)  # noqa: S606 - opening the user's own file/folder
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def _system_check(projects_dir: Path) -> dict:
    """Startup checks shown in the app: ffmpeg present and recent enough, free disk space."""
    import re
    import shutil

    from engine.common import ffmpeg_bin, proc_kwargs

    out = {"ffmpeg": None, "ffmpeg_ok": False, "free_gb": None}
    try:
        r = subprocess.run(
            [ffmpeg_bin(), "-hide_banner", "-version"], capture_output=True, text=True, timeout=15, **proc_kwargs()
        )
        m = re.search(r"ffmpeg version (\S+)", r.stdout)
        out["ffmpeg"] = m.group(1) if m else "unknown"
        major = re.match(r"n?(\d+)", out["ffmpeg"] or "")
        out["ffmpeg_ok"] = r.returncode == 0 and (not major or int(major.group(1)) >= 5)
    except Exception as e:
        out["ffmpeg_error"] = str(e)
    try:
        out["free_gb"] = round(shutil.disk_usage(projects_dir).free / 2**30, 1)
    except OSError:
        pass
    return out


class Api:
    def __init__(self):
        self._settings = cfg.load()
        self._jobs = JobManager(error_log=LOGS / "errors.log")
        self._window = None
        self._update = None

    # ---------------------------------------------------------- app
    def bootstrap(self):
        return _ok(
            app=APP_NAME,
            version=__version__,
            settings=cfg.public(self._settings),
            templates=tpl.list_all(),
            projects=wf.list_projects(self._projects_dir()),
            voice_ready=voice.ready(),
            busy=self._jobs.busy(),
            auto=af.options(),
            auto_projects=af.list_projects(self._projects_dir()),
            system=_system_check(self._projects_dir()),
        )

    def _projects_dir(self):
        d = Path(self._settings["projects_dir"])
        d.mkdir(parents=True, exist_ok=True)
        return d

    def save_settings(self, values: dict):
        try:
            s = dict(self._settings)
            for k in (
                "model",
                "effort",
                "projects_dir",
                "channel_name",
                "writer",
                "gemini_model",
                "auto_writer",
                "voice",
                "elevenlabs_voice",
                "voice_provider",
            ):
                if values.get(k) not in (None, ""):
                    s[k] = values[k]
            if "watermark" in values:
                s["watermark"] = str(values.get("watermark") or "")[:40]
            for k in ("edge_fallback", "gpu_encode", "allow_repeat"):
                if k in values:
                    s[k] = bool(values[k])
            ekey = (values.get("elevenlabs_key") or "").strip()
            if ekey:
                s["elevenlabs_key"] = ekey
            if values.get("clear_elevenlabs_key"):
                s["elevenlabs_key"] = ""
            if "workers" in values:
                s["workers"] = int(values.get("workers") or 0)
            if "auto_update" in values:
                s["auto_update"] = bool(values["auto_update"])
            key = (values.get("api_key") or "").strip()
            if key:
                s["api_key"] = key
            if values.get("clear_key"):
                s["api_key"] = ""
            gkey = (values.get("gemini_key") or "").strip()
            if gkey:
                s["gemini_key"] = gkey
            if values.get("clear_gemini_key"):
                s["gemini_key"] = ""
            cfg.save(s)
            self._settings = cfg.load()
            return _ok(settings=cfg.public(self._settings))
        except Exception as e:
            return _err(e)

    def test_key(self):
        """Test the selected AI writer with a tiny request."""

        def run(job):
            from .llm import make_writer

            w = make_writer(self._settings, job)
            reply = w.ask("You are a connection test.", "Reply with the single word: ready", effort="low", max_tokens=2000)
            return {"reply": reply[:40], "writer": w.name}

        return self._start("test_key", None, run)

    def gemini_models(self):
        try:
            from .llm import gemini_models

            return _ok(models=gemini_models(self._settings.get("gemini_key", "")))
        except Exception as e:
            return _err(e)

    def submit_paste(self, job_id, text):
        j = self._jobs.get(job_id)
        if not j or not j.submit_paste(text or ""):
            return _err("This step is no longer waiting for an answer.")
        return _ok()

    def open_url(self, url):
        import webbrowser

        if not str(url).startswith("https://"):
            return _err("only https links")
        webbrowser.open(url)
        return _ok()

    # ---------------------------------------------------------- jobs
    def _start(self, kind, pid, fn, *args):
        try:
            return _ok(job=self._jobs.start(kind, pid, fn, *args))
        except Exception as e:
            return _err(e)

    def job(self, job_id, since=0):
        j = self._jobs.get(job_id)
        return _ok(job=j.snapshot(int(since or 0))) if j else _err("unknown job")

    def cancel(self, job_id):
        j = self._jobs.get(job_id)
        if j:
            j.cancel.set()
        return _ok()

    # ---------------------------------------------------------- first-run voice model
    def install_voice(self):
        def run(job):
            voice.ensure(job)
            return {"ready": True}

        return self._start("install_voice", None, run)

    # ---------------------------------------------------------- projects
    def projects(self):
        return _ok(projects=wf.list_projects(self._projects_dir()))

    def new_project(self, template_id):
        try:
            p = wf.new_project(self._projects_dir(), template_id)
            return _ok(project=p.public())
        except Exception as e:
            return _err(e)

    def project(self, pid):
        try:
            return _ok(project=wf.open_project(self._projects_dir(), pid).public())
        except Exception as e:
            return _err(e)

    def delete_project(self, pid):
        try:
            wf.delete_project(self._projects_dir(), pid)
            return _ok()
        except Exception as e:
            return _err(e)

    def _p(self, pid):
        return wf.open_project(self._projects_dir(), pid)

    def choose(self, pid, values: dict):
        """Save idea / color / minutes / ending / language / vertical."""
        try:
            allowed = {
                k: v for k, v in values.items() if k in ("idea", "color", "minutes", "ending", "language", "vertical", "title")
            }
            return _ok(project=wf.set_choice(self._p(pid), **allowed))
        except Exception as e:
            return _err(e)

    def color_preview(self, text):
        try:
            return _ok(hex=["#%02X%02X%02X" % c for c in parse_colors(text)])
        except Exception as e:
            return _err(e)

    def ideas(self, pid):
        return self._start("ideas", pid, lambda job: wf.gen_ideas(job, self._p(pid), self._settings))

    def outline(self, pid, feedback=""):
        return self._start("outline", pid, lambda job: wf.gen_outline(job, self._p(pid), self._settings, feedback or ""))

    def script(self, pid, feedback=""):
        return self._start("script", pid, lambda job: wf.gen_script(job, self._p(pid), self._settings, feedback or ""))

    def approve(self, pid, key, text):
        try:
            return _ok(project=wf.approve(self._p(pid), key, text))
        except Exception as e:
            return _err(e)

    def save_text(self, pid, key, text):
        """Keep manual edits to the outline or script without moving to the next step."""
        try:
            if key not in ("outline", "script"):
                return _err("unknown field")
            p = self._p(pid)
            p.s[key] = text
            p.save()
            return _ok()
        except Exception as e:
            return _err(e)

    def make_film(self, pid):
        return self._start("film", pid, lambda job: wf.make_film_plan(job, self._p(pid), self._settings))

    def change(self, pid, request):
        return self._start("change", pid, lambda job: wf.apply_change(job, self._p(pid), self._settings, request))

    def render(self, pid, mode):
        if mode not in ("preview", "final", "vertical", "vertical_preview"):
            return _err("unknown render mode")
        return self._start("render", pid, lambda job: wf.render(job, self._p(pid), self._settings, mode))

    def outputs(self, pid):
        try:
            p = self._p(pid)
            out = p.dir / "out"
            meta = (out / "metadata.txt").read_text(encoding="utf-8") if (out / "metadata.txt").exists() else ""
            parts = {}
            if meta:
                parts["title"] = meta.split("TITLE:\n")[1].split("\n")[0].strip()
                parts["description"] = meta.split("DESCRIPTION:\n")[1].split("\nTAGS:")[0].strip()
                parts["tags"] = meta.split("TAGS:\n")[1].strip()
            qc = json.loads((out / "qc_report.json").read_text()) if (out / "qc_report.json").exists() else None
            thumbs = [_img(out / "thumbnails" / f"{n}.jpg") for n in "ABC"]
            sheet = next(iter(out.glob("*_Upload_Sheet.docx")), None) if out.exists() else None
            return _ok(
                meta=parts,
                qc=qc,
                preview=_img(out / "preview.jpg"),
                thumbs=[t for t in thumbs if t],
                thumbnail=_img(out / "thumbnail.jpg"),
                sheet=str(sheet) if sheet else None,
                files=p.public()["files"],
                folder=str(out),
            )
        except Exception as e:
            return _err(e)

    def open(self, pid, what="folder"):
        try:
            p = self._p(pid)
            out = p.dir / "out"
            target = {
                "folder": out if out.exists() else p.dir,
                "story": out / "story.mp4",
                "vertical": out / "story_vertical.mp4",
                "sheet": next(iter(out.glob("*_Upload_Sheet.docx")), out),
                "thumbnails": out / "thumbnails",
                "project": p.dir,
            }.get(what, p.dir)
            _open(target)
            return _ok()
        except Exception as e:
            return _err(e)

    def open_logs(self):
        _open(LOGS)
        return _ok()

    # ---------------------------------------------------------- templates
    def templates(self):
        return _ok(templates=tpl.list_all())

    def template_detail(self, tid):
        try:
            t = tpl.Template(tid)
            return _ok(
                template={
                    "id": t.id,
                    "meta": t.meta,
                    "builtin": t.builtin,
                    "path": str(t.dir),
                    "prompts": {k: t.prompt(k) for k in tpl.PROMPT_KEYS},
                }
            )
        except Exception as e:
            return _err(e)

    def save_template_prompt(self, tid, key, text):
        try:
            t = tpl.Template(tid)
            if t.builtin:
                return _err("Built-in templates are read-only. Duplicate it first, then edit your copy.")
            if key not in tpl.PROMPT_KEYS and key != "template.json":
                return _err("unknown prompt")
            if key == "template.json":
                json.loads(text)
                (t.dir / "template.json").write_text(text, encoding="utf-8")
            else:
                name = t.meta.get("prompts", {}).get(key, f"{key}.md")
                (t.dir / name).write_text(text, encoding="utf-8")
            return _ok()
        except Exception as e:
            return _err(e)

    def duplicate_template(self, tid, name):
        try:
            return _ok(**tpl.duplicate(tid, name or f"{tid} copy"), templates=tpl.list_all())
        except Exception as e:
            return _err(e)

    def delete_template(self, tid):
        try:
            tpl.delete(tid)
            return _ok(templates=tpl.list_all())
        except Exception as e:
            return _err(e)

    def import_template(self):
        try:
            import webview

            res = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=("Template (*.zip)",))
            if not res:
                return _ok(cancelled=True)
            info = tpl.import_zip(res[0])
            return _ok(imported=info, templates=tpl.list_all())
        except Exception as e:
            return _err(e)

    def export_template(self, tid):
        try:
            import webview

            res = self._window.create_file_dialog(webview.SAVE_DIALOG, save_filename=f"{tid}.zip")
            if not res:
                return _ok(cancelled=True)
            path = res if isinstance(res, str) else res[0]
            return _ok(path=tpl.export_zip(tid, path))
        except Exception as e:
            return _err(e)

    def open_template_folder(self, tid):
        try:
            _open(tpl.Template(tid).dir)
            return _ok()
        except Exception as e:
            return _err(e)

    # ---------------------------------------------------------- updates
    def check_update(self):
        self._update = updater.check()
        return _ok(update=self._update)

    def install_update(self):
        if not self._update or not self._update.get("available"):
            return _err("No update is available.")
        if self._jobs.busy():
            return _err("Wait until the current job finishes, then update.")
        info = self._update

        def run(job):
            job.set_stage("download update")
            path = updater.download_and_run(info, progress=lambda f: setattr(job, "progress", f))
            job.log(f"Installer started: {path}")
            if self._window and os.name == "nt":
                self._window.destroy()
            return {"installer": path}

        return self._start("update", None, run)

    # ---------------------------------------------------------- one-click story videos (v1.2)
    def auto_generate(self, params: dict):
        """Theme (optional), minutes 3-11, format, tone, voice, palette -> finished MP4 + package (background job)."""
        try:
            p = {
                "theme": (params.get("theme") or "").strip()[:200] or None,
                "target_minutes": max(3, min(11, int(params.get("minutes") or 3))),
                "format": params.get("format") if params.get("format") in ("long_16x9", "vertical_9x16", "both") else "long_16x9",
                "tone": params.get("tone") or None,
                "language": params.get("language") or "en",
                "palette_mode": params.get("palette") or "auto",
                "seed": int(params.get("seed") or __import__("time").time()) % 100000,
                "teasers": params.get("teasers", True) is not False,
            }
            if params.get("voice"):
                self._settings["voice"] = params["voice"]
                cfg.save(self._settings)
            pid = af.new_project(self._projects_dir(), p)
        except Exception as e:
            return _err(e)
        return self._start("auto", pid, af.run_job, dict(self._settings), self._projects_dir(), pid)

    def auto_resume(self, pid):
        """Continue (or re-render after edits) from the last finished stage."""
        try:
            af.project_dir(self._projects_dir(), pid)
        except Exception as e:
            return _err(e)
        return self._start("auto", pid, af.run_job, dict(self._settings), self._projects_dir(), pid)

    def auto_projects(self):
        return _ok(projects=af.list_projects(self._projects_dir()))

    def auto_project(self, pid):
        try:
            d = af.details(self._projects_dir(), pid)
            pk = d.get("package") or {}
            d["thumbs"] = [_img(Path(t)) for t in pk.get("thumbnails", [])]
            return _ok(project=d)
        except Exception as e:
            return _err(e)

    def auto_save(self, pid, edits: dict):
        try:
            return _ok(**af.save_edits(self._projects_dir(), pid, edits or {}))
        except Exception as e:
            return _err(e)

    def auto_delete(self, pid):
        try:
            af.delete_project(self._projects_dir(), pid)
            return _ok()
        except Exception as e:
            return _err(e)

    def auto_open(self, pid, what="output"):
        try:
            d = af.project_dir(self._projects_dir(), pid)
            target = {"output": d / "output", "project": d, "log": LOGS}.get(what, d)
            if what.startswith("file:"):
                target = d / "output" / Path(what[5:]).name
            _open(target if target.exists() else d)
            return _ok()
        except Exception as e:
            return _err(e)

    def auto_export(self, pid):
        """Copy the deliverables to a folder the user picks."""
        try:
            import shutil

            import webview

            res = self._window.create_file_dialog(webview.FOLDER_DIALOG)
            if not res:
                return _ok(path=None)
            d = af.project_dir(self._projects_dir(), pid)
            dest = Path(res[0]) / pid
            shutil.copytree(d / "output", dest, dirs_exist_ok=True)
            _open(dest)
            return _ok(path=str(dest))
        except Exception as e:
            return _err(e)

    def auto_import_analytics(self, pid):
        try:
            import webview

            res = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=("CSV files (*.csv)",))
            if not res:
                return _ok(result=None)
            return _ok(result=af.import_analytics(self._projects_dir(), pid, Path(res[0])))
        except Exception as e:
            return _err(e)

    def voice_preview(self, voice_id, lang="en"):
        """A five-second sample as a data URL the window can play."""
        try:
            from engine.auto.voice import preview

            from .paths import LOCAL

            if not voice.ready():
                return _err("Download the voices first (Settings > Voices).")
            wav = preview(voice_id, lang, self._settings, LOCAL / "cache" / "voice_preview")
            return _ok(audio="data:audio/wav;base64," + base64.b64encode(wav.read_bytes()).decode())
        except Exception as e:
            return _err(e)

    def pick_folder(self):
        try:
            import webview

            res = self._window.create_file_dialog(webview.FOLDER_DIALOG)
            return _ok(path=res[0] if res else None)
        except Exception as e:
            return _err(e)
