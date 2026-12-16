# Third-party licences

Everything the Windows installer ships, the voice model it downloads on first use, and what a finished video
contains. Licences were read from each package's own metadata or licence file, as installed for the build.

## What a finished video contains

| Part of the video | Source | Licence / rights |
|---|---|---|
| Story text | Original. Either the built-in blueprints written for this app, or your own AI writer account | Yours to use. No lyrics, quotes, brands or real people (the linter checks) |
| Animation, sets, captions, cards | Drawn by Story Film Studio's code | Yours to use |
| Music | Generated procedurally in code for each video (no samples, no recordings) | Yours to use |
| Sound effects and ambience | Synthesised in code (no samples) | Yours to use |
| Narration (default) | Kokoro-82M neural voice, generated on your PC | Model weights Apache-2.0: commercial use allowed |
| Narration (optional) | edge-tts online voice, off by default | Unofficial use of Microsoft's Edge read-aloud service: may stop working, commercial terms unclear |
| Narration (optional) | ElevenLabs with your own key | Your ElevenLabs plan terms |
| Fonts in captions/cards | Anton, Poppins, Hind, Gulzar | SIL Open Font License 1.1 |

Each project writes `sources_and_licenses.txt` with the exact voices and writer that were used.

## Voice model (downloaded on first use, not in the installer)

| Component | Licence | Source |
|---|---|---|
| Kokoro-82M weights (`kokoro-v1.0.onnx`) and voice packs (`voices-v1.0.bin`) | Apache-2.0 | hexgrad/Kokoro-82M, ONNX export by thewh1teagle/kokoro-onnx (release `model-files-v1.0`) |

## Bundled in the installer

| Component | Licence |
|---|---|
| kokoro-onnx | MIT |
| onnxruntime | MIT |
| **phonemizer** (via kokoro-onnx) | **GPL-3.0** |
| **espeak-ng** (via espeakng-loader) | **GPL-3.0** |
| language-tags | MIT |
| segments, csvw | Apache-2.0 |
| numpy | BSD-3-Clause (plus 0BSD/MIT/Zlib/CC0 parts) |
| scipy | BSD-3-Clause |
| Pillow | MIT-CMU (HPND) |
| soundfile | BSD-3-Clause; libsndfile LGPL-2.1 |
| pywebview | BSD-3-Clause |
| pythonnet, clr-loader | MIT |
| bottle | MIT |
| proxy_tools | MIT |
| anthropic (Python SDK) | Apache-2.0 |
| truststore | MIT |
| certifi | MPL-2.0 |
| psutil | BSD-3-Clause |
| python-docx | MIT |
| edge-tts (optional voice) | LGPL-3.0-only AND MIT |
| aiohttp | Apache-2.0 AND MIT |
| **FFmpeg** (gyan.dev `release-essentials` build, includes x264; BtbN `win64-gpl` as fallback) | **GPL-3.0** |
| Python runtime | PSF License |
| PyInstaller bootloader | GPL-2.0 with the bootloader exception (does not affect the app) |
| Lucide icons | ISC |
| Fonts: Anton, Poppins, Hind, Gulzar | SIL OFL 1.1 |
| WebView2 runtime (part of Windows, not bundled) | Microsoft |

Build tools that are not shipped: Inno Setup (its own licence), ESLint, Prettier, Ruff, Pytest.

## Blind spot to know about: GPL components

phonemizer, espeak-ng and the FFmpeg build are **GPL-3.0**. FFmpeg runs as a separate program, which is normal
aggregation. phonemizer and espeak-ng, however, are loaded into the app's own process by kokoro-onnx, so the
installer is, in practice, a combined work that must follow GPL-3.0 when you give it to other people:

- **What this means today:** the full source is public on GitHub (`madayesha007-beep/story-film-studio`), which meets
  GPL's source requirement. Keep the repository public if you share the installer, and do not add terms that stop
  people from changing or redistributing it.
- **Your videos are not affected.** GPL covers the software, not what you make with it. The videos, music, stories
  and thumbnails are yours, including for monetised channels.
- **If you ever want a closed-source installer:** replace the espeak-ng phonemizer with a permissively licensed
  grapheme-to-phoneme step (for example misaki's English lexicon, Apache-2.0). Kokoro supports that path. It was
  out of scope for this release because it changes pronunciation and needs listening tests.

This is a plain-language summary, not legal advice.
