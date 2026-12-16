# Test report: v1.2 one-click motivational story videos

Machine for the local runs: Linux container, 4 vCPU, 15 GB RAM, no GPU (x264 software encoding), ffmpeg 6.1.1.
Windows: GitHub Actions `windows-latest` (the installer, installed silently, then the installed app runs a full
project). All numbers below were measured on the finished files (`python -m engine.auto verify`), not taken from the plan.

## 0. The reported failure, reproduced and fixed

Owner's report: "the story text is made, but the video/voice stage fails or is not connected."

Reproduction (`chunked.plan_film` through the real `GeminiWriter`, HTTP mocked, Google answers 503 once on the
3rd of 6 requests, exactly like the owner's screenshot):

```
before: FAILED after 3 requests: LLMError Gemini error 503: This model is currently experiencing high demand.
after:  OK: film plan finished after 6 requests; 4 chapters
```

Cause: after the story text exists, the old flow needs 8-15 more AI requests to write the machine timeline, and a
single 503/500/429 ended the job. Fix: retries with backoff (4/10/25 s), then lighter Gemini models, then a clear
message. Regression tests: `tests/test_writers.py::test_gemini_retries_a_busy_server`,
`test_gemini_falls_back_to_another_model`, `test_gemini_busy_everywhere_is_explained`. The new Quick film path never
asks an AI to write the machine format at all.

## 1. Acceptance criteria (spec 13)

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | 3, 7 and 11-min videos from an empty theme, within ±5 % | **Pass** | 2:59 (-0.8 %), 7:01 (+0.2 %), 11:00 (0.0 %) |
| 2 | Narration on 100 % of beats; caption drift < 150 ms at 3 points | **Pass** | 23/23, 57/57, 78/78 beats voiced, 0 voice failures; drift 20-55 ms (table below) |
| 3 | Hook text in the first 3 s; voice starts within 0.5 s | **Pass** | first caption at 0.15-0.18 s; speech onset measured in the audio at 0.22-0.48 s |
| 4 | Last frames: question card, then CTA card; question ends with "?" | **Pass** | segments end `question -> end` in every video; questions listed below |
| 5 | Loudness -14 LUFS ±1, no clipping | **Pass** | -14.0 to -14.1 LUFS (ebur128 and loudnorm agree); true peak -1.2 to -1.5 dBTP after the -2.0 dBTP master fix (the first 11-minute run read -0.99 dBTP with the earlier -1.6 master: see below) |
| 6 | Linter passes; the hook's number/object returns in the payoff | **Pass** | lint re-run on the real audio timing passes for all three; anchor in payoff: yes |
| 7 | 16:9 and 9:16 open and validate with ffprobe | **Pass** | H.264 High, yuv420p, AAC 48 kHz stereo ~197 kb/s, faststart (moov before mdat) |
| 8 | Kill mid-render, restart, resume without redoing finished stages | **Pass** | SIGKILL with 6 of 21 chunks done; restart log: "Story: already written", "Timeline: already timed", "reusing 6 of 21 finished video chunks" |
| 9 | Offline: offline voice works, no crash | **Pass** | the 3-minute run (both formats) ran with all network traffic black-holed (proxies set to 127.0.0.1:9): offline writer + Kokoro, finished and verified |
| 10 | Fresh Windows install via the installer completes a 3-min project with no manual steps | {CI10} | {CIRUN} |

Also measured:

- **Render speed:** 3-minute 1080p film in 3.2 min (1.1x realtime) with 4 processes; whole 11-minute project
  (1080p film + three 1080x1920 teasers + package) in 25 min. Spec: < 3x realtime.
- **Memory:** peak **2.93 GB** proportional memory (PSS: app + render workers + ffmpeg, sampled every 2-3 s) in the heaviest phase (Shorts teasers after an 11-minute film), with 3 render processes and worker recycling. Before those fixes the same phase peaked at 4.45 GB (3 workers) and about 6.4 GB (4 workers).
- **Tests:** 196 unit/integration tests pass (`pytest -q`), Ruff, ESLint and Prettier are clean; the CI checks job runs them all.

## Results per video

| Target | File | Story | Length (off target) | Loudness LUFS (ebur128 / loudnorm) | True peak dBTP (ebur128 / loudnorm) | Voice starts |
|---|---|---|---|---|---|---|
| 3 min | final_16x9.mp4 | Seven Dollars | 2:59 (-0.8%) | -14.0 / -14.11 | -1.2 / -1.18 | 0.24 s |
| 3 min | final_9x16.mp4 | Seven Dollars | 2:59 (-0.8%) | -14.0 / -14.11 | -1.2 / -1.18 | 0.24 s |
| 7 min | final_16x9.mp4 | Four Hundred Mornings | 7:01 (+0.2%) | -14.1 / -14.14 | -1.3 / -1.34 | 0.22 s |
| 11 min | final_16x9.mp4 | Seven Dollars | 11:00 (+0.0%) | -14.2 / -14.2 | -1.5 / -1.48 | 0.475 s |

## Caption-to-voice drift (caption start vs. speech onset detected in the final audio)

| Video | 25 % | 50 % | 75 % |
|---|---|---|---|
| 3 min final_16x9.mp4 | 20 ms @ 45.378 s | 50 ms @ 88.177 s | 55 ms @ 131.996 s |
| 3 min final_9x16.mp4 | 20 ms @ 45.378 s | 50 ms @ 88.177 s | 55 ms @ 131.996 s |
| 7 min final_16x9.mp4 | 20 ms @ 105.451 s | 50 ms @ 212.094 s | 40 ms @ 316.548 s |
| 11 min final_16x9.mp4 | 30 ms @ 164.137 s | 45 ms @ 331.191 s | 55 ms @ 495.302 s |

## Upload validation (ffprobe)

| Video | Codec | Pixels | Size / fps | Audio | faststart |
|---|---|---|---|---|---|
| 3 min final_16x9.mp4 | h264 High | yuv420p | 1920x1080 @ 30/1 | aac 48000 Hz 2 ch 197 kb/s | yes |
| 3 min final_9x16.mp4 | h264 High | yuv420p | 1080x1920 @ 30/1 | aac 48000 Hz 2 ch 197 kb/s | yes |
| 7 min final_16x9.mp4 | h264 High | yuv420p | 1920x1080 @ 30/1 | aac 48000 Hz 2 ch 198 kb/s | yes |
| 11 min final_16x9.mp4 | h264 High | yuv420p | 1920x1080 @ 30/1 | aac 48000 Hz 2 ch 197 kb/s | yes |

## Story, cards, lint, tuning

| Target | Beats voiced | Voice failures | Hook in first 3 s | Last cards | Final question | Anchor in payoff | Lint on real audio | Tuning rounds (speed, pause, length) |
|---|---|---|---|---|---|---|---|---|
| 3 min | 23/23 | 0 | True (first caption 0.18 s) | question -> end | What will your seven dollars be? | True | pass | [(0.958, 0.45, '2:47'), (0.925, 0.6, '2:59')] |
|  | shorts: teaser_01.mp4 39.4 s 1080x1920, teaser_02.mp4 34.8 s 1080x1920, teaser_03.mp4 39.6 s 1080x1920 | titles 5, tags 15, questions 5, thumbs ['thumbnail_A.png', 'thumbnail_B.png'] | | | | | | |
| 7 min | 57/57 | 0 | True (first caption 0.15 s) | question -> end | What would four hundred mornings make of you? | True | pass | [(0.958, 0.45, '7:22'), (0.975, 0.35, '7:01')] |
|  | shorts: teaser_01.mp4 39.6 s 1080x1920, teaser_02.mp4 41.5 s 1080x1920, teaser_03.mp4 38.8 s 1080x1920 | titles 5, tags 15, questions 5, thumbs ['thumbnail_A.png', 'thumbnail_B.png'] | | | | | | |
| 11 min | 84/84 | 0 | True (first caption 0.19 s) | question -> end | What will your seven dollars be? | True | pass | [(0.958, 0.45, '10:30'), (0.958, 0.584, '11:00')] |
|  | shorts: teaser_01.mp4 38.7 s 1080x1920, teaser_02.mp4 39.3 s 1080x1920, teaser_03.mp4 38.1 s 1080x1920 | titles 5, tags 15, questions 5, thumbs ['thumbnail_A.png', 'thumbnail_B.png'] | | | | | | |


## Driver log

```
[10:28:53] A: start 3-min both-formats run, offline
[10:32:49] A: killing the run with 6 finished chunks
[10:32:52] A: resume
[10:45:12] A: resume exit 0 in 740 s
[10:45:48] A: verified
[10:45:48] B: 7-min run
[11:06:56] B: exit 0 in 1268 s
[11:07:37] C: 11-min run
[11:32:50] C: exit 0 in 1513 s
[11:33:59] ALL DONE
```


## Fixes made because of these runs

| Found | Fix | Re-measured |
|---|---|---|
| 11-minute master at -1.7 dBTP read **-0.99 dBTP** after AAC encoding (limit: -1.0) | master ceiling -2.0 dBTP before encoding | 11-minute film: -1.5 dBTP (ebur128), -1.48 (loudnorm) |
| Peak memory 4.45 GB while rendering the Shorts after an 11-minute film | at most 3 render processes, workers recycled every 4 chunks, audio buffers freed before rendering, Shorts with 2 processes | 2.93 GB in the same phase |
| Captions shrank on long sentences in 9:16 | portrait captions wrap to up to 4 lines at full size, inside the top 82 % (bottom 18 % free for platform UI) | checked visually |
| Teaser 2 of an early run was 45.3 s | teaser selection capped at 40 s before the 2.5 s end card | 34.8-41.7 s in all runs |

The 11-minute row above is the re-run with these fixes. It ran with `--allow-repeat` and no history, so the
offline writer picked "Seven Dollars" at full 11-minute length. The first 11-minute run ("Forty Seconds") passed
every check except the 0.01 dB true-peak overshoot: 10:52 (-1.2 %), -14.1 LUFS, caption drift 20-25 ms, voice at
0.24 s, 78/78 beats voiced, lint on real audio pass.

## How to reproduce

```
python -m engine.auto make --minutes 3 --format both --project out/p3      # offline writer, no key needed
python -m engine.auto verify out/p3
pytest -q                                                                   # 196 tests
```
The full acceptance driver (3/7/11 min, offline run, kill and resume, memory sampling) is `tools/acceptance.sh`.
