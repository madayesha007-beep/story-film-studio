# Story Film Studio

A Windows app that makes complete emotional stickman story films for YouTube (and vertical Shorts): one-click
3-11 minute motivational videos, or step-by-step 10-15 minute films, with
story ideas, outline, script, narration voice, captions, animation, camera, glow, weather, music, every sound effect,
YouTube-loudness mixing, A/B/C thumbnails, title, description with chapters, tags and a Word upload sheet.

Created by KHANOO — AI Video Creation Tutorials.

## Install (Windows 10/11, 64-bit)

1. Open this repository's **Releases** page and download `StoryFilmStudio-Setup-<version>.exe`.
2. Run it. If Windows SmartScreen shows "Windows protected your PC", click **More info → Run anyway** (the installer is not code-signed).
3. Start **Story Film Studio** from the desktop shortcut.
4. First start: click **Download voices** (about 350 MB, one time).
5. **Settings → AI writer**: choose how the story gets written (all three work with every template):
   - **Free · Copy & paste** (default): no key. Each writing step shows a prompt; paste it into claude.ai, Gemini or
     ChatGPT (free accounts work) and paste the answer back. About 8-12 pastes per film.
   - **Free · Gemini key**: get a free key at aistudio.google.com/apikey, paste it, click **Save & test**. Fully
     automatic, with Google's free daily limits.
   - **Paid · Claude API**: a key from console.anthropic.com. Best quality, roughly $1-3 per film.

Laptop guide: 4+ cores and 8 GB RAM work (an 11-minute film: preview about 8-12 min, final 1080p about 20-35 min).
Close Chrome while the final video renders.

## Quick film: one click (v1.2)

**Quick film** (the first screen) makes a finished, upload-ready motivational story video from one optional theme:

1. Type a theme, or leave it empty. Pick a length (3-11 min), a format (16:9, 9:16 or both), a tone, a voice
   (**Preview** plays a sample) and colours (**Auto** means colour follows emotion).
2. Click **Generate video**. The progress screen shows each stage: story, retention check, narration, timing, video,
   music and mastering, encoding, packaging. **Cancel** keeps every finished stage; **Continue** resumes from there.
3. On the review screen: watch the video, read the 10-point retention report, pick the final question (5 options) and
   the title (5 options), edit any story beat and click **Save edits & re-render**. Only what changed is redone.
4. **Export…** copies the deliverables to a folder of your choice. **Copy title / description / tags** fill your upload.

Each project's `output` folder holds `final_16x9.mp4` (and/or `final_9x16.mp4`), `shorts/teaser_01-03.mp4`
(30-45 s, 9:16), `thumbnail_A.png`, `thumbnail_B.png`, `subtitles.srt`, `description.txt`, `package.json`
(5 titles, description, 15 tags, 5 final questions, hooks, pinned comment) and `sources_and_licenses.txt`.

* **No key, no internet:** the built-in offline writer has six original stories (regret, redemption, discipline,
  gratitude, humility, resilience). Each one scales from 3 to 11 minutes and passes the retention linter at every
  length. The app never repeats a story: for unlimited new stories, any theme or Urdu/Hindi, set
  **Settings → Quick film → Story writer** to your AI writer.
* **Feedback loop:** after publishing, export the audience-retention CSV from YouTube Studio and click
  **Import YouTube retention CSV**. The app finds where viewers left, maps it to story beats and steers the next
  stories (`learnings.json`).

Command line (same pipeline): `python -m engine.auto make --minutes 7 --format both [--theme "..."]`, then
`python -m engine.auto verify <project>`. See [ARCHITECTURE.md](ARCHITECTURE.md), [DECISIONS.md](DECISIONS.md),
[TEST_REPORT.md](TEST_REPORT.md) and [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

## Make a film (step by step)

Films → choose a template → 1 Idea → 2 Color → 3 Length/ending/language → 4 Outline → 5 Script → 6 Film plan →
7 Render (preview, then final) → 8 Publish (thumbnails, title, description, tags, upload sheet).
At steps 6-8 you can type any change ("make the hospital scene rainy", "rename Jake to Mike") and render again.

Voice, animation, music, sound effects, thumbnails and rendering always run free on your computer. Only the paid
Claude writer costs money; the two free writers plan the film chapter by chapter so every answer stays short.

## Templates

**Templates** page: view the built-in ones, **Duplicate** to make your own and edit its prompts (system, ideas,
outline, script, timeline, change, resize) and `template.json` (length range, endings, languages, vertical),
**Export** to share as a .zip, **Import** a .zip someone sends you. Built-in templates improve with app updates;
your own templates are never touched by updates.

## Updates

The app checks this repository's latest release when it starts and offers **Install update**. Films, templates and
settings are kept. (The repository must be public for the app to see releases without signing in.)

To publish a new version: raise `__version__` in `studio/__init__.py` (for example to `1.0.1`) and push to `main`.
GitHub Actions runs the checks, builds the installer on Windows, self-tests it (voice + a short render), and
publishes release `v1.0.1` with `StoryFilmStudio-Setup-1.0.1.exe`. Every installed app then offers the update.

## For developers

- `engine/` — the film engine (Pillow + numpy → ffmpeg, Kokoro offline TTS, synthesized SFX and score, QC, thumbnails).
- `studio/` — the desktop app (pywebview window, Claude API workflow, templates, projects, updater).
- `ui/` — the app's HTML/CSS/JS. `templates/` — built-in templates. `reference/` — the timeline.json reference.
- `SKILL.md` — this repository is also a Claude Code skill (story-film).
- Run from source: `pip install -r requirements.txt`, then `python studio/main.py` (or `--selftest`).
- Checks (all run in GitHub Actions before any installer is built):

| Tool | What it checks | Run it |
|---|---|---|
| Ruff | Python lint + formatting (Black style) | `ruff check .` and `ruff format .` |
| Pytest | 130+ fast tests: colors, captions, validation, every sound effect, pose and set, a full compile + render | `pytest` |
| Pytest (slow) | the whole app flow with Claude mocked: ideas, outline, script, film plan, change, render | `pytest -m slow` |
| ESLint + Prettier | the app's JavaScript and CSS | `npm ci`, then `npx eslint ui` and `npx prettier --check ui` |

- Icons: [Lucide](https://lucide.dev) (ISC license), copied into `ui/icons.js` by `npm run icons`, so the app works offline.
- Installer: Inno Setup (`packaging/installer.iss`), app bundle: PyInstaller (`packaging/studio.spec`).
