"""Acceptance checks on a finished project (spec 13), measured on the real files, not on the plan alone."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import numpy as np

from ..common import SR, ffmpeg_bin, proc_kwargs


def ffprobe(path: Path) -> dict:
    exe = ffmpeg_bin("ffprobe")
    r = subprocess.run(
        [exe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True,
        text=True,
        **proc_kwargs(),
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


def faststart(path: Path) -> bool:
    """True when the moov atom comes before mdat (playback starts before the whole file downloads)."""
    with open(path, "rb") as f:
        pos = 0
        size = Path(path).stat().st_size
        while pos < size:
            f.seek(pos)
            hdr = f.read(16)
            if len(hdr) < 8:
                return False
            n = int.from_bytes(hdr[:4], "big")
            kind = hdr[4:8]
            if n == 1:
                n = int.from_bytes(hdr[8:16], "big")
            if kind == b"moov":
                return True
            if kind == b"mdat":
                return False
            if n < 8:
                return False
            pos += n
    return False


def loudness(path: Path) -> dict:
    r = subprocess.run(
        [ffmpeg_bin(), "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
        **proc_kwargs(),
    )
    tail = r.stderr[r.stderr.rfind("Summary:") :]
    i = float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1))
    r2 = subprocess.run(
        [
            ffmpeg_bin(),
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-af",
            "loudnorm=I=-14:TP=-1:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        **proc_kwargs(),
    )
    js = json.loads(r2.stderr[r2.stderr.rfind("{") : r2.stderr.rfind("}") + 1])
    return {
        "ebur128_I": i,
        "ebur128_true_peak": tp,
        "loudnorm_input_i": float(js["input_i"]),
        "loudnorm_input_tp": float(js["input_tp"]),
    }


def decode(path: Path, t0=0.0, dur=None) -> np.ndarray:
    cmd = [ffmpeg_bin(), "-loglevel", "error", "-ss", f"{t0:.3f}", "-i", str(path)]
    if dur:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True, **proc_kwargs())
    return np.frombuffer(r.stdout, np.float32)


def speech_onset(x: np.ndarray, search_from: float, search_to: float) -> float | None:
    """Time (s, from the start of x) where speech energy (300-3400 Hz) rises sharply inside the window."""
    from scipy.signal import butter, sosfilt

    sos = butter(4, [300, 3400], btype="band", fs=SR, output="sos")
    y = sosfilt(sos, x)
    hop = int(0.005 * SR)
    n = len(y) // hop
    e = np.sqrt(np.mean(y[: n * hop].reshape(n, hop) ** 2, axis=1)) + 1e-9
    db = 20 * np.log10(e)
    a, b = int(search_from / 0.005), int(search_to / 0.005)
    # first frame where 30 ms of speech-band energy sits 9 dB above the quietest 100 ms before it
    for k in range(max(a, 20), min(b, n - 6)):
        floor = np.percentile(db[max(0, k - 24) : k], 20)
        if db[k : k + 6].min() - floor >= 9:
            return k * 0.005
    return None


def caption_drift(project: Path, mp4: Path, plan: dict, n=3) -> list[dict]:
    """Caption start vs real speech onset in the final audio, at n points (25/50/75 %), on sentence starts."""
    starts = sorted({c["t"] for c in plan["voice_clips"] if c["kind"] == "narration"})
    caps = {round(c["t0"], 3): c for c in plan["captions"]}
    out = []
    for frac in [0.25, 0.5, 0.75][:n]:
        target = plan["duration"] * frac
        t = min(starts, key=lambda s: abs(s - target))
        # the clip with a gap before it is easiest to measure: move forward to a start preceded by >= 0.3 s pause
        idx = starts.index(t)
        cap = min((c for k, c in caps.items() if t - 0.1 <= k <= t + 0.6), key=lambda c: c["t0"], default=None)
        x = decode(mp4, max(0.0, t - 1.0), 2.0)
        on = speech_onset(x, 0.8, 1.6)  # the previous sentence ends >= 0.35 s before this one starts
        real = (max(0.0, t - 1.0) + on) if on is not None else None
        out.append(
            {
                "at": round(frac, 2),
                "caption_t0": round(cap["t0"], 3) if cap else None,
                "clip_t": round(t, 3),
                "speech_onset": round(real, 3) if real is not None else None,
                "drift_ms": round((real - cap["t0"]) * 1000) if (real is not None and cap) else None,
                "index": idx,
            }
        )
    return out


def verify(project: Path, target_minutes: float | None = None) -> dict:
    project = Path(project)
    plan = json.loads((project / "4_timeline" / "plan.json").read_text())
    story = json.loads((project / "1_story" / "story.json").read_text(encoding="utf-8"))
    res = {"project": project.name, "title": story["title"], "files": {}}
    T = (target_minutes or story.get("target_minutes") or plan.get("target_minutes")) * 60.0
    for mp4 in sorted((project / "7_encode").glob("final_*.mp4")):
        pr = ffprobe(mp4)
        v = next(s for s in pr["streams"] if s["codec_type"] == "video")
        a = next(s for s in pr["streams"] if s["codec_type"] == "audio")
        dur = float(pr["format"]["duration"])
        loud = loudness(mp4)
        drift = caption_drift(project, mp4, plan)
        x = decode(mp4, 0.0, 3.0)
        on = speech_onset(x, 0.05, 1.5)
        res["files"][mp4.name] = {
            "video": {
                "codec": v["codec_name"],
                "profile": v.get("profile"),
                "pix_fmt": v["pix_fmt"],
                "size": f"{v['width']}x{v['height']}",
                "fps": v.get("r_frame_rate"),
            },
            "audio": {
                "codec": a["codec_name"],
                "sample_rate": int(a["sample_rate"]),
                "channels": a.get("channels"),
                "bit_rate": int(a.get("bit_rate", 0) or 0),
            },
            "faststart": faststart(mp4),
            "duration": round(dur, 2),
            "duration_off": round(dur / T - 1, 4),
            "loudness": loud,
            "caption_drift": drift,
            "voice_starts_at": round(on, 3) if on is not None else None,
        }
    segs = plan["segments"]
    caps = plan["captions"]
    hook = story["beats"][0]["narration"]
    first_cap = caps[0] if caps else {}
    voiced_beats = {b["id"] for b in plan.get("story_beats", []) if b["t1"] > b["t0"]}
    vj = project / "3_voice" / "voice.json"
    vinfo = json.loads(vj.read_text()) if vj.exists() else {}
    res["checks"] = {
        "hook_caption_in_first_3s": bool(first_cap)
        and first_cap["t0"] <= 3.0
        and " ".join(first_cap["lines"]).split()[0] in hook,
        "first_caption_t0": first_cap.get("t0"),
        "last_two_cards": [s["type"] for s in segs[-2:]],
        "question_ends_with_q": plan["question"]["text"].strip().endswith("?"),
        "question": plan["question"]["text"],
        "beats_voiced": f"{len(voiced_beats)}/{len(story['beats'])}",
        "voice_failures": [w for w in vinfo.get("warnings", []) if "could not voice" in w],
        "anchor_in_payoff": story["anchor"]["text"].lower()
        in " ".join(b["narration"] for b in story["beats"] if b["act"] == "payoff").lower(),
    }
    la = project / "4_timeline" / "lint_audio.json"
    if la.exists():
        rep = json.loads(la.read_text())
        res["lint_audio"] = {
            "passed": rep["passed"],
            "failed": [c["name"] + ": " + c["detail"] for c in rep["checks"] if not c["ok"]],
        }
    pk = project / "8_package" / "package.json"
    if pk.exists():
        p = json.loads(pk.read_text(encoding="utf-8"))
        res["package"] = {
            "titles": len(p["titles"]),
            "tags": len(p["tags"]),
            "question_variants": len(p["question_variants"]),
            "thumbnails": [Path(x).name for x in p["thumbnails"]],
            "shorts": [],
        }
        for s in p.get("shorts", []):
            pr = ffprobe(Path(s))
            v = next(x for x in pr["streams"] if x["codec_type"] == "video")
            res["package"]["shorts"].append(
                {
                    "file": Path(s).name,
                    "duration": round(float(pr["format"]["duration"]), 1),
                    "size": f"{v['width']}x{v['height']}",
                }
            )
    (project / "verify.json").write_text(json.dumps(res, indent=1))
    return res
