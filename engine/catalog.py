"""Names the timeline may use. Kept dependency-free so validation is instant."""

# sound effects a beat may trigger explicitly ("sfx": [...]); most action sounds are automatic.
SFX = {
    # human
    "sigh": "long tired exhale",
    "breath": "inhale + exhale",
    "sniff": "two short sniffs",
    "sob": "shaky crying breaths",
    "gasp": "sharp shocked inhale",
    "cough": "two or three coughs (n)",
    "heartbeat": "lub-dub x4",
    # objects / home
    "phone_ring": "ringtone (use object 'ring' to also light the phone)",
    "phone_vibrate": "buzz",
    "notification": "message chime",
    "typing": "keyboard burst (2 s)",
    "paper": "paper rustle",
    "pen_write": "pen scratching",
    "coins": "coins dropped on a table",
    "cash": "banknotes counted",
    "glass_down": "glass set on a table",
    "glass_break": "glass shatter",
    "chair_scrape": "chair dragged",
    "door_knock": "three knocks",
    "clock_tick": "four ticks",
    "keys": "key jingle",
    "bag_zip": "zipper",
    "light_switch": "switch click",
    "cup_down": "mug on table",
    # world
    "thunder": "distant thunder roll",
    "wind_gust": "gust of wind",
    "car_pass": "car passing",
    "car_horn": "distant horn",
    "bird": "a few chirps",
    "church_bell": "distant bell",
    "train_horn": "train horn",
    "monitor_beep": "single monitor beep",
    "flatline": "monitor flatline tone",
    "siren": "distant siren",
    "tire_screech": "tyres skidding",
    "crowd": "crowd murmur swelling to a cheer",
    # cinematic
    "whoosh": "transition whoosh",
    "boom": "deep cinematic boom",
    "sub_hit": "sub-bass hit (twists)",
    "swell": "reverse swell into a cut",
    "riser": "tension riser (3 s)",
    "shimmer": "soft magical shimmer",
}

MOODS = {
    "tender": "warm love theme, major, soft piano arpeggios",
    "memory": "nostalgic flashback, music-box bells over maj7 piano",
    "uneasy": "something is wrong, minor pad with low pulse",
    "tension": "suspense before a reveal, drone + heartbeat pulse",
    "heartbreak": "the wound, minor piano + strings",
    "empty": "numb aftermath, sparse notes over a drone",
    "hope": "rising, major, fuller piano + strings + bells",
    "tragic": "dark strings, slow minor lament",
    "silence": "no music (ambience and SFX only)",
}

WEATHERS = ["none", "rain", "heavy_rain", "snow", "leaves", "specks", "fog", "sunrise", "fireflies", "rays", "dust"]

CAMERAS = {
    "wide": "static full stage",
    "push_in": "slow push toward focus (1.0 -> 1.16)",
    "slow_push": "very slow push (1.0 -> 1.08)",
    "close": "held close-up on focus (1.22)",
    "pull_out": "start close on focus, pull back to wide",
    "pan_left": "slow pan right-to-left",
    "pan_right": "slow pan left-to-right",
    "drift": "gentle sideways drift",
    "drift_right": "gentle sideways drift the other way",
    "hold": "static framing, slightly closer than wide",
    "rack_focus": "starts blurred, pulls into focus",
}

AGES = ["child", "adult", "old"]
MARKERS = ["long_hair", "dress", "cap", "tie", "bun", "bow", "glasses", "beard", "cane"]
GAITS = ["slow", "normal", "fast", "run"]

ACTOR_ACTIONS = ["walk", "pose", "turn", "enter", "exit", "hold", "drop", "put", "give", "knock"]
OBJECT_ACTIONS = ["show", "hide", "drop", "ring", "vibrate", "notify"]
SET_ACTIONS = {
    "door": ["open", "close", "slam"],
    "monitor": ["beat", "slow", "flatline", "off"],
    "car": ["pass"],
    "train": ["arrive", "depart", "pass"],
}
FX_ACTIONS = ["lightning", "shake", "flash"]  # flash takes an optional "color"
SET_FEATURE_OF = {"door": ["house"], "monitor": ["hospital"], "car": ["street", "road", "bridge"], "train": ["station"]}
