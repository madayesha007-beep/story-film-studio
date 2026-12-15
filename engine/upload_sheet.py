"""Word upload sheet: title, description + chapters, tags, A/B/C thumbnails, upload settings, best time."""
from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

GREY = RGBColor(0x80, 0x80, 0x80)

SETTINGS = [("Audience", "No, it's not made for kids"), ("Age restriction", "No, don't restrict"),
            ("Paid promotion", "No"), ("AI use", "No"), ("Automatic chapters", "On"),
            ("Featured places", "Off"), ("Automatic concepts", "Off"),
            ("Caption certification", "None"), ("License", "Standard YouTube License"),
            ("Allow embedding", "On"), ("Publish to subscriptions feed", "On"),
            ("Shorts remixing", "Allow video and audio remixing")]


def _slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_") or "film"


def write_upload_sheet(plan, out_dir: Path) -> Path:
    out_dir = Path(out_dir)
    meta = (out_dir / "metadata.txt").read_text(encoding="utf-8")
    title = meta.split("TITLE:\n")[1].split("\n")[0].strip()
    desc = meta.split("DESCRIPTION:\n")[1].split("\nTAGS:")[0].strip()
    tags = meta.split("TAGS:\n")[1].strip()
    d = Document()
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(11)
    d.add_heading(f"{plan['title']} — YouTube Upload Sheet", 0)
    lang = {"en": "English", "en-gb": "English (UK)", "hi": "Hindi", "ur": "Urdu"}.get(plan.get("language", "en"), "English")
    m, s = divmod(int(round(plan["duration"])), 60)
    p = d.add_paragraph(f"Video: out/story.mp4 · {m}:{s:02d} · {lang}")
    p.runs[0].italic = True
    d.add_heading("1. Title", 1)
    d.add_paragraph(title).runs[0].bold = True
    d.add_paragraph(f"{len(title)} characters").runs[0].font.color.rgb = GREY
    d.add_heading("2. Description", 1)
    d.add_paragraph("Copy everything in this section into the YouTube description. The timestamps become chapters.").runs[0].italic = True
    for line in desc.split("\n"):
        d.add_paragraph(line).paragraph_format.space_after = Pt(0)
    d.add_heading("3. Tags", 1)
    d.add_paragraph(tags)
    d.add_paragraph(f"{len(tags)} / 500 characters").runs[0].font.color.rgb = GREY
    specs = plan.get("thumbnails") or []
    tdir = out_dir / "thumbnails"
    if specs and tdir.exists():
        d.add_heading("4. Thumbnails (Test & Compare)", 1)
        tb = d.add_table(rows=1, cols=4)
        tb.style = "Light Grid Accent 1"
        for c, v in zip(tb.rows[0].cells, ["Variant", "Headline", "Card", "Key word"]):
            c.text = v
        for i, sp in enumerate(specs[:3]):
            card = sp.get("card") or {}
            row = tb.add_row().cells
            row[0].text = "ABC"[i]
            row[1].text = sp.get("text", "")
            row[2].text = f"{card.get('type', '')}: {card.get('title', '')} {card.get('text', '')}".strip(": ")
            row[3].text = sp.get("key", "")
        for i in range(min(3, len(specs))):
            img = tdir / f"{'ABC'[i]}.jpg"
            if img.exists():
                d.add_paragraph(f"Thumbnail {'ABC'[i]}").runs[0].bold = True
                d.add_picture(str(img), width=Inches(5.5))
    d.add_heading("5. Upload Settings", 1)
    tb = d.add_table(rows=1, cols=2)
    tb.style = "Light Grid Accent 1"
    tb.rows[0].cells[0].text, tb.rows[0].cells[1].text = "Setting", "Choice"
    for k, v in SETTINGS + [("Video language", lang)]:
        row = tb.add_row().cells
        row[0].text, row[1].text = k, v
    d.add_heading("6. Best Upload Time (US audience)", 1)
    d.add_paragraph("Friday or Sunday, 2:00 PM US Eastern = 1:00 PM Mexico City = 12:00 AM Pakistan = 12:30 AM India. "
                    "From mid-March to early November (US daylight time) it is one hour earlier outside the US. "
                    "Use Schedule in YouTube Studio and leave Premiere unticked.")
    f = d.add_paragraph("Created by KHANOO — AI Video Creation Tutorials.")
    f.alignment = WD_ALIGN_PARAGRAPH.CENTER
    f.runs[0].italic = True
    path = out_dir / f"{_slug(plan['title'])}_Upload_Sheet.docx"
    d.save(path)
    return path
