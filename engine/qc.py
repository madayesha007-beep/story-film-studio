"""Quality checks, contact sheet, thumbnail and YouTube metadata."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw

from . import draw
from .common import BG, fmt_time, font, font_latin
from .render import Renderer


def contact_sheet(plan, out_path: Path, n=16, vertical=False):
    dur = plan["duration"]
    W, H = (480, 270) if not vertical else (270, 480)
    R = Renderer(plan, W, H, vertical)
    cols = 4
    rows = (n + cols - 1) // cols
    pad = 26
    sheet = Image.new("RGB", (cols * W, rows * (H + pad)), (0, 0, 0))
    d = ImageDraw.Draw(sheet)
    f = font_latin("caption", 16)
    times = [dur * (i + 0.5) / n for i in range(n)]
    for i, t in enumerate(times):
        im = R.frame(t)
        x, y = (i % cols) * W, (i // cols) * (H + pad)
        sheet.paste(im, (x, y + pad))
        _, seg = R.seg_at(t)
        label = seg.get("scene", {}).get("id") if seg["kind"] == "scene" else seg["type"] + " card"
        d.text((x + 6, y + 4), f"{fmt_time(t)}  {label}", font=f, fill=(220, 220, 220))
    sheet.save(out_path, quality=88)
    return times


def check_question_no_glow(plan, W=1920, H=1080):
    """Render the final question and verify the key word is solid: no coloured halo around it."""
    R = Renderer(plan, W, H)
    q = [s for s in plan["segments"] if s["kind"] == "card" and s["type"] == "question"][0]
    t = q["t0"] + 2.5
    img = R.frame(t)
    arr = np.asarray(img).astype(np.int16)
    boxes = getattr(R, "key_boxes", [])
    if not boxes:
        return False, "key word not found on the question card"
    cols = [np.array(plan["color"], np.int16)] + ([np.array(plan["color2"], np.int16)] if plan.get("color2") else [])
    worst = 0
    for x0, y0, x1, y1 in boxes:
        ring = []
        for g in range(4, 16):
            for xa, ya, xb, yb in (
                (x0 - g, y0 - g, x1 + g, y0 - g + 1),
                (x0 - g, y1 + g - 1, x1 + g, y1 + g),
                (x0 - g, y0, x0 - g + 1, y1),
                (x1 + g - 1, y0, x1 + g, y1),
            ):
                xa, xb = max(0, xa), min(W, xb)
                ya, yb = max(0, ya), min(H, yb)
                if xb > xa and yb > ya:
                    ring.append(arr[ya:yb, xa:xb].reshape(-1, 3))
        px = np.concatenate(ring)
        sat = px.max(1) - px.min(1)
        near = np.min([np.abs(px - c).sum(1) for c in cols], axis=0)
        tinted = (sat > 18) & (near < np.abs(px - np.array(BG)).sum(1) + 40)
        worst = max(worst, int(tinted.sum()))
    ok = worst <= 3
    return ok, f"{worst} tinted pixels around the key word (0 = clean solid text)"


def silence_gaps(audio, thresh_db=-55.0, min_len=2.0):
    mono = audio.mean(axis=1) if audio.ndim == 2 else audio
    hop = 4800
    m = len(mono) // hop
    rms = np.sqrt(np.mean(mono[: m * hop].reshape(m, hop) ** 2, axis=1) + 1e-12)
    quiet = 20 * np.log10(rms) < thresh_db
    gaps, start = [], None
    for i, q in enumerate(quiet):
        if q and start is None:
            start = i
        if not q and start is not None:
            if (i - start) * 0.1 >= min_len:
                gaps.append((start * 0.1, i * 0.1))
            start = None
    if start is not None and (m - start) * 0.1 >= min_len:
        gaps.append((start * 0.1, m * 0.1))
    return gaps


def run(plan, out_dir: Path, master_path: Path, loudness: dict, vertical=False, log=print):
    report = {"checks": [], "failures": []}

    def check(name, ok, detail):
        report["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            report["failures"].append(f"{name}: {detail}")

    dur = plan["duration"]
    tgt = plan.get("target_minutes")
    if tgt:
        diff = dur - tgt * 60
        check(
            "duration",
            abs(diff) <= 10 if tgt >= 3 else abs(diff) <= max(10, tgt * 60 * 0.25),
            f"{fmt_time(dur)} vs target {tgt} min ({diff:+.0f}s)",
        )
    caps = plan["captions"]
    overl = sum(1 for a, b in zip(caps, caps[1:]) if b["t0"] < a["t1"] - 0.01)
    check("captions", overl == 0 and all(len(c["lines"]) <= 2 for c in caps), f"{len(caps)} captions, {overl} overlaps")
    words = sum(len(c["text"].split()) for c in plan["voice_clips"] if c["kind"] == "narration")
    check("narration", words > 0, f"{words} words, {words / max(dur / 60, 0.01):.0f} words/min overall")
    check("loudness", abs(loudness["lufs"] + 14) <= 0.6, f"{loudness['lufs']:.1f} LUFS integrated (target -14)")
    check("true_peak", (loudness["true_peak"] or -99) <= -0.95, f"{loudness['true_peak']:.1f} dBTP (ceiling -1.0)")
    audio, sr = sf.read(master_path, dtype="float32")
    gaps = silence_gaps(audio)
    check("no_dead_air", not gaps, "none" if not gaps else ", ".join(f"{fmt_time(a)}-{fmt_time(b)}" for a, b in gaps))
    clip = float(np.max(np.abs(audio)))
    check("no_clipping", clip < 0.999, f"sample peak {20 * np.log10(max(clip, 1e-9)):.2f} dBFS")
    ok, detail = check_question_no_glow(plan)
    check("question_key_word_solid", ok, detail)
    counts = {}
    for e in plan["events"]:
        counts[e["name"]] = counts.get(e["name"], 0) + 1
    report["sfx_counts"] = dict(sorted(counts.items()))
    check("sound_effects", sum(counts.values()) > 0, f"{sum(counts.values())} synced effects of {len(counts)} kinds")
    # glow arc per chapter
    arc = []
    for s in plan["segments"]:
        if s["kind"] == "scene":
            kf = s["scene"]["glow_kf"]
            arc.append({"scene": s["scene"]["id"], "start": kf[0][1], "end": kf[-1][1]})
    report["glow_arc"] = arc
    sheet = out_dir / "preview.jpg"
    contact_sheet(plan, sheet, vertical=vertical)
    report["preview"] = str(sheet)
    report["duration"] = fmt_time(dur)
    report["loudness"] = loudness
    (out_dir / "qc_report.json").write_text(json.dumps(report, indent=2))
    for c in report["checks"]:
        log(f"  [{'OK' if c['ok'] else 'FAIL'}] {c['name']}: {c['detail']}")
    return report


def thumbnail(plan, out_path: Path):
    th = plan.get("thumbnail") or {}
    scenes = [s for s in plan["segments"] if s["kind"] == "scene"]
    seg = next((s for s in scenes if s["scene"]["id"] == th.get("scene")), None)
    if seg is None:
        seg = max(scenes, key=lambda s: max(k[1] for k in s["scene"]["glow_kf"]))
    t = seg["t0"] + (seg["t1"] - seg["t0"]) * float(th.get("at", 0.5))
    p = copy.deepcopy(plan)
    p["captions"] = []
    for s in p["segments"]:
        if s["kind"] == "scene":
            s["scene"]["lines"] = []
            s["scene"]["glow_kf"] = [[k[0], min(1.0, max(0.75, k[1] + 0.3))] for k in s["scene"]["glow_kf"]]
    W, H = 1280, 720
    R = Renderer(p, W, H)
    img = R.frame(t)
    text = (th.get("text") or plan["title"]).upper()
    key = (th.get("key") or "").upper()
    f = font(plan["language"], "title", int(H * 0.16))
    lines = draw.wrap(text, f, W * 0.9, 2)
    y = H * 0.06
    color = (tuple(plan["color"]), tuple(plan["color2"])) if plan.get("color2") else tuple(plan["color"])
    for ln in lines:
        parts = []
        ws = ln.split()
        for i, w in enumerate(ws):
            parts.append((w + (" " if i < len(ws) - 1 else ""), color if key and w.strip("?!.,") == key else (255, 255, 255)))
        draw.draw_rich_line(img, parts, f, W / 2, y, stroke=8)
        y += f.size * 1.08
    img.save(out_path, quality=92)
    return out_path


def metadata(plan, out_path: Path):
    yt = plan.get("youtube") or {}
    title = yt.get("title") or plan["title"]
    lines = [f"TITLE:\n{title[:100]}", "", "DESCRIPTION:"]
    lines.append(yt.get("description", "").strip())
    lines.append("")
    lines.append("Chapters:")
    marks = plan["chapters"]
    for i, m in enumerate(marks):
        t = 0.0 if i == 0 else m["t"]
        name = m["title"] if m.get("chapter") is None else f"Chapter {m['chapter']}: {m['title']}"
        lines.append(f"{fmt_time(t)} {name}")
    q = [s for s in plan["segments"] if s["kind"] == "card" and s["type"] == "question"][0]
    lines.append(f"{fmt_time(q['t0'])} {plan['question']['text']}")
    lines.append("")
    lines.append("Created by KHANOO — AI Video Creation Tutorials.")
    lines.append("")
    tags = yt.get("tags", [])
    lines.append("TAGS:\n" + ", ".join(tags))
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path
