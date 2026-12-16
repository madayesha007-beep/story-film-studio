"""Story Film Studio entry point (also the PyInstaller entry).

StoryFilmStudio.exe              open the app window
StoryFilmStudio.exe --selftest   headless check used by the build pipeline (voice + a short render)
"""

from __future__ import annotations

import multiprocessing
import os
import sys


def main():
    multiprocessing.freeze_support()  # required for render workers in the frozen Windows app
    from studio.paths import LOGS, UI_DIR, setup_environment

    setup_environment()  # must run before the engine is imported (cache + ffmpeg paths)
    if sys.stdout is None or sys.stderr is None:  # windowed .exe has no console: keep output in a log file
        name = "selftest_auto.log" if "--selftest-auto" in sys.argv else "selftest.log" if "--selftest" in sys.argv else "app.log"
        f = open(LOGS / name, "w", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or f
        sys.stderr = sys.stderr or f
    if "--selftest-auto" in sys.argv:
        from studio.selftest import run_auto

        sys.exit(run_auto(sys.argv))
    if "--selftest" in sys.argv:
        from studio.selftest import run

        sys.exit(run(sys.argv))
    import webview

    from studio import APP_NAME, __version__
    from studio.api import Api

    api = Api()
    win = webview.create_window(
        f"{APP_NAME} {__version__}",
        str(UI_DIR / "index.html"),
        js_api=api,
        width=1320,
        height=860,
        min_size=(1100, 720),
        background_color="#0e0e12",
    )
    api._window = win
    webview.start(debug=bool(os.environ.get("STORY_FILM_DEBUG")))


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    if root not in sys.path:
        sys.path.insert(0, root)
    main()
