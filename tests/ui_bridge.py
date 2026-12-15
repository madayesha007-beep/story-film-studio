"""Serve the real UI + real backend over HTTP so the window can be screenshot in a browser (dev/test only)."""

import json
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from studio.paths import UI_DIR, setup_environment

setup_environment()
os.environ["STORY_FILM_CACHE"] = os.environ.get("REAL_CACHE", os.environ["STORY_FILM_CACHE"])
import importlib

import engine.common as ec

importlib.reload(ec)
from studio.api import Api

api = Api()


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(UI_DIR), **k)

    def log_message(self, *a):
        pass

    def do_POST(self):
        name = self.path.split("/api/")[1]
        args = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"[]")
        try:
            res = getattr(api, name)(*args)
        except Exception as e:
            res = {"ok": False, "error": str(e)}
        body = json.dumps(res).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
