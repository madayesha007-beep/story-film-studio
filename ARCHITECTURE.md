# Architecture

Story Film Studio is a Windows desktop app (Python 3.12 + pywebview/WebView2) that turns a story into a finished,
narrated, mastered MP4 with thumbnails and upload metadata. Everything after the writing runs offline.

## 1. As found (v1.1.1), before the motivational-video upgrade

```
studio/main.py          entry point (PyInstaller exe; --selftest for CI)
studio/api.py           JS <-> Python bridge used by ui/app.js
studio/workflow.py      project steps: ideas -> outline -> script -> film plan (timeline.json) -> render
studio/chunked.py       film plan written in parts (skeleton, chapter by chapter, fixes) for free AI writers
studio/llm.py           writers: Claude API (paid), Gemini key (free), copy & paste (free)
studio/templates.py     prompt templates (templates/heartbreak-story, templates/shorts-story; users can add more)
studio/voice.py         downloads the Kokoro voice model on demand
studio/jobs.py          background jobs with log, progress, cancel, paste requests
studio/updater.py       GitHub releases/latest -> download -> run installer
engine/timeline.py      timeline.json -> validated, fully timed plan.json (voices every sentence with Kokoro)
engine/tts.py           Kokoro-82M ONNX narration (offline), cached per sentence
engine/render.py        frame compositor, parallel chunks piped into ffmpeg (libx264), concat
engine/{rig,draw,sets,scene,weather}.py   glowing stick figures, sets, lighting, items, camera, weather
engine/{sfx,music,ambience,dsp,mix}.py    synthesized SFX, procedural music, ambience, ducking, -14 LUFS master
engine/{qc,thumbs,upload_sheet}.py        QC report, A/B/C thumbnails, metadata, Word upload sheet
engine/pipeline.py      plan -> audio -> video -> mux -> QC -> publish (shared by CLI and app)
packaging/              PyInstaller spec, Inno Setup script (per-user install, bundled ffmpeg)
.github/workflows/      checks (ruff, pytest, eslint, prettier) -> Windows build -> self-test -> release
```

### The data path as found

```
idea (AI) -> outline (AI) -> script (AI) -> timeline.json (AI, 8-15 requests in parts)
          -> engine.pipeline.build: Kokoro voice per sentence -> plan.json -> mix -> render -> mux -> QC -> out/
```

### Why "the story is made but no video comes out"

Reproduced on a dummy theme with the free Gemini writer
(`TEST_REPORT.md`, section 0):

1. **The film plan is the fragile step.** After the story text exists, the AI still has to write `timeline.json`, a
   50-150 KB machine format, in 8-15 separate requests. `GeminiWriter` raised on the first HTTP 503/500 ("model is
   currently experiencing high demand") with no retry, so one busy-server answer at any of those requests ended
   the job. The story text was saved but no film plan or video was made. The owner hit exactly this 503.
2. **Free chat AIs truncate or garble very long JSON** (copy & paste mode), which fails validation after 3 fix rounds.
3. **Voice model missing / TLS errors** on the voice download (fixed in 1.1.1, still checked at startup now).

Rendering and mixing themselves work: the slow end-to-end test (`tests/test_app_flow.py`) passes and the Windows
CI self-test renders a narrated film on every release.

## 2. After the upgrade (v1.2): one-click motivational story videos

The AI no longer writes the machine format. It writes only a small `story.json` (beats of narration with an emotion,
place, props and camera). Code builds everything else, so a free or offline writer is enough, and the old fragile
step is gone from the new path.

```
Theme (or empty)
  -> [1 story]    engine/auto/story.py      offline original generator (no internet, no key) or AI writer
                                            (Claude / Gemini / copy & paste) -> story.json (schema-checked)
  -> [2 lint]     engine/auto/lint.py       10 retention + originality checks, auto-rewrite (max 3)
  -> [3 voice]    engine/auto/voice.py      per-sentence TTS (Kokoro offline -> edge-tts optional -> ElevenLabs key),
                                            retry + fallback per beat, -16 LUFS per clip, word timestamps
  -> [4 timeline] engine/auto/builder.py    timeline built from the REAL audio durations; palettes, captions, cards
  -> [5 video]    engine/render.py          scene-aligned chunks, cached by content hash (resume), GPU encoder if any
  -> [6 audio]    engine/mix.py             voice + procedural music + SFX, -18 dB ducking, -14 LUFS / -1 dBTP
  -> [7 encode]   engine/auto/pipeline.py   mux, H.264 High yuv420p +faststart, AAC 192k 48 kHz
  -> [8 package]  engine/auto/package.py    5 titles, description, 15 tags, 5 questions, thumbnails A/B, .srt,
                                            3 Shorts teasers, sources_and_licenses.txt, package.json
```

Each stage writes to `projects/<id>/<stage>/` with a `done.json` marker holding the hash of its inputs. A restart
skips every stage whose marker matches, and the video stage also reuses every finished chunk.

Supporting modules:

| Module | Job |
|---|---|
| `engine/auto/schema.py` | story.json schema, validation with paths, repair of common AI mistakes |
| `engine/auto/palettes.py` | the 9 emotion palettes and emotion -> palette map |
| `engine/auto/blueprints.py` | hand-written original story blueprints used by the offline generator |
| `engine/auto/questions.py` | final question candidates and scoring, title and hook variants |
| `engine/auto/similarity.py` | duplicate guard against the user's earlier stories |
| `engine/auto/analytics.py` | YouTube Studio CSV import -> drop-off beats -> `learnings.json` |
| `engine/auto/builder.py` | story.json -> engine timeline: sets, palettes, staging, poses, moves, props, camera, interrupts, cards |
| `engine/auto/voice.py` | provider chain (Kokoro / edge-tts / ElevenLabs), retry -> fallback -> captions-only, -16 LUFS, word timings |
| `engine/auto/lint.py` | the 10 retention checks; re-run on the real audio timing after voicing |
| `engine/auto/package.py` | titles, description with chapters, tags, thumbnails A/B, SRT, 3 Shorts teasers, licences, output folder |
| `engine/auto/verify.py` | acceptance checks on the real files: ffprobe, faststart, loudness (ebur128 + loudnorm), caption drift |
| `engine/cards.py` | on-screen UI cards: phone, comments, scoreboard, thought bubble, counter, clock, stamp |
| `studio/autofilm.py` | app side: projects, the generate job with per-stage progress, review edits, analytics import |
| `studio/secrets.py` | API keys encrypted with Windows DPAPI |
| `studio/selftest.py` | `--selftest` (old flow) and `--selftest-auto 3` (full one-click project, used by CI after a fresh install) |

Command line: `python -m engine.auto make|verify|lint|learn` (see `engine/auto/__main__.py`).
