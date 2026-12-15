"""Templates: a folder with template.json + prompt files (Markdown with {{PLACEHOLDERS}}).

Built-in templates ship with the app (updated with every app update). User templates live in
AppData/StoryFilmStudio/templates and override a built-in one with the same id. A user template
may contain only some prompt files; the rest fall back to the base template ("heartbreak-story").
"""

from __future__ import annotations

import json
import re
import shutil
import zipfile
from pathlib import Path

from .paths import BUILTIN_TEMPLATES, RES, USER_TEMPLATES

BASE_ID = "heartbreak-story"
PROMPT_KEYS = ("system", "ideas", "outline", "script", "timeline", "change", "resize")


class TemplateError(Exception):
    pass


def _read_json(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise TemplateError(f"{p}: {e}")


def _dirs():
    seen = {}
    for root, builtin in ((BUILTIN_TEMPLATES, True), (USER_TEMPLATES, False)):
        if not root.exists():
            continue
        for d in sorted(root.iterdir()):
            if (d / "template.json").exists():
                seen[d.name] = (d, builtin)  # user templates override built-in ones
    return seen


def list_all() -> list:
    out = []
    for tid, (d, builtin) in _dirs().items():
        try:
            t = _read_json(d / "template.json")
        except TemplateError:
            continue
        out.append(
            {
                "id": tid,
                "name": t.get("name", tid),
                "description": t.get("description", ""),
                "version": t.get("version", 1),
                "author": t.get("author", ""),
                "builtin": builtin,
                "path": str(d),
                "minutes": t.get("minutes", {}),
                "vertical": t.get("vertical", False),
            }
        )
    out.sort(key=lambda x: (not x["builtin"], x["name"].lower()))
    return out


class Template:
    def __init__(self, tid: str):
        dirs = _dirs()
        if tid not in dirs:
            raise TemplateError(f"template '{tid}' not found")
        self.dir, self.builtin = dirs[tid]
        self.id = tid
        self.meta = _read_json(self.dir / "template.json")
        self.base = dirs.get(BASE_ID, (BUILTIN_TEMPLATES / BASE_ID, True))[0]

    def setting(self, key, default=None):
        return self.meta.get(key, default)

    def prompt(self, key: str) -> str:
        name = self.meta.get("prompts", {}).get(key, f"{key}.md")
        for d in (self.dir, self.base):
            p = d / name
            if p.exists():
                return p.read_text(encoding="utf-8")
        raise TemplateError(f"template '{self.id}' has no '{key}' prompt")

    def render(self, key: str, **vals) -> str:
        text = self.prompt(key)

        def sub(m):
            k = m.group(1)
            return str(vals[k]) if k in vals else m.group(0)

        return re.sub(r"\{\{([A-Z_]+)\}\}", sub, text)

    def system_prompt(self, channel: str, reference: bool = True) -> str:
        """Stable system prompt (cached): template rules + (for planning steps) the engine's timeline reference."""
        if not reference:
            return self.render("system", CHANNEL=channel)
        ref = (RES / "reference" / "timeline.md").read_text(encoding="utf-8")
        example = (RES / "reference" / "example_timeline.json").read_text(encoding="utf-8")
        return (
            self.render("system", CHANNEL=channel)
            + "\n\n# ENGINE REFERENCE (what the renderer can do)\n\n"
            + ref
            + "\n\n# WORKING EXAMPLE timeline.json (short)\n\n```json\n"
            + example
            + "\n```\n"
        )


def _safe_id(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "template"


def duplicate(tid: str, new_name: str) -> dict:
    src = Template(tid)
    nid = _safe_id(new_name)
    dst = USER_TEMPLATES / nid
    i = 2
    while dst.exists() or (BUILTIN_TEMPLATES / nid).exists():
        nid = f"{_safe_id(new_name)}-{i}"
        dst = USER_TEMPLATES / nid
        i += 1
    shutil.copytree(src.dir, dst)
    for key in PROMPT_KEYS:  # make the copy self-contained and editable
        name = src.meta.get("prompts", {}).get(key, f"{key}.md")
        if not (dst / name).exists():
            (dst / name).write_text(src.prompt(key), encoding="utf-8")
    meta = dict(src.meta, id=nid, name=new_name, author=src.meta.get("author", ""), version=1)
    (dst / "template.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"id": nid, "path": str(dst)}


def import_zip(zip_path: str) -> dict:
    zp = Path(zip_path)
    with zipfile.ZipFile(zp) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        tj = [n for n in names if n.split("/")[-1] == "template.json"]
        if not tj:
            raise TemplateError("this .zip has no template.json")
        prefix = tj[0][: -len("template.json")]
        meta = json.loads(z.read(tj[0]).decode("utf-8"))
        nid = _safe_id(meta.get("id") or meta.get("name") or zp.stem)
        dst = USER_TEMPLATES / nid
        tmp = USER_TEMPLATES / (nid + ".importing")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        for n in names:
            if not n.startswith(prefix):
                continue
            rel = Path(n[len(prefix) :])
            if rel.is_absolute() or ".." in rel.parts:
                raise TemplateError(f"unsafe path in zip: {n}")
            if rel.suffix.lower() not in (".json", ".md", ".txt", ".png", ".jpg"):
                continue
            out = tmp / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(z.read(n))
    meta["id"] = nid
    (tmp / "template.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    shutil.rmtree(dst, ignore_errors=True)
    tmp.rename(dst)
    return {"id": nid, "name": meta.get("name", nid)}


def export_zip(tid: str, out_path: str) -> str:
    t = Template(tid)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in t.dir.rglob("*"):
            if f.is_file():
                z.write(f, Path(tid) / f.relative_to(t.dir))
    return out_path


def delete(tid: str) -> None:
    d = USER_TEMPLATES / tid
    if not d.exists():
        raise TemplateError("only your own templates can be deleted")
    shutil.rmtree(d)
