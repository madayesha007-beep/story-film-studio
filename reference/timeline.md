# timeline.json reference

The engine renders exactly what this file describes. Every name below is checked by
`film.py validate`; a typo fails with a message naming the path and the allowed values.
Work example: `reference/example_timeline.json`.

## Top level

| key | required | value |
|---|---|---|
| `title` | yes | film title (title card, metadata) |
| `color` | yes | the user's colour, exactly as typed ("Gold", "rose gold", "#7DF9FF"). Used for the protagonist glow, chapter numbers, heart items, the question key word. Unknown names fail, never fall back. |
| `language` | no | `en` (default), `en-gb`, `hi`, `ur` (Urdu is experimental: Hindi voice on Urdu phonemes) |
| `target_minutes` | yes for films | 10-15 for the series format. QC fails if the final length is more than 10 s off |
| `ending` | no | `hopeful`, `tragic`, `twist` (for your own consistency) |
| `narrator` | no | `{"voice": "am_michael", "speed": 0.92}` |
| `glow_start` | no | glow level 0..1 for the first scene (default 0.7) |
| `cast` | yes | actor-id -> actor (below) |
| `chapters` | yes | list of chapters (below) |
| `question` | yes | `{"text": "WHAT WOULD YOU HAVE DONE?", "key": "YOU"}`. `key` must be a word of `text`; it is drawn in the colour, solid, never glowing |
| `thumbnails` | yes | 3 A/B/C variants for YouTube Test & Compare, house style (huge 2-line headline, one key word in the colour, glowing hero close-up, phone card). Each: `{"scene": id, "at": 0.6, "text": "SHE NEVER PRESSED PLAY", "key": "PLAY", "card": {"type": "voicemail|message|call|note", "title": "Sam", "text": "...", "time": "0:47"}}`. `at` = fraction of the scene; pick a frame where the protagonist is on screen. A becomes `out/thumbnail.jpg` |
| `youtube` | no | `{"title": "...", "description": "3 lines", "tags": [15 tags]}`. Chapter timestamps are added automatically |
| `safety_card` | no | `true` when the story touches suicide: adds a helpline line to the end card |
| `labels` | no | `{"chapter": "अध्याय"}` to translate the word CHAPTER |

Voices: `am_michael` (warm male narrator), `am_adam`, `am_fenrir`, `am_onyx`, `bm_george`, `bm_lewis` (British male),
`af_heart` (best female), `af_bella`, `af_nicole`, `af_sky` (young), `bf_emma`, `bf_isabella`; Hindi `hm_omega`, `hm_psi`,
`hf_alpha`, `hf_beta`. Narrator speed 0.88-0.95 feels emotional; dialogue 0.95-1.0.

## Cast

```json
"cast": {
  "ali":  {"name": "Ali", "protagonist": true, "markers": [], "age": "adult"},
  "sara": {"name": "Sara", "markers": ["long_hair", "dress"], "voice": "af_heart"},
  "dad":  {"name": "Father", "age": "old", "markers": ["glasses"], "voice": "bm_george"},
  "kid":  {"name": "Little Ali", "age": "child", "markers": ["cap"]}
}
```

* exactly one `"protagonist": true` (the only one who glows).
* `markers` (one or two, so viewers tell people apart): `long_hair`, `dress`, `cap`, `tie`, `bun`, `bow`, `glasses`, `beard`, `cane`.
* `age`: `child` (small, slower walk), `adult`, `old` (hunched, slow walk, gets a cane unless `"cane": false`).
* `voice` only matters if the actor speaks lines (`"speak": true`).
* The same person at two ages = two cast entries (e.g. `ali` and `kid`), both may not be protagonist: pick the adult.

## Chapters

```json
{"title": "The Promise", "mood": "tender", "time_jump": "2 years later", "scenes": [...]}
```

* `mood`: `tender`, `memory`, `uneasy`, `tension`, `heartbreak`, `empty`, `hope`, `tragic`, `silence`.
* `time_jump`: shows a "2 YEARS LATER" card before the chapter card.
* `cold_open: true`: no chapter card (first chapter only). Add `"title_card": true` to show the film title after it.
* `card: false`: skip the chapter card (rare).
* `outro_mood` on the LAST chapter: music under the final question (default = its mood).

Order of cards: time-jump card (1.9 s) -> chapter card (2.6 s) -> scenes. Question card 5 s + end card 4 s close the film.

## Scenes

```json
{
  "id": "room_call", "set": "room", "light": "cold", "weather": "rain",
  "camera": "push_in", "focus": "ali", "glow": 0.6, "transition": "fade",
  "actors":  {"ali": {"at": "chair_left", "pose": "sit_sad", "face": "right", "hold": "letter"}},
  "objects": [{"id": "phone", "type": "phone", "at": "table", "on": "table", "visible": true}],
  "beats": [ ... ]
}
```

* `id`: unique, used for thumbnail and debug labels.
* `light`: `warm`, `neutral`, `cold`, `night`, `hospital`, `sunrise`, `memory` (flashbacks).
* `weather`: `none`, `rain`, `heavy_rain`, `snow`, `leaves`, `specks` (warm floating light, happy/love), `fog`, `sunrise` (rising dawn glow for endings). Rain/snow indoors shows through the window with muffled rain sound.
* `camera`: `wide`, `push_in`, `slow_push`, `close`, `pull_out`, `pan_left`, `pan_right`, `drift`. `focus` = actor id or anchor.
* `glow`: protagonist glow at scene start (inherits the previous value if omitted).
* `transition`: `fade` (0.7 s cross-fade from the previous scene) or `cut`. Scenes next to cards always fade through black.
* actor fields: `at` (anchor or x 0-1920), `pose`, `face` `left|right`, `hold` (item in hand), `opacity` (0 = starts invisible, then `enter`), `on` (anchor whose floor they rest on, i.e. `"on": "bed"` for lying in bed).
* object fields: `id`, `type` (item), `at` (anchor or x), `dx` (shift), `on` (surface of the set: `table`, `desk`, `bench`, `bed`, `ground`...), `visible` (default true).

### Sets and anchors

Stage is 1920 wide, floor at y=880. Every set also has `offscreen_left` (-180), `left` (320), `center` (960),
`right` (1600), `offscreen_right` (2100).

| set | type | anchors (x) | surfaces | features |
|---|---|---|---|---|
| bedroom | interior | bed=560 (lie with `"on":"bed"` and `face: right`: the head lands on the pillow, left), bed_edge=760 (seat), nightstand=955, window=1400 | nightstand, bed, ground | - |
| cafe | interior | chair_left=820 (seat, face right), chair_right=1100 (seat, face left), table=960, counter=1660, window=450 | table, counter, ground | - |
| grave | exterior | grave=1150, kneel_spot=1030, tree=470 | grave, ground | - |
| hospital | interior | bed=980 (lie with `"on":"bed"` and `face: left`: the head lands on the pillow, right), visitor_chair=620 (seat), bedside=700, monitor=1440 | bed, ground | heart monitor |
| house | exterior | door=1120, porch_left=960, porch_right=1290, window=875 | ground | door |
| office | interior | desk_chair=960 (seat, face right; use `sit_type`), desk=1240, window=490, cooler=1580 | desk, ground | - |
| park | exterior | bench_left=880, bench_center=960, bench_right=1040 (seats), tree=560, lamp=1500 | bench, ground | - |
| rooftop | exterior | ledge=1460, ledge_left=1320 (seats, face right to look at the city), roof_door=205, antenna=720 | ledge, ground | - |
| room | interior | chair_left=1080 (seat, face right), chair_right=1620 (seat, face left), table=1345, window=670 | table, ground | wall clock (ticks) |
| station | interior | bench_left=580, bench_right=690 (seats), platform_edge=1150, pillar=1620 | bench, ground | train |
| street | exterior | lamp_left=540, lamp_right=1500, hydrant=1775 | ground | passing car |
| void | interior | (only the default anchors) | ground | - |

Staging rules (the compiler warns when broken):
* `sit*` poses only at a seat anchor. Anywhere else use `sit_floor` / `sit_floor_sad`.
* Lying in a bed needs `"on": "bed"` and the bed anchor; `lie` on the floor needs nothing. Lying = falling back: the head lands BEHIND the way the actor faces, face up.
* Two people side by side on a bench: `bench_left` + `bench_right`. A hug: put them ~70 px apart facing each other, both `hug`.
* Keep the protagonist inside x 250-1670 so the vertical cut can frame them.

### Poses

Standing: `stand`, `sad`, `look_up`, `hold_chest`, `cry`, `head_hands`, `phone`, `read`, `reach`, `reach_up`, `wave`,
`point`, `hold_out`, `hug`, `arms_crossed`, `celebrate`, `shrug`, `hunch`, `knock`, `angry`.
Seated (seat anchor): `sit`, `sit_sad`, `sit_cry`, `sit_head_hands`, `sit_phone`, `sit_read`, `sit_type`, `sit_look_up`.
Floor: `sit_floor`, `sit_floor_sad`, `kneel`, `kneel_cry`, `kneel_reach`, `kneel_pray`, `kneel_one` (proposal), `lie`, `lie_curl`.
Crying poses (`cry`, `head_hands`, `sit_cry`, `sit_head_hands`, `sit_floor_sad`, `kneel_cry`) shake with sobs and get
synced sob/sniff sounds automatically. Run `film.py sheets` to see every pose.

### Items

Heart items, drawn in the selected colour: `letter`, `ring`, `photo`, `flowers`, `gift`, `teddy`.
Others (white): `phone`, `cash`, `bills`, `suitcase`, `bag`, `candle` (flickers), `cup`, `keys`, `umbrella`, `ball`, `medicine`.

## Beats

A beat is one moment: 1-3 narration sentences, or one spoken line, or a silent hold. Beats play back to back; a beat lasts
as long as its voice + `pause` (default 0.5 s), or `hold` seconds if that is longer.

```json
{
  "say": "Then one night, the phone rang.",
  "line": {"actor": "sara", "text": "Wait for me.", "speak": true},
  "pause": 0.8, "hold": 3.0,
  "do":  [ actions ],
  "sfx": ["sigh", {"name": "thunder", "at": 1.5, "actor": "ali", "gain": -3}, {"name": "cough", "n": 3}],
  "glow": 0.2, "glow_time": 2.0,
  "music": "cut", "music_at": 1.0,
  "camera": {"zoom": 1.22, "focus": "ali", "time": 2.0}
}
```

* `say`: narrator text. Split into sentences, voiced, captioned (2 lines max).
* `line` with `"via": "phone"` (voicemail / call, telephone-filtered) or `"via": "voiceover"`: the actor's voice plays
  without them being in the scene (any cast member), captioned in quotes. Multiple sentences allowed.
* `line`: dialogue/thought above the actor's head, 6-8 words max. `"speak": true` voices it with the actor's voice
  (no caption: the line is already on screen). Without `speak` it is a silent thought shown for the whole beat.
* `hold`: minimum beat length (silent beats need it). Use 2-5 s holds after heavy moments.
* `glow`: ramp the protagonist glow to this value over `glow_time` s (default 2). Strong in love/happiness (0.8-1.0),
  dims with loss (0.3), almost gone at the lowest point (0.05-0.15), brightest at the ending (1.0).
* `music`: `cut` = music drops to silence for ~1.6 s at the reveal, then returns; `swell` = lifts the music for ~4 s.
* `camera`: move from the current framing to `zoom` (1.0-1.25) on `focus` over `time` s; holds there until the scene ends.

### Actions (`do`)

Each action may take `"at": seconds` from the beat start (default 0).

| action | fields | notes / automatic sound |
|---|---|---|
| `{"actor": id, "do": "walk", "to": anchor/x, "speed": "slow|normal|fast|run"}` | | turns to face the way, stands up first if seated. Footsteps on every heel strike, surface by set, wet in rain |
| `{"actor": id, "do": "pose", "pose": name, "dur": 0.8, "on": "bed"}` | `dur` transition | sit/stand creak, knees thud, cloth, sobs |
| `{"actor": id, "do": "turn", "face": "left|right"}` | | |
| `{"actor": id, "do": "enter"/"exit", "dur": 1.0}` | | fade in/out (memories, ghosts, leaving) |
| `{"actor": id, "do": "hold", "item": name}` | | pickup sound by item |
| `{"actor": id, "do": "drop"}` | | held item falls from the hand, lands with its sound |
| `{"actor": id, "do": "put"}` | | sets the held item down on the floor at the hand (kneel first for a gentle placement) |
| `{"actor": id, "do": "give", "to": id2}` | | item travels hand to hand |
| `{"actor": id, "do": "knock"}` | | raises fist, three knocks in sync |
| `{"object": id, "do": "show"/"hide"/"drop"}` | `dur` | drop = falls off the table with impact sound |
| `{"object": id, "do": "ring"/"vibrate"/"notify", "dur": 4}` | | phone screen lights + ringtone / buzz / chime |
| `{"set": "door", "do": "open"/"close"/"slam"}` | house | door swings, warm light inside, latch/creak/slam |
| `{"set": "monitor", "do": "beat"/"slow"/"flatline"/"off", "bpm": 60}` | hospital | ECG trace and beeps share one clock; flatline tone |
| `{"set": "car", "do": "pass", "dir": "right|left"}` | street | headlights + doppler pass |
| `{"set": "train", "do": "arrive"/"depart"/"pass"}` | station | rumble, wheel clacks, brakes, horn |
| `{"fx": "lightning"}` | | flash + thunder 0.7 s later |
| `{"fx": "shake", "amp": 1.0}` | | camera shake + sub-bass hit (shock beats, twists) |
| `{"fx": "flash"}` | | white flash (memory cut) |

### Extra sound effects (`sfx`)

Most sounds are automatic. Add these for moments that have no visible action:
`sigh`, `breath`, `sniff`, `sob`, `gasp`, `cough` (`"n": 3`), `heartbeat`, `phone_ring`, `phone_vibrate`, `notification`, `typing`, `paper`,
`pen_write`, `coins`, `cash`, `glass_down`, `glass_break`, `chair_scrape`, `door_knock`, `clock_tick`, `keys`, `bag_zip`,
`light_switch`, `cup_down`, `thunder`, `wind_gust`, `car_pass`, `car_horn`, `bird`, `church_bell`, `train_horn`,
`monitor_beep`, `flatline`, `siren`, `whoosh`, `boom`, `sub_hit`, `swell` (ends exactly at `at`), `riser`, `shimmer`.
Ambience (rain, wind, birds or crickets, city, hospital hum, cafe murmur, clock ticks) is automatic per set/light/weather.

## Pacing math

* Narration speaks about 130-145 words per minute at speed 0.92, plus pauses.
* A 12-minute film: ~1,350-1,550 narration words, 6-8 chapters, 18-30 scenes, 90-150 beats, ~30 s of cards.
* Change something visible at least every 45 s: a new beat with an action, a camera move, or a new scene.
* Always run `film.py plan` and adjust (words, `hold`, `pause`) until the total is within 10 s of the target.
