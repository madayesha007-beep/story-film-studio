"""Background jobs so the window never freezes: log lines, live text, stage, progress, cancel."""

from __future__ import annotations

import threading
import time
import traceback
import uuid
from collections import deque

from engine.common import FilmError

from .llm import LLMError


class Job:
    def __init__(self, kind: str, project_id: str | None):
        self.id = uuid.uuid4().hex[:10]
        self.kind = kind
        self.project_id = project_id
        self.status = "running"
        self.stage = ""
        self.progress = None
        self.lines = deque(maxlen=600)
        self.live = ""
        self.result = None
        self.error = None
        self.cancel = threading.Event()
        self.started = time.time()
        self.finished = None
        self.paste = None  # copy & paste mode: {"prompt": ..., "fresh": bool, "n": count}
        self._paste_cb = None
        self._paste_n = 0
        self.extra = {}  # job-specific live data for the UI (e.g. per-stage progress)

    def log(self, msg):
        for line in str(msg).splitlines() or [""]:
            self.lines.append(line)

    def text(self, chunk):
        self.live += chunk
        if len(self.live) > 60000:
            self.live = self.live[-60000:]

    def wait_for_paste(self, prompt, callback, fresh_chat=True):
        self._paste_n += 1
        self._paste_cb = callback
        self.paste = {"prompt": prompt, "fresh": bool(fresh_chat), "n": self._paste_n, "chars": len(prompt)}

    def end_paste(self):
        self.paste = None
        self._paste_cb = None

    def submit_paste(self, text):
        cb = self._paste_cb
        if not cb:
            return False
        cb(text)
        return True

    def set_stage(self, name):
        self.stage = name
        self.progress = None

    def snapshot(self, since=0):
        lines = list(self.lines)
        return {
            "id": self.id,
            "kind": self.kind,
            "project_id": self.project_id,
            "status": self.status,
            "stage": self.stage,
            "progress": self.progress,
            "log": lines[since:],
            "log_count": len(lines),
            "live": self.live[-4000:],
            "result": self.result,
            "error": self.error,
            "elapsed": round((self.finished or time.time()) - self.started),
            "paste": self.paste,
            "extra": self.extra,
        }


class JobManager:
    def __init__(self, error_log=None):
        self.jobs = {}
        self.lock = threading.Lock()
        self.error_log = error_log

    def start(self, kind, project_id, fn, *args):
        """fn(job, *args) -> result (JSON-safe)."""
        with self.lock:
            for j in self.jobs.values():
                if j.status == "running" and j.project_id == project_id and project_id is not None:
                    raise RuntimeError("This film is already busy. Wait for the current step or cancel it.")
            job = Job(kind, project_id)
            self.jobs[job.id] = job

        def run():
            try:
                job.result = fn(job, *args)
                job.status = "cancelled" if job.cancel.is_set() else "done"
            except (FilmError, LLMError, RuntimeError, ValueError) as e:
                job.status = "cancelled" if job.cancel.is_set() else "error"
                job.error = str(e)
                job.log(f"ERROR: {e}")
            except Exception as e:  # unexpected: keep the trace in the log file
                job.status = "error"
                job.error = f"Unexpected error: {e}"
                tb = traceback.format_exc()
                job.log(tb)
                if self.error_log:
                    try:
                        with open(self.error_log, "a", encoding="utf-8") as f:
                            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + tb + "\n")
                    except OSError:
                        pass
            finally:
                job.finished = time.time()

        threading.Thread(target=run, daemon=True, name=f"job-{kind}").start()
        return job.id

    def get(self, job_id):
        return self.jobs.get(job_id)

    def busy(self):
        return [j.snapshot() for j in self.jobs.values() if j.status == "running"]
