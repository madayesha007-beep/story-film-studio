"""Regret: fifty-two voice notes from a grandmother, never played until it was too late."""

from ..blueprint_kit import sec

BLUEPRINT = {
    "id": "fifty-two-voice-notes",
    "tone": "regret",
    "themes": ["grandmother", "family", "voice", "message", "busy", "work", "later", "phone", "regret", "time", "grandparent"],
    "title": "Fifty-Two Voice Notes",
    "titles": [
        "She Sent Me 52 Voice Notes. I Never Pressed Play.",
        "The Voice Note I Opened Too Late",
        "I Said 'Later' 52 Times",
        "My Grandmother's Last Voice Note",
        "Play It Before It's Too Late",
    ],
    "hooks": [
        "My grandmother sent me fifty-two voice notes. I never pressed play.",
        "Fifty-two Sundays. Fifty-two voice notes. Not one of them played.",
        "I kept saying later. Later took fifty-two Sundays from me.",
    ],
    "anchor": {"text": "fifty-two", "kind": "number"},
    "question": [
        "Whose message are you saving for later?",
        "Who's waiting for you to press play?",
        "What would her fifty-third note say to you?",
        "Which voice will you miss the most?",
        "Who are you telling later right now?",
    ],
    "characters": [
        {"id": "me", "name": "I", "role": "protagonist"},
        {"id": "nana", "name": "Nana", "role": "support", "age": "old", "markers": ["bun", "glasses"]},
        {"id": "mia", "name": "Mia", "role": "support", "markers": ["long_hair"]},
        {"id": "later", "name": "Later", "role": "concept", "label": "LATER", "palette": "violet_mystery"},
    ],
    "sections": [
        sec(
            "hook",
            "guilt",
            "bedroom",
            [
                (
                    "My grandmother sent me fifty-two voice notes. I never pressed play.",
                    {
                        "accent": ["fifty-two"],
                        "pose": {"me": "look_at_phone"},
                        "props": ["phone"],
                        "cam": "push_in",
                        "loop": "Why didn't he play them, and what was in them?",
                        "card": {
                            "type": "phone",
                            "title": "Nana",
                            "lines": ["Voice note 1:12", "Voice note 0:58", "Voice note 1:40"],
                            "count": "52 unplayed",
                        },
                    },
                ),
            ],
        ),
        sec(
            "setup",
            "warmth",
            "room_lamp",
            [
                (
                    "Every Sunday at nine, my phone buzzed. A little play button and one word. Nana. One minute, maybe two.",
                    {"props": ["phone"], "pose": {"me": "look_at_phone"}, "sfx": ["phone_vibrate"]},
                ),
                (
                    "I'd smile at her name. I really did. And then I'd swipe it away, like a weather alert.",
                    {"pose": {"me": "sad"}},
                ),
                (
                    "I was twenty-six, and I was building my own company. Eighteen-hour days. Cold coffee. A laptop that never closed.",
                    {"scene": "office", "emotion": "determination", "pose": {"me": "type"}, "sfx": ["typing"]},
                ),
                (
                    "Nana was eighty-one. She lived alone, three hours away, in a small yellow house with a loud kitchen clock.",
                    {
                        "scene": "kitchen_table",
                        "who": ["nana"],
                        "pose": {"nana": "sit"},
                        "emotion": "memory",
                        "sfx": ["clock_tick"],
                    },
                ),
                (
                    "I told myself I'd listen to her notes later. On the weekend. When things calmed down. Things never calmed down.",
                    {"scene": "office", "pose": {"me": "type"}, "loop": "Will he ever listen?"},
                ),
            ],
        ),
        sec(
            "setup",
            "memory",
            "kitchen_table",
            opt=1,
            name="soup",
            who=["me", "nana"],
            beats=[
                (
                    "When I was small, I spent every summer in that yellow house. It smelled like lemon soap and onion soup.",
                    {"pose": {"me": "sit", "nana": "stand"}},
                ),
                (
                    "Nana cooked with the radio off. She said the soup could hear her singing, and it tasted better that way.",
                    {"pose": {"nana": "hold_out"}},
                ),
                (
                    "She'd hand me the spoon first. Always me first. Then she'd wait, very serious, for my review.",
                    {"pose": {"me": "sit", "nana": "hold_out"}},
                ),
                (
                    "Ten out of ten, I'd say. Every single time. Even the time she forgot the salt.",
                    {"pose": {"nana": "arms_up"}, "emotion": "joy"},
                ),
                (
                    "She wrote my scores on the fridge door in tiny blue letters. Years and years of tens.",
                    {"loop": "What happened to the fridge full of tens?", "accent": ["tens"]},
                ),
            ],
        ),
        sec(
            "setup",
            "loneliness",
            "city_night_rain",
            opt=3,
            name="city",
            beats=[
                (
                    "Then I grew up and moved to the city. New job. New friends. A new number she wrote on her wrist so she wouldn't lose it.",
                    {"moves": {"me": "walk_right"}, "sfx": ["rain"]},
                ),
                (
                    "Calls got shorter. Then calls became texts. Then texts became voice notes, because her fingers shook too much to type.",
                    {"pose": {"me": "look_at_phone"}, "props": ["phone"]},
                ),
                (
                    "I didn't notice the shaking. I didn't notice a lot of things back then.",
                    {"pose": {"me": "sad"}, "cam": "push_in"},
                ),
                (
                    "I noticed deadlines. I noticed investors. I noticed every email with a red flag on it.",
                    {"scene": "office", "pose": {"me": "type"}, "emotion": "determination"},
                ),
            ],
        ),
        sec(
            "escalation",
            "mystery",
            "concept_space",
            who=["me", "later"],
            beats=[
                (
                    "Here's the thing about later. It's never alone. It moves in with you.",
                    {
                        "pose": {"me": "stand", "later": "arms_crossed"},
                        "moves": {"later": "enter"},
                        "accent": ["later"],
                        "loop": "What will Later cost him?",
                    },
                ),
                (
                    "Later sat next to me at every meeting. Later held my phone at every red light. Later was very patient.",
                    {"pose": {"later": "point"}},
                ),
                (
                    "Later said, she knows you love her. Later said, she'd want you to focus. Later always sounded like me.",
                    {"pose": {"later": "shrug"}},
                ),
                (
                    "By December, the little red number on my screen said fifty-two.",
                    {"accent": ["fifty-two"], "card": {"type": "counter", "value": 52, "label": "UNPLAYED"}, "emotion": "guilt"},
                ),
            ],
        ),
        sec(
            "escalation",
            "pride",
            "office",
            opt=2,
            name="launch",
            beats=[
                (
                    "In the spring, we landed our first big client. My team cheered. I stood on a chair and gave a speech about family.",
                    {"pose": {"me": "arms_up"}, "sfx": ["crowd"]},
                ),
                (
                    "Family, I said. We look after each other here. Everybody clapped. I believed every word.",
                    {"pose": {"me": "point"}},
                ),
                (
                    "That Sunday at nine, my phone buzzed in my pocket while I was still talking. I didn't even look.",
                    {"pose": {"me": "point"}, "props": ["phone"], "sfx": ["phone_vibrate"], "loop": "What was that note about?"},
                ),
                (
                    "Later, I told the screen. Later.",
                    {
                        "scene": "concept_space",
                        "who": ["me", "later"],
                        "pose": {"later": "arms_crossed"},
                        "emotion": "mystery",
                        "accent": ["Later"],
                    },
                ),
            ],
        ),
        sec(
            "escalation",
            "fear",
            "bedroom",
            opt=4,
            name="three notes",
            beats=[
                (
                    "I missed her birthday in June. I meant to call. I bought a card, wrote half of it, and left it in my bag for a month.",
                    {"props": ["letter"], "pose": {"me": "sad"}},
                ),
                (
                    "That week, three voice notes came instead of one.",
                    {
                        "accent": ["three"],
                        "card": {
                            "type": "phone",
                            "title": "Nana",
                            "lines": ["Voice note 2:05", "Voice note 0:31", "Voice note 1:16"],
                        },
                    },
                ),
                (
                    "Three. She never sent three. Something in my stomach turned over, just for a second.",
                    {"pose": {"me": "hold_chest"}, "loop": "Why three notes in one week?", "sfx": ["heartbeat"]},
                ),
                (
                    "I put the phone face down on the table. I told myself she was just bored. Old people get bored, I said.",
                    {"pose": {"me": "stand"}, "props": ["phone"]},
                ),
                ("I went to bed early that night. I didn't sleep.", {"pose": {"me": "lie_in_bed"}}),
            ],
        ),
        sec(
            "escalation",
            "mystery",
            "concept_space",
            opt=6,
            name="later grows",
            who=["me", "later"],
            beats=[
                ("Later got bigger that year. Later had its own key to my apartment.", {"pose": {"later": "arms_crossed"}}),
                (
                    "When my mom asked if I'd called Nana, Later answered for me. Yes, of course. Last week.",
                    {"pose": {"later": "shrug"}, "emotion": "guilt"},
                ),
                (
                    "It was so easy. That's what scares me now. Lying to the people you love is so easy when you're busy.",
                    {"pose": {"me": "head_in_hands"}, "cam": "push_in"},
                ),
                ("I never once asked Later what it was taking from me in return.", {"loop": "What has Later already taken?"}),
            ],
        ),
        sec(
            "escalation",
            "warmth",
            "kitchen_table",
            opt=8,
            name="the visit",
            who=["me", "nana"],
            beats=[
                (
                    "I did visit once that year. One afternoon in August. I kept my laptop open on her kitchen table the whole time.",
                    {"pose": {"me": "type", "nana": "sit"}, "sfx": ["typing"]},
                ),
                (
                    "She made the onion soup. She handed me the spoon first, and she waited for my review.",
                    {"pose": {"nana": "hold_out"}},
                ),
                (
                    "I said it's good, Nana, without looking up. She smiled anyway. She wrote something on the fridge.",
                    {"pose": {"nana": "stand"}, "loop": "What did she write on the fridge?"},
                ),
                (
                    "I left before dinner. Traffic, I said. She waved from the porch until my car turned the corner.",
                    {"scene": "house", "pose": {"nana": "wave"}, "emotion": "loneliness"},
                ),
            ],
        ),
        sec(
            "setup",
            "warmth",
            "bedroom",
            opt=9,
            name="first note",
            beats=[
                (
                    "The very first note came on a cold Sunday in January. I remember the date because it was the day we signed our first office lease.",
                    {"pose": {"me": "look_at_phone"}, "props": ["phone"], "sfx": ["phone_vibrate"]},
                ),
                (
                    "I saw her name and I thought, that's sweet. She figured out voice notes. I'll listen tonight.",
                    {"pose": {"me": "stand"}},
                ),
                (
                    "That night I fell asleep on the couch with my shoes on and my laptop warm on my chest. The note stayed unplayed. So did the next one.",
                    {"pose": {"me": "lie_in_bed"}, "emotion": "loneliness"},
                ),
                (
                    "Looking back, that's how it starts. Not with a big decision. With one tiny tonight that never comes.",
                    {"pose": {"me": "sad"}, "cam": "push_in", "loop": "How many tonights will he skip?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "fear",
            "office",
            opt=10,
            name="the pitch",
            beats=[
                (
                    "In March, our biggest investor walked out of a meeting halfway through my pitch. Just stood up and left.",
                    {"pose": {"me": "point"}, "emotion": "fear"},
                ),
                (
                    "For two weeks, I didn't go home. I slept under my desk. I showered at the gym across the street.",
                    {"pose": {"me": "sit"}, "emotion": "determination"},
                ),
                (
                    "My phone buzzed on Sunday at nine, like always. I turned it face down. I had a company to save.",
                    {"pose": {"me": "type"}, "props": ["phone"], "sfx": ["phone_vibrate"]},
                ),
                (
                    "We saved it. Barely. Nobody saved the Sundays. I didn't even know they needed saving.",
                    {"pose": {"me": "arms_up"}, "emotion": "triumph", "loop": "What did saving the company cost?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "fear",
            "room_lamp",
            opt=11,
            name="mom warns",
            beats=[
                (
                    "In May, my mom called. Not a voice note. A real call, which meant it mattered.",
                    {"pose": {"me": "phone_to_ear"}, "props": ["phone"], "sfx": ["phone_ring"]},
                ),
                (
                    "Nana's forgetting things, she said. She left the stove on twice. She keeps asking if you're eating.",
                    {"pose": {"me": "phone_to_ear"}},
                ),
                (
                    "I said I'd go see her soon. I said it like a promise. I even put it in my calendar. Visit Nana, question mark.",
                    {"pose": {"me": "type"}, "card": {"type": "phone", "title": "Calendar", "lines": ["Visit Nana?"]}},
                ),
                (
                    "Then I moved it to June. Then to July. The question mark never went away.",
                    {"pose": {"me": "sad"}, "loop": "Will he make it in time?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "guilt",
            "city_night_rain",
            opt=12,
            name="the almost",
            beats=[
                (
                    "One night in October, I almost played one. Number forty. I was at a gas station, in the rain, waiting for the pump to click.",
                    {"pose": {"me": "look_at_phone"}, "props": ["phone"], "sfx": ["rain"]},
                ),
                (
                    "My thumb was right on the play button. I could see her name. I could almost hear her already.",
                    {"pose": {"me": "look_at_phone"}, "cam": "close", "accent": ["forty"]},
                ),
                (
                    "And then my work phone rang. A client with a problem. I answered it, and I talked for an hour, and I drove home.",
                    {"pose": {"me": "phone_to_ear"}, "sfx": ["phone_ring"]},
                ),
                (
                    "Number forty stayed exactly where it was. So close. One thumb away.",
                    {"pose": {"me": "sad"}, "loop": "What was in number forty?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "loneliness",
            "room_lamp",
            opt=13,
            name="christmas",
            beats=[
                (
                    "At Christmas, I sent her a gift card instead of driving up. A nice one. I paid extra for the gold envelope.",
                    {"props": ["gift"], "pose": {"me": "hold_out"}},
                ),
                (
                    "She sent a voice note that night. I guessed it said thank you. I never checked.",
                    {"pose": {"me": "look_at_phone"}, "props": ["phone"]},
                ),
                (
                    "I found out later she never used the card. She kept it on the fridge, next to my scores. Still in the gold envelope.",
                    {"scene": "kitchen_table", "who": ["nana"], "pose": {"nana": "stand"}, "emotion": "memory"},
                ),
            ],
        ),
        sec(
            "escalation",
            "pride",
            "office",
            opt=14,
            name="sam",
            beats=[
                (
                    "There was a guy on my team named Sam. Every Sunday evening, he stepped out of the office for exactly ten minutes.",
                    {"pose": {"me": "type"}},
                ),
                (
                    "One night I asked him where he kept disappearing to. He said, I call my dad. Every Sunday. Ten minutes, no matter what.",
                    {"pose": {"me": "arms_crossed"}},
                ),
                (
                    "I laughed. I actually laughed. I said, must be nice to have that kind of time.",
                    {"pose": {"me": "shrug"}, "emotion": "pride"},
                ),
                (
                    "Sam didn't laugh back. He just said, it's not time I have. It's time I take. Then he went outside and made his call.",
                    {"pose": {"me": "sad"}, "emotion": "guilt", "loop": "Will he understand what Sam meant?"},
                ),
            ],
        ),
        sec(
            "setup",
            "memory",
            "kitchen_table",
            opt=15,
            name="recipe card",
            beats=[
                (
                    "In February, an envelope came in the mail. Her handwriting on the front, a little crooked. Inside was a recipe card.",
                    {"props": ["letter"], "pose": {"me": "read"}},
                ),
                (
                    "Onion soup. Every step, in tiny blue letters. And at the bottom, underlined twice. For when you're tired.",
                    {"pose": {"me": "read"}, "accent": ["tired"], "cam": "close"},
                ),
                (
                    "I stuck it on my own fridge, and I never made the soup. I ordered noodles almost every night that year.",
                    {"pose": {"me": "sad"}},
                ),
            ],
        ),
        sec(
            "turn",
            "grief",
            "hospital",
            who=["me", "mia"],
            beats=[
                ("Then.", {"pose": {"me": "stand"}, "cam": "hold", "mus": 0.1}),
                (
                    "A Tuesday. Not a Sunday. My sister Mia called me at work. Mia never calls.",
                    {
                        "pose": {"me": "phone_to_ear", "mia": "phone_to_ear"},
                        "props": ["phone"],
                        "sfx": ["phone_ring"],
                        "palette": "grief_grey",
                    },
                ),
                (
                    "Nana passed away in her sleep. Peacefully, the doctor said. Her phone was on the pillow next to her.",
                    {"pose": {"me": "head_in_hands", "mia": "cry"}, "cam": "shake", "sfx": ["sub_hit"], "mus": 0.2},
                ),
            ],
        ),
        sec(
            "consequence",
            "grief",
            "kitchen_table",
            beats=[
                (
                    "That night, I drove to the yellow house. I sat on her kitchen floor, and I pressed play. Number one.",
                    {"pose": {"me": "sit"}, "props": ["phone"], "cam": "push_in", "accent": ["play"]},
                ),
                (
                    "It was about the weather. The tomatoes. Whether I was eating enough. Whether the city was too loud.",
                    {"pose": {"me": "sit"}},
                ),
                (
                    "Number nine was her singing to the soup. Number thirty was her laughing at a pigeon for a full minute.",
                    {"pose": {"me": "cry"}, "emotion": "memory"},
                ),
                (
                    "None of them asked me to call back. Not one. She never asked me for anything.",
                    {"pose": {"me": "head_in_hands"}},
                ),
            ],
        ),
        sec(
            "consequence",
            "grief",
            "kitchen_table",
            opt=1,
            name="fridge",
            beats=[
                (
                    "Around midnight, I stood up to get water, and I saw the fridge door.",
                    {"pose": {"me": "stand"}, "moves": {"me": "walk_right"}},
                ),
                (
                    "My scores were still there. Every ten I ever gave her soup. Twenty years of tens, in tiny blue letters.",
                    {"pose": {"me": "hold_chest"}, "accent": ["tens"], "emotion": "memory"},
                ),
                (
                    "And under them, the line she wrote in August. Seven out of ten. He didn't look up.",
                    {"pose": {"me": "cry"}, "accent": ["Seven"], "cam": "close"},
                ),
                (
                    "She knew. She knew the whole time, and she still sent the next note, and the one after that.",
                    {"pose": {"me": "sit"}, "emotion": "guilt"},
                ),
            ],
        ),
        sec(
            "consequence",
            "guilt",
            "concept_space",
            opt=5,
            name="later leaves",
            who=["me", "later"],
            beats=[
                (
                    "Later came to the funeral. It stood in the back in a dark coat and didn't say a word.",
                    {"pose": {"later": "stand"}},
                ),
                (
                    "For the first time, I looked straight at it. You don't get to stay, I said.",
                    {"pose": {"me": "point", "later": "shrug"}, "emotion": "anger"},
                ),
                (
                    "And Later just walked away, the way it always does. It never has to pay for anything. You do.",
                    {"moves": {"later": "exit"}, "pose": {"me": "sad"}},
                ),
            ],
        ),
        sec(
            "consequence",
            "loneliness",
            "city_night_rain",
            opt=7,
            name="back to work",
            beats=[
                (
                    "I went back to the office a week later. Same desk. Same cold coffee. Same red numbers.",
                    {"scene": "office", "pose": {"me": "sit"}},
                ),
                (
                    "But every Sunday at nine, my phone stayed quiet. That silence was the loudest thing I've ever heard.",
                    {"pose": {"me": "look_at_phone"}, "props": ["phone"], "sfx": ["rain"]},
                ),
                (
                    "I kept checking anyway. Every Sunday. Nine o'clock. Nothing.",
                    {"pose": {"me": "sad"}, "card": {"type": "clock", "text": "SUNDAY 9:00"}},
                ),
            ],
        ),
        sec(
            "consequence",
            "grief",
            "kitchen_table",
            opt=9,
            name="the house",
            who=["me", "mia"],
            beats=[
                (
                    "A week later, Mia and I cleaned out the yellow house. We didn't talk much. We didn't need to.",
                    {"pose": {"me": "stand", "mia": "sad"}},
                ),
                (
                    "The kitchen clock was still ticking. Loud as ever. Like it didn't know.",
                    {"sfx": ["clock_tick"], "card": {"type": "clock", "text": "9:00"}},
                ),
                (
                    "I found a notebook by the phone. A list of things to tell me. Ask if he's sleeping. Tell him about the pigeon. Don't make him feel guilty.",
                    {"props": ["book"], "pose": {"me": "read"}, "accent": ["guilty"]},
                ),
                ("That last line broke me. She was protecting me from my own silence.", {"pose": {"me": "head_in_hands"}}),
            ],
        ),
        sec(
            "consequence",
            "grief",
            "room_lamp",
            opt=10,
            name="mia",
            who=["me", "mia"],
            beats=[
                (
                    "On the drive home, Mia told me something. She said Nana used to call my number on purpose when she knew I wouldn't pick up.",
                    {"scene": "road", "pose": {"me": "sit", "mia": "sit"}},
                ),
                ("Why, I asked. Mia looked out the window for a long time.", {"scene": "road", "pose": {"mia": "look_back"}}),
                (
                    "She said, so she could hear your voicemail greeting. Your voice. Just for a few seconds.",
                    {"pose": {"me": "cry", "mia": "sad"}, "cam": "push_in"},
                ),
            ],
        ),
        sec(
            "consequence",
            "warmth",
            "kitchen_table",
            opt=11,
            name="the soup",
            who=["me", "mia"],
            beats=[
                (
                    "The next Sunday, I finally made the soup. Mia came over. I followed the card, every tiny blue step.",
                    {"pose": {"me": "stand", "mia": "sit"}, "props": ["letter"]},
                ),
                (
                    "It was not good. Too much salt. Mia ate the whole bowl anyway, and then she asked for my review.",
                    {"pose": {"mia": "hold_out"}},
                ),
                (
                    "Seven out of ten, I said. And we both laughed until we cried, because that was the only score that ever mattered.",
                    {"pose": {"me": "cry", "mia": "cry"}, "accent": ["Seven"]},
                ),
            ],
        ),
        sec(
            "payoff",
            "hope",
            "room_lamp",
            beats=[
                (
                    "I saved one note for last. Number fifty-two. She recorded it the night before. Forty seconds long.",
                    {"accent": ["fifty-two"], "pose": {"me": "look_at_phone"}, "props": ["phone"], "cam": "push_in", "mus": 0.3},
                ),
                (
                    "You don't have to call back, sweetheart. I just wanted you to hear a voice that's proud of you.",
                    {"pose": {"me": "cry"}, "cam": "close", "mus": 0.6},
                ),
                (
                    "Now every Sunday at nine, I send one too. To my mom. To Mia. To a friend I've been ignoring. Fifty-two a year.",
                    {
                        "pose": {"me": "phone_to_ear"},
                        "props": ["phone"],
                        "accent": ["fifty-two"],
                        "palette": "dawn_pink",
                        "mus": 0.8,
                    },
                ),
            ],
        ),
        sec(
            "question",
            "hope",
            "room_lamp",
            beats=[
                ("So let me ask you. Whose message are you saving for later?", {"pose": {"me": "look_up"}, "cam": "hold"}),
            ],
        ),
    ],
}
