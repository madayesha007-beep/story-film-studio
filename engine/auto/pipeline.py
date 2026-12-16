"""One-click pipeline (spec 3): theme -> finished, upload-ready MP4 + package. Checkpointed and resumable.

projects/<id>/
  1_story/     story.json                      (writer + linter rewrites)
  2_lint/      lint.json                       (retention report on the written story)
  3_voice/     clips/*.wav + voice.json        (every sentence voiced, -16 LUFS, word timings)
  4_timeline/  timeline.json, plan.json, tuning.json, lint_audio.json (timed from the REAL audio)
  5_video/     <format>/chunks/*.mp4 (content-hashed, reused on resume) + video.mp4
  6_audio/     master.wav, loudness.json
  7_encode/    final_16x9.mp4 / final_9x16.mp4
  8_package/   package.json, thumbnail_A.png, thumbnail_B.png, subtitles.srt, shorts/, sources_and_licenses.txt
  output/      the deliverables, ready to upload
Each stage writes done.json with the hash of its inputs; a restart skips every stage whose hash still matches.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from .. import mix, render
from ..common import FPS, SR, FilmError, default_workers, ffmpeg_bin, fmt_time, proc_kwargs
from . import lint as L
from .builder import build_timeline
from .similarity import History
from .story import StoryError, ai_story, offline_story, params_of
from .voice import make_chain

STAGES = ["story", "lint", "voice", "timeline", "video", "audio", "encode", "package"]
STAGE_DIRS = {s: f"{i + 1}_{s}" for i, s in enumerate(STAGES)}
FORMATS = {
    "long_16x9": [("16x9", 1920, 1080, False)],
    "vertical_9x16": [("9x16", 1080, 1920, True)],
    "both": [("16x9", 1920, 1080, False), ("9x16", 1080, 1920, True)],
}
PREVIEW = {"16x9": (960, 540), "9x16": (540, 960)}
TOLERANCE = 0.05
AIM = 0.02


class Cancelled(FilmError):
    pass


def _h(*parts) -> str:
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _fhash(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()[:16]


class AutoFilm:
    """Runs the 8 stages for one project folder. Callbacks: log(str), stage(name, frac, info), cancel (Event)."""

    def __init__(
        self,
        project: Path,
        params: dict,
        settings: dict | None = None,
        writer=None,
        history: History | None = None,
        learnings: dict | None = None,
        log=print,
        stage_cb=None,
        cancel=None,
        preview=False,
    ):
        self.dir = Path(project)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.p = params_of(params)
        self.s = dict(settings or {})
        self.writer = writer  # callable ask(system, user, history) -> str, or None for the offline writer
        self.history = history
        self.learnings = learnings or {}
        self.log = log
        self.stage_cb = stage_cb or (lambda *a, **k: None)
        self.cancel = cancel
        self.preview = preview  # half resolution (tests / quick looks)
        self.t_stage = {}
        self.warnings = []

    # ------------------------------------------------------------ helpers
    def d(self, stage) -> Path:
        p = self.dir / STAGE_DIRS[stage]
        p.mkdir(parents=True, exist_ok=True)
        return p

    def done(self, stage, key):
        f = self.d(stage) / "done.json"
        if f.exists():
            try:
                return json.loads(f.read_text()).get("key") == key
            except ValueError:
                return False
        return False

    def mark(self, stage, key, **info):
        (self.d(stage) / "done.json").write_text(json.dumps({"key": key, "time": time.time(), **info}))

    def check_cancel(self):
        if self.cancel is not None and self.cancel.is_set():
            raise Cancelled("cancelled")

    def progress(self, stage, frac, info=""):
        self.stage_cb(stage, max(0.0, min(1.0, frac)), info)

    def formats(self):
        return FORMATS.get(self.p["format"], FORMATS["long_16x9"])

    # ------------------------------------------------------------ 1-2 story + lint
    def stage_story(self, words_scale=1.0):
        key = _h(self.p, bool(self.writer), self.s.get("writer"), words_scale, self.learnings.get("notes"))
        f = self.d("story") / "story.json"
        if (self.d("story") / "locked").exists() and f.exists():
            self.log("Story: using your edited story.")
            st = json.loads(f.read_text(encoding="utf-8"))
            st["lint"] = L.lint(st, self.p["target_minutes"])
            return st
        if self.done("story", key) and f.exists():
            self.log("Story: already written, reusing it.")
            return json.loads(f.read_text(encoding="utf-8"))
        self.progress("story", 0.05, "writing")
        p = dict(self.p)
        if words_scale != 1.0:
            p["_words_scale"] = words_scale
        if self.writer is None:
            self.log("Writing an original story with the built-in offline writer ...")
            st = (
                offline_story(p, self.history, self.learnings, log=self.log)
                if words_scale == 1.0
                else self._offline_scaled(p, words_scale)
            )
        else:
            self.log("Writing an original story with the AI writer ...")
            st = ai_story(p, self.writer, self.history, self.learnings, log=self.log)
        if self.history is not None:
            dup = self.history.check(st, ignore_id=self.dir.name)
            if dup["duplicate"]:
                raise StoryError(
                    f"This story is too similar to your earlier video '{dup['title']}' ({dup['score']:.0%} the same). "
                    "Change the theme or tone and try again."
                )
        f.write_text(json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8")
        self.mark("story", key, title=st["title"])
        self.progress("story", 1.0, st["title"])
        return st

    def _offline_scaled(self, p, scale):
        from . import story as S

        bp = S.pick_blueprint(p, self.history, self.learnings)
        target = int(L.target_words(p["target_minutes"]) * scale)
        sel = S._select(bp, target, 0.68, (self.learnings or {}).get("prefer_acts"))
        st = S._assemble(bp, sel, p)
        st["lint"] = L.lint(st, p["target_minutes"])
        return st

    def stage_lint(self, st):
        key = _h(st["beats"], st["question"], self.p["target_minutes"])
        rep = st.get("lint") or L.lint(st, self.p["target_minutes"])
        (self.d("lint") / "lint.json").write_text(json.dumps(rep, indent=1))
        (self.d("lint") / "lint.txt").write_text(L.report_text(rep), encoding="utf-8")
        if not rep["passed"]:
            self.warnings.append("retention lint: " + ", ".join(c["name"] for c in rep["checks"] if not c["ok"]))
            self.log("Lint warnings (best version kept):\n" + L.report_text(rep))
        else:
            self.log("Retention lint: all 10 checks pass.")
        self.mark("lint", key, passed=rep["passed"])
        return rep

    # ------------------------------------------------------------ 3-4 voice + timeline (timed from real audio)
    def _timeline(self, st, speed, pause, teaser=False):
        settings = {**self.s, "speed": speed, "palette_mode": self.p.get("palette_mode")}
        tl = build_timeline(st, settings, teaser=teaser)
        tl["lead"] = 0.15
        tl["pause"] = max(0.0, pause - 0.15)
        return tl

    def _compile(self, tl, workdir: Path):
        from ..timeline import compile_plan

        chain = make_chain(self.s, self.d("voice"), log=self.log)
        tl = dict(tl)
        tl["_voice_provider"] = chain
        pl, clips = compile_plan(tl, workdir, log=lambda m: None)
        self.warnings.extend(w for w in chain.warnings if w not in self.warnings)
        return pl, clips, chain

    def stage_voice(self, st, speed):
        """Voice every sentence once (cached by text/voice/speed). Re-runs are instant."""
        voice = self.s.get("voice") or "am_michael"
        key = _h(
            [b["narration"] for b in st["beats"]],
            voice,
            speed,
            self.p["language"],
            self.s.get("edge_fallback"),
            bool(self.s.get("elevenlabs_key")),
        )
        if self.done("voice", key):
            self.log("Voice: all sentences already voiced.")
            return
        from .builder import _sentences

        chain = make_chain(self.s, self.d("voice"), log=self.log)
        sents = [x for b in st["beats"] for x in _sentences(b["narration"])]
        self.log(f"Voicing {len(sents)} sentences ({voice}, speed {speed:.2f}) ...")
        t0 = time.time()
        for i, sent in enumerate(sents):
            self.check_cancel()
            if i < 3:
                self.log(f"  voicing {i + 1}: {sent[:60]}")
            chain.synth(sent, voice, round(speed * 1.0, 3), self.p["language"])
            if i % 10 == 9 or i == len(sents) - 1:
                self.progress("voice", (i + 1) / len(sents), f"{i + 1}/{len(sents)} sentences")
        # consequence beats are spoken 9 % slower: voice them too so tuning never waits on them
        for b in st["beats"]:
            if b["act"] == "consequence":
                for sent in _sentences(b["narration"]):
                    chain.synth(sent, voice, round(speed * 0.91, 3), self.p["language"])
        info = {
            "sentences": len(sents),
            "providers": chain.used,
            "warnings": chain.warnings,
            "seconds": round(time.time() - t0, 1),
        }
        (self.d("voice") / "voice.json").write_text(json.dumps(info, indent=1))
        self.warnings.extend(chain.warnings)
        self.mark("voice", key, **{k: v for k, v in info.items() if k != "warnings"})

    def stage_timeline(self, st):
        """Build the timeline from real audio durations and tune: pauses (0.35-0.6 s) -> speed (0.84-1.04)."""
        T = self.p["target_minutes"] * 60.0
        voice = self.s.get("voice") or "am_michael"
        from .voice import start_speed

        speed = float(self.s.get("speed") or start_speed(voice))
        key = _h(st["beats"], st["question"], voice, speed, self.p, self.s.get("channel_name"), render.RENDER_VERSION, "t3")
        tdir = self.d("timeline")
        if self.done("timeline", key) and (tdir / "plan.json").exists():
            self.log("Timeline: already timed, reusing it.")
            return json.loads((tdir / "plan.json").read_text()), json.loads((tdir / "tuning.json").read_text())
        pause = 0.45
        tuning = {"target": T, "rounds": []}
        pl = None
        for rnd in range(4):
            self.check_cancel()
            self.stage_voice(st, speed)
            tl = self._timeline(st, speed, pause)
            pl, clips, _ = self._compile(tl, tdir)
            D = pl["duration"]
            S = sum(c["dur"] for c in pl["voice_clips"])
            n = len(pl["voice_clips"])  # one engine beat per sentence -> one pause each
            C = D - S - n * pause
            tuning["rounds"].append(
                {"speed": speed, "pause": round(pause, 3), "duration": round(D, 2), "speech": round(S, 2), "n": n}
            )
            self.log(
                f"  timing round {rnd + 1}: {fmt_time(D)} for a {fmt_time(T)} target (speed {speed:.2f}, pause {pause:.2f} s)"
            )
            if abs(D - T) <= AIM * T:
                break
            need = (T - S - C) / max(1, n)
            if 0.35 <= need <= 0.6:
                pause = need
                continue
            pause = min(0.6, max(0.35, need))
            s_need = T - C - n * pause
            new_speed = max(0.84, min(1.04, speed * S / max(1.0, s_need)))
            if abs(new_speed - speed) < 0.005:
                break
            speed = round(new_speed, 3)
        tuning.update(
            {"speed": speed, "pause": round(pause, 3), "duration": pl["duration"], "off": round(pl["duration"] / T - 1, 4)}
        )
        (tdir / "timeline.json").write_text(
            json.dumps({k: v for k, v in tl.items() if not k.startswith("_")}, indent=1, ensure_ascii=False)
        )
        # music rises on the turning point and under the final question card
        turn = next((m["t"] for m in pl["chapters"] if m["title"] == "Turn"), None)
        q = next(s for s in pl["segments"] if s["kind"] == "card" and s["type"] == "question")
        lifts = [[q["t0"] - 0.3, pl["duration"], 6.0]]
        if turn is not None:
            lifts.append([turn + 1.6, turn + 7.0, 4.0])
        pl["mix"]["lifts"] = lifts
        pl["story_beats"] = _beat_times(st, pl)
        (tdir / "plan.json").write_text(json.dumps(pl))
        (tdir / "tuning.json").write_text(json.dumps(tuning, indent=1))
        sent_secs = [c["dur"] for c in pl["voice_clips"]]
        st2 = dict(st, _sentence_seconds=sent_secs)
        rep = L.lint(st2, self.p["target_minutes"], timing=[(b["t0"], b["t1"]) for b in pl["story_beats"]])
        (tdir / "lint_audio.json").write_text(json.dumps(rep, indent=1))
        self.mark("timeline", key, duration=pl["duration"], speed=speed, pause=pause)
        return pl, tuning

    # ------------------------------------------------------------ 5-7 video, audio, encode
    def render_one(self, pl, out_mp4: Path, fmt, W, H, vertical, workdir: Path, label="video", frac=(0.0, 1.0), workers=None):
        """plan -> mastered, muxed MP4 (video chunks cached for resume)."""
        workdir.mkdir(parents=True, exist_ok=True)
        plan_path = workdir / "plan.json"
        plan_path.write_text(json.dumps(pl))
        # audio
        master = workdir / "master.wav"
        akey = _h(pl["voice_clips"], pl["events"], pl["music"], pl["ambience"], pl["duration"], pl.get("mix"), "a3")
        loud_f = workdir / "loudness.json"
        if not (master.exists() and loud_f.exists() and json.loads(loud_f.read_text()).get("key") == akey):
            self.progress("audio", 0.1, label)
            self.log(f"Mixing {label}: voice + music + sound effects, ducking, mastering to -14 LUFS ...")
            clips = self._clips_for(pl)
            stems, _used = mix.build_stems(pl, clips, log=lambda m: None)
            mixed = mix.mixdown(stems, pl.get("mix"))
            del stems
            loud = mix.master(mixed, workdir, master, log=self.log, ceiling=-2.0)
            loud_f.write_text(json.dumps({"key": akey, **loud}))
            del mixed, clips
        import gc

        gc.collect()  # free the audio buffers before the render workers start
        self.check_cancel()
        vid = workdir / "video.mp4"
        self.log(f"Rendering {label} {W}x{H} ...")
        lo, hi = frac
        render.render_video(
            plan_path,
            vid,
            W,
            H,
            vertical,
            0.0,
            pl["duration"],
            workers or self.s.get("workers") or min(3, default_workers()),
            crf=20,
            preset="veryfast",
            log=self.log,
            progress=lambda d, n: self.progress("video", lo + (hi - lo) * d / max(1, n), f"{label} {d}/{n} frames"),
            cancel=self.cancel,
            cache_dir=workdir / "chunks",
            hw=bool(self.s.get("gpu_encode", True)),
        )
        self.check_cancel()
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        self.progress("encode", 0.5, label)
        tmp = out_mp4.with_suffix(".tmp.mp4")
        r = subprocess.run(
            [
                ffmpeg_bin(),
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(vid),
                "-i",
                str(master),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                "48000",
                "-t",
                f"{pl['duration']:.3f}",
                "-movflags",
                "+faststart",
                str(tmp),
            ],
            capture_output=True,
            text=True,
            **proc_kwargs(),
        )
        if r.returncode != 0:
            raise FilmError("mux failed: " + r.stderr[-600:])
        os.replace(tmp, out_mp4)
        vid.unlink(missing_ok=True)
        return json.loads(loud_f.read_text())

    def _clips_for(self, pl):
        """Voice clips by id from the voice cache (re-synthesised only if missing)."""
        import soundfile as sf

        chain = make_chain(self.s, self.d("voice"), log=self.log)
        out = {}
        for c in pl["voice_clips"]:
            x, _ = chain.synth(c["text"], c["voice"], c["speed"], self.p["language"])
            out[c["id"]] = x
        del sf
        return out

    def stage_video_audio_encode(self, pl):
        outs = {}
        fmts = self.formats()
        for i, (fmt, W, H, vertical) in enumerate(fmts):
            if self.preview:
                W, H = PREVIEW[fmt]
            key = _h(pl["duration"], pl["segments"], pl["captions"], pl["voice_clips"], fmt, W, H, render.RENDER_VERSION)
            final = self.d("encode") / f"final_{fmt}.mp4"
            if self.done("encode", key + fmt) and final.exists():
                self.log(f"{fmt}: finished file already there, reusing it.")
                outs[fmt] = {"path": str(final), "loudness": json.loads((self.d("video") / fmt / "loudness.json").read_text())}
                continue
            loud = self.render_one(
                pl,
                final,
                fmt,
                W,
                H,
                vertical,
                self.d("video") / fmt,
                label=f"film {fmt}",
                frac=(i / len(fmts), (i + 1) / len(fmts)),
            )
            shutil.copy2(self.d("video") / fmt / "loudness.json", self.d("audio") / f"loudness_{fmt}.json")
            self.mark("encode", key + fmt, file=str(final))
            outs[fmt] = {"path": str(final), "loudness": loud}
        self.mark("video", _h(sorted(outs)))
        self.mark("audio", _h(sorted(outs)))
        return outs

    # ------------------------------------------------------------ 8 package
    def stage_package(self, st, pl, outs, tuning):
        from .package import package

        key = _h(pl["duration"], st["titles"], st["question"], sorted(outs), "p3", self.p.get("teasers", True))
        pdir = self.d("package")
        if self.done("package", key) and (pdir / "package.json").exists():
            self.log("Package: already made.")
            return json.loads((pdir / "package.json").read_text())
        return package(self, st, pl, outs, tuning, pdir, key)

    # ------------------------------------------------------------ run
    def run(self) -> dict:
        try:
            return self._run()
        except Cancelled:
            self.cleanup_partial()
            raise

    def cleanup_partial(self):
        """After a cancel: remove half-written files, keep every finished stage and chunk."""
        for pat in ("**/*.part.mp4", "**/*.tmp.mp4", "**/video.mp4", "**/premaster.wav"):
            for f in self.dir.glob(pat):
                try:
                    f.unlink()
                except OSError:
                    pass

    def _run(self) -> dict:
        t0 = time.time()
        if not os.environ.get("STORY_FILM_SKIP_DISK_CHECK"):
            check_disk(self.dir, self.p["target_minutes"])
        st = None
        pl = tuning = None
        scale = 1.0
        for _attempt in range(3):
            self.progress("story", 0.0, "writing")
            st = self.stage_story(scale)
            self.progress("story", 1.0, st["title"])
            self.check_cancel()
            self.progress("lint", 0.0, "")
            rep = self.stage_lint(st)
            self.progress("lint", 1.0, "pass" if rep["passed"] else "warnings")
            self.check_cancel()
            self.progress("timeline", 0.0, "timing from the voice")
            pl, tuning = self.stage_timeline(st)
            self.progress("timeline", 1.0, fmt_time(pl["duration"]))
            off = tuning["off"]
            if abs(off) <= TOLERANCE or self.writer is not None:
                break
            scale = scale * (1 - off)  # offline writer: add/remove whole optional beats, then re-time
            self.log(f"Length off by {off:+.1%} after pause/speed tuning: adjusting the story by whole beats ...")
            for s in ("story", "lint", "timeline"):
                (self.d(s) / "done.json").unlink(missing_ok=True)
        if abs(tuning["off"]) > TOLERANCE:
            self.warnings.append(f"final length {fmt_time(pl['duration'])} is {tuning['off']:+.1%} off the target")
        self.check_cancel()
        outs = self.stage_video_audio_encode(pl)
        for s_ in ("video", "audio", "encode"):
            self.progress(s_, 1.0, "done")
        self.check_cancel()
        self.progress("package", 0.0, "")
        pk = self.stage_package(st, pl, outs, tuning)
        self.progress("package", 1.0, "done")
        if self.history is not None:
            self.history.add(self.dir.name, st)
        res = {
            "title": st["title"],
            "duration": pl["duration"],
            "outputs": outs,
            "package": pk,
            "warnings": self.warnings,
            "seconds": round(time.time() - t0, 1),
            "output_dir": str(self.dir / "output"),
        }
        (self.dir / "result.json").write_text(json.dumps(res, indent=1, default=str))
        self.log(f"Done in {fmt_time(res['seconds'])}: {self.dir / 'output'}")
        return res


def _beat_times(st, pl):
    """Story beat -> [t0, t1] from the plan's scenes (scene ids are b<beat index>[a])."""
    spans = {}
    for s in pl["segments"]:
        if s["kind"] != "scene":
            continue
        sid = s["scene"]["id"]
        if sid.startswith("b"):
            i = int(sid[1:4])
            a, b = spans.get(i, (s["t0"], s["t1"]))
            spans[i] = (min(a, s["t0"]), max(b, s["t1"]))
    out = []
    for i, b in enumerate(st["beats"]):
        t0, t1 = spans.get(i, (out[-1]["t1"] if out else 0.0, out[-1]["t1"] if out else 0.0))
        out.append(
            {"id": b.get("id", i + 1), "act": b["act"], "t0": round(t0, 3), "t1": round(t1, 3), "text": b["narration"][:80]}
        )
    return out


def check_disk(folder: Path, minutes: float):
    """Spec 11: free space >= 2 GB per minute of video before starting."""
    need = 2.0 * minutes * 2**30
    try:
        free = shutil.disk_usage(folder).free
    except OSError:
        return
    if free < need:
        raise FilmError(
            f"Not enough free disk space: {free / 2**30:.1f} GB free, {need / 2**30:.0f} GB needed for a {minutes}-minute video. "
            "Free some space or choose a projects folder on another drive (Settings)."
        )


def sec(x):
    return round(float(x), 3)


__all__ = ["AutoFilm", "STAGES", "Cancelled", "check_disk", "FPS", "SR"]
