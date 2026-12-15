Turn the approved script into the engine's timeline.json. Follow the ENGINE REFERENCE exactly: only the sets, anchors, poses, items, actions, sound names, moods, lights, weathers and cameras it lists exist.

Film settings (use exactly):
- "color": "{{COLOR}}"
- "language": "{{LANGUAGE_CODE}}"
- "target_minutes": {{MINUTES}}
- "ending": "{{ENDING}}"

Approved outline:
{{OUTLINE}}

Approved script:
{{SCRIPT}}

How to build it
- Keep every narration sentence of the script, in order, in "say" fields (1-3 sentences per beat). Dialogue: "line" with "speak": true (max 6-8 words, shown above the head). Phone calls and voicemails: "line" with "via": "phone"; letters and texts read in a character's voice: "via": "voiceover".
- Cast: one "protagonist": true. Give speaking characters a fitting "voice". Narrator: pick a voice that fits the protagonist's gender and the language (default speed 0.9).
- Blocking: every scene lists its actors with "at", "pose", "face". Sit only at seat anchors. Lie in a bed with "on": "bed" and the face direction from the set table. Actors who arrive start offscreen and "walk" in; actors who leave "walk" off or "exit". Use "turn" before facing someone. Hugs: ~70 px apart, facing each other, both "hug".
- Make it move: in nearly every beat something happens - a walk, a pose change, an object action, a camera move. Crying uses crying poses (they get sob sounds automatically).
- Light and weather carry emotion: warm + specks for love, memory light for flashbacks, cold/night + rain for loss, sunrise + "sunrise" weather for a hopeful ending.
- Glow arc: set "glow" on scenes and ramp it with beat "glow" at turning points, following the color rules.
- Big reveal: one beat with "music": "cut" and {"fx": "shake"}. Chapter moods follow the story (tender, memory, uneasy, tension, heartbreak, empty, hope, tragic).
- Chapters: first chapter "cold_open": true and "title_card": true; later chapters get "time_jump" where the script has one; the last chapter sets "outro_mood".
- "question": {"text": "...", "key": "<one word from the text>"}.
- "thumbnails": exactly 3 (A curiosity, B emotional payoff, C shock), each with a scene where the protagonist is on screen, "at" 0.3-0.9, a 3-5 word "text", one "key" word, and a "card" of type voicemail, message, call or note that fits the story (title = a character's name, short text, a realistic time).
- "youtube": "title" (max 70 characters, curiosity + emotion, ends with "| Sad Stickman Story"), "description" (exactly 3 lines: hook, stakes, the question + "Tell us in the comments."), "tags" (15 tags, lowercase).
- Length: aim for {{MINUTES}} minutes. The engine measures the real voice length afterwards and fine-tunes pauses, so do not pad with silence.

Reply with the complete timeline.json in one ```json block and nothing else.
