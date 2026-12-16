"""Original story blueprints written for Story Film Studio (offline generator). One module per tone."""

from . import discipline, gratitude, humility, redemption, regret, resilience

ALL = [
    regret.BLUEPRINT,
    redemption.BLUEPRINT,
    discipline.BLUEPRINT,
    gratitude.BLUEPRINT,
    humility.BLUEPRINT,
    resilience.BLUEPRINT,
]
BY_ID = {b["id"]: b for b in ALL}

THUMBS = {
    "fifty-two-voice-notes": ["52 voice notes", "I never pressed play"],
    "seven-dollars": ["I stole $7", "She skipped lunch"],
    "four-hundred-mornings": ["400 mornings", "Talent slept in"],
    "forty-seconds": ["40 seconds", "He always waited"],
    "fourteenth-floor": ["I called my dad sir", "Floor 14"],
    "twenty-three-letters": ["23 rejections", "I kept every no"],
}
for _b in ALL:
    _b.setdefault("thumbs", THUMBS.get(_b["id"], []))
