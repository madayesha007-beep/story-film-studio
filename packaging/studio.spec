# PyInstaller spec for Story Film Studio (Windows, one-folder build).
# Build:  pyinstaller packaging/studio.spec --noconfirm   (run from the repository root)
import os
from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
datas, binaries, hidden = [], [], []
for pkg in ("kokoro_onnx", "espeakng_loader", "phonemizer", "language_tags", "segments", "csvw",
            "onnxruntime", "soundfile", "webview", "docx", "anthropic", "pythonnet", "clr_loader",
            "proxy_tools", "bottle", "truststore", "certifi", "edge_tts", "aiohttp", "arabic_reshaper", "bidi"):
    try:
        d, b, h = collect_all(pkg)
        datas += d; binaries += b; hidden += h
    except Exception as e:  # a package missing from this environment is reported, not fatal
        print(f"collect_all({pkg}) skipped: {e}")
hidden += collect_submodules("engine") + collect_submodules("studio")
for folder in ("ui", "templates", "assets", "reference"):
    datas.append((os.path.join(ROOT, folder), folder))
datas.append((os.path.join(ROOT, "engine", "auto", "data"), os.path.join("engine", "auto", "data")))
if os.path.isdir(os.path.join(ROOT, "ffmpeg")):
    datas.append((os.path.join(ROOT, "ffmpeg"), "ffmpeg"))
us = os.path.join(ROOT, "studio", "update_source.json")
if os.path.exists(us):
    datas.append((us, "studio"))

a = Analysis([os.path.join(ROOT, "studio", "main.py")], pathex=[ROOT], binaries=binaries, datas=datas,
             hiddenimports=hidden, excludes=["tkinter", "matplotlib", "IPython", "pytest"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="StoryFilmStudio", console=False,
          icon=os.path.join(ROOT, "packaging", "app.ico"), upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="StoryFilmStudio", upx=False)
