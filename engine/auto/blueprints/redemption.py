"""Redemption: seven dollars stolen from a mother's lunch jar, repaid twenty years later."""

from ..blueprint_kit import sec

BLUEPRINT = {
    "id": "seven-dollars",
    "tone": "redemption",
    "themes": ["mother", "mom", "money", "steal", "stole", "school", "lunch", "poor", "sacrifice", "redemption", "son", "guilt"],
    "title": "Seven Dollars",
    "titles": [
        "I Stole $7 From My Mom. It Cost Her 5 Lunches.",
        "The Seven Dollars I Owed My Mother",
        "She Knew I Stole It. She Said Nothing for 20 Years.",
        "My Mom's Lunch Jar",
        "How I Paid Back Seven Dollars",
    ],
    "hooks": [
        "I stole seven dollars from my mom. It cost her five lunches.",
        "Seven dollars. That's what I took. She paid for it all week.",
        "My mom knew I stole from her. She waited twenty years.",
    ],
    "anchor": {"text": "seven dollars", "kind": "object"},
    "question": [
        "What did someone quietly pay for you?",
        "Who skipped lunch so you could eat?",
        "What do you still owe someone who never asked?",
        "Who is waiting for you to make it right?",
        "What will your seven dollars be?",
    ],
    "characters": [
        {"id": "me", "name": "I", "role": "protagonist"},
        {"id": "mom", "name": "Mom", "role": "support", "markers": ["long_hair", "dress"]},
        {"id": "leo", "name": "Leo", "role": "support", "markers": ["cap"]},
        {"id": "kid", "name": "Sami", "role": "support", "age": "child", "markers": ["cap"]},
        {"id": "shame", "name": "Shame", "role": "concept", "label": "SHAME", "palette": "cold_blue"},
    ],
    "sections": [
        sec(
            "hook",
            "guilt",
            "kitchen_table",
            [
                (
                    "I stole seven dollars from my mom. It cost her five lunches.",
                    {
                        "accent": ["seven dollars"],
                        "pose": {"me": "stand"},
                        "props": ["cash"],
                        "cam": "push_in",
                        "loop": "How did seven dollars cost five lunches?",
                        "card": {"type": "counter", "value": 7, "label": "DOLLARS"},
                    },
                ),
            ],
        ),
        sec(
            "setup",
            "warmth",
            "kitchen_table",
            who=["me", "mom"],
            beats=[
                (
                    "My mom worked double shifts at a laundromat. Ten hours of other people's towels, every single day.",
                    {"pose": {"mom": "hunch", "me": "sit"}},
                ),
                (
                    "On top of our fridge sat an old coffee jar. She'd written one word on a strip of tape. Lunch.",
                    {"props": ["cup"], "accent": ["Lunch"], "pose": {"mom": "reach"}},
                ),
                (
                    "Every night she dropped her coins in. Every morning she took out just enough for a sandwich. That jar was her whole lunch plan.",
                    {"pose": {"mom": "hold_out"}, "sfx": ["keys"]},
                ),
                (
                    "I was fourteen. I didn't think about sandwiches. I thought about Leo.",
                    {"pose": {"me": "sad"}, "loop": "Who was Leo, and why did he matter?"},
                ),
            ],
        ),
        sec(
            "setup",
            "joy",
            "park",
            opt=1,
            name="leo",
            who=["me", "leo"],
            beats=[
                (
                    "Leo was the coolest kid in our grade. He had new sneakers every season and a laugh that made teachers nervous.",
                    {"pose": {"leo": "arms_crossed", "me": "stand"}},
                ),
                (
                    "Everybody wanted to sit with Leo. I wanted it more than anything. I practiced jokes in the mirror for him.",
                    {"pose": {"me": "shrug"}},
                ),
                (
                    "That fall, Leo's whole crowd was playing the same new game. If you didn't have it, you didn't exist.",
                    {"pose": {"leo": "point"}, "emotion": "pride"},
                ),
                (
                    "It cost seven dollars to unlock the good parts. I had zero dollars and one very bad idea.",
                    {
                        "accent": ["seven dollars"],
                        "pose": {"me": "look_back"},
                        "emotion": "fear",
                        "loop": "Will he really take it?",
                    },
                ),
            ],
        ),
        sec(
            "setup",
            "memory",
            "kitchen_table",
            opt=3,
            name="laundromat",
            who=["me", "mom"],
            beats=[
                (
                    "When I was little, she used to bring me to the laundromat after school. I did my homework on top of the warm dryers.",
                    {"scene": "cafe", "pose": {"me": "sit", "mom": "stand"}},
                ),
                (
                    "She folded towels so fast her hands looked like birds. And she hummed the same song every day, always off-key.",
                    {"scene": "cafe", "pose": {"mom": "hold_out"}},
                ),
                (
                    "If I finished my homework, she'd buy me one hot chocolate from the machine. Seventy-five cents. She never got one for herself.",
                    {"scene": "cafe", "props": ["cup"], "pose": {"me": "sit"}},
                ),
                (
                    "I never asked why. Kids don't ask why. They just drink the hot chocolate.",
                    {"scene": "cafe", "pose": {"me": "sad"}, "emotion": "guilt"},
                ),
            ],
        ),
        sec(
            "setup",
            "warmth",
            "room_lamp",
            opt=5,
            name="her shoes",
            who=["me", "mom"],
            beats=[
                (
                    "She had one pair of work shoes. Grey. The soles were so thin she could feel every crack in the sidewalk.",
                    {"props": ["shoes"], "pose": {"mom": "sit"}},
                ),
                (
                    "Every winter she said, next month I'll get new ones. Next month never had enough money in it.",
                    {"pose": {"mom": "shrug"}},
                ),
                (
                    "But my school shoes were always new. Every September. She made sure of that, no matter what.",
                    {"pose": {"me": "stand"}, "loop": "What else was she giving up for him?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "fear",
            "kitchen_table",
            beats=[
                (
                    "One Sunday night, when she was asleep on the couch, I climbed on a chair and opened the jar.",
                    {"pose": {"me": "reach"}, "props": ["cup"], "sfx": ["heartbeat"], "cam": "push_in"},
                ),
                (
                    "A five, two ones, and a lot of coins. I took the five and the two ones. Seven dollars. My hands were shaking.",
                    {"accent": ["Seven dollars"], "props": ["cash"], "pose": {"me": "hold_out"}},
                ),
                (
                    "The next day, I unlocked the game. Leo saw it and said, finally. Then he let me sit at his table.",
                    {"scene": "park", "who": ["me", "leo"], "pose": {"leo": "point", "me": "arms_up"}, "emotion": "pride"},
                ),
                (
                    "That night, my mom counted the jar. She counted it twice. Then she looked at me across the kitchen.",
                    {"who": ["me", "mom"], "pose": {"mom": "stand", "me": "sad"}, "cam": "close", "sfx": ["paper"]},
                ),
                (
                    "She didn't say a word. She just put the jar back and went to bed.",
                    {"who": ["me", "mom"], "pose": {"mom": "sad"}, "loop": "Why didn't she say anything?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "guilt",
            "kitchen_table",
            opt=2,
            name="the week",
            who=["me", "mom"],
            beats=[
                ("That week she came home later than usual. She looked grey around the eyes.", {"pose": {"mom": "hunch"}}),
                (
                    "At dinner she slid half her plate onto mine. I'm not hungry, she said. I ate it. I was fourteen. I was always hungry.",
                    {"pose": {"mom": "hold_out", "me": "sit"}},
                ),
                (
                    "On Thursday she fell asleep at the table with her coat still on. On Friday she said, I'm not hungry, again.",
                    {"pose": {"mom": "sad"}, "accent": ["not hungry"]},
                ),
                (
                    "I told myself she was dieting. It's amazing what you can tell yourself when the truth would hurt you.",
                    {"pose": {"me": "sad"}, "cam": "push_in", "loop": "What was she really doing?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "anger",
            "park",
            opt=4,
            name="leo drops him",
            who=["me", "leo"],
            beats=[
                (
                    "Leo's table lasted three weeks. Then a newer game came out, and I didn't have that one.",
                    {"pose": {"leo": "arms_crossed", "me": "stand"}},
                ),
                (
                    "He didn't even make a scene. He just stopped saving me a seat. That was worse.",
                    {"pose": {"leo": "look_back"}, "moves": {"leo": "walk_out"}},
                ),
                (
                    "Seven dollars. That's what a seat at Leo's table was worth. Three weeks of laughing at jokes I didn't like.",
                    {"pose": {"me": "head_in_hands"}, "accent": ["Seven dollars"], "emotion": "shame"},
                ),
            ],
        ),
        sec(
            "escalation",
            "mystery",
            "concept_space",
            opt=6,
            name="shame moves in",
            who=["me", "shame"],
            beats=[
                (
                    "That's when Shame moved in. It wasn't loud. It just sat at the end of my bed every night.",
                    {"moves": {"shame": "enter"}, "pose": {"shame": "arms_crossed", "me": "sit"}, "accent": ["Shame"]},
                ),
                (
                    "Shame said, don't bring it up. She'll be disappointed. Shame said, it was only seven dollars.",
                    {"pose": {"shame": "shrug"}},
                ),
                (
                    "So I didn't bring it up. Not that year. Not the next. Shame is very good at waiting.",
                    {"pose": {"me": "sad"}, "loop": "How long will Shame keep him quiet?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "determination",
            "office",
            opt=7,
            name="growing up",
            beats=[
                (
                    "I grew up. I worked hard. I got a scholarship, then a good job, then a better one.",
                    {"pose": {"me": "type"}, "emotion": "determination"},
                ),
                (
                    "I bought my mom things. A new couch. A warm coat. Even the expensive shoes, finally.",
                    {"props": ["shoes"], "pose": {"me": "hold_out"}, "emotion": "pride"},
                ),
                (
                    "But every gift had a little voice inside it. It said, this is for the jar. And I never said it out loud.",
                    {"pose": {"me": "sad"}, "emotion": "guilt"},
                ),
                ("You can pay back a lot of money and still owe seven dollars.", {"accent": ["seven dollars"], "cam": "push_in"}),
            ],
        ),
        sec(
            "escalation",
            "warmth",
            "room_lamp",
            opt=8,
            name="my son",
            who=["me", "kid"],
            beats=[
                (
                    "Then I had a son of my own. Sami. He has my nose and his grandmother's off-key humming.",
                    {"pose": {"kid": "stand", "me": "stand"}, "emotion": "joy"},
                ),
                (
                    "When he turned seven, he asked me for money for a game everyone at school had.",
                    {"pose": {"kid": "hold_out"}, "accent": ["seven"]},
                ),
                (
                    "I gave it to him. And then I sat in the car outside his school for twenty minutes and couldn't breathe.",
                    {"scene": "road", "pose": {"me": "head_in_hands"}, "emotion": "guilt", "loop": "Why did that break him?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "calm",
            "kitchen_table",
            opt=9,
            name="sunday dinners",
            who=["me", "mom"],
            beats=[
                (
                    "We had dinner at Mom's every Sunday. She still made too much food. She still slid half her plate onto mine.",
                    {"pose": {"mom": "hold_out", "me": "sit"}},
                ),
                (
                    "Some nights I almost said it. The words were right behind my teeth. I remember the jar, Mom.",
                    {"pose": {"me": "sit"}, "cam": "close"},
                ),
                (
                    "And every time, Shame tapped me on the shoulder, and I asked for more potatoes instead.",
                    {"pose": {"me": "shrug"}, "emotion": "shame"},
                ),
            ],
        ),
        sec(
            "escalation",
            "memory",
            "cafe",
            opt=10,
            name="last shift",
            who=["me", "mom"],
            beats=[
                (
                    "When I was thirty-four, the laundromat closed for good. The owner was retiring. Mom worked the last shift.",
                    {"pose": {"mom": "stand"}},
                ),
                (
                    "I came to help her pack. Twenty-six years of her life fit into two cardboard boxes.",
                    {"pose": {"me": "hold_out"}, "props": ["bag"]},
                ),
                (
                    "In the second box, under a pile of old receipts, was a small green notebook.",
                    {"props": ["book"], "pose": {"me": "kneel"}, "cam": "push_in", "loop": "What's in the green notebook?"},
                ),
            ],
        ),
        sec(
            "setup",
            "warmth",
            "city_night_rain",
            opt=11,
            name="gloves",
            who=["me", "mom"],
            beats=[
                (
                    "In winter, she walked me to the bus stop before her shift. It was still dark. Our breath made little clouds.",
                    {"scene": "empty_street", "pose": {"mom": "stand", "me": "stand"}},
                ),
                (
                    "One morning I forgot my gloves. She took hers off and pushed them onto my hands without a word.",
                    {"scene": "empty_street", "pose": {"mom": "hold_out"}},
                ),
                (
                    "She folded towels all day with bare, cracked hands. I didn't find that out until years later either.",
                    {"scene": "cafe", "who": ["mom"], "pose": {"mom": "hunch"}, "emotion": "memory"},
                ),
            ],
        ),
        sec(
            "escalation",
            "guilt",
            "kitchen_table",
            opt=12,
            name="the lie",
            who=["me", "mom"],
            beats=[
                (
                    "That Friday at dinner, she asked me what was new at school. She always asked. She always listened.",
                    {"pose": {"mom": "sit", "me": "sit"}},
                ),
                (
                    "Nothing, I said. Nothing's new. And right then, the game music started playing from my phone in my pocket.",
                    {"props": ["phone"], "sfx": ["notification"], "cam": "close"},
                ),
                (
                    "She heard it. I know she heard it. She just nodded and said, that's good, baby. Eat your peas.",
                    {"pose": {"mom": "sad"}, "loop": "Why does she keep letting it go?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "joy",
            "room_lamp",
            opt=13,
            name="acceptance",
            who=["me", "mom"],
            beats=[
                (
                    "At eighteen, I got into college. Full scholarship. My mom read the letter three times standing in the doorway.",
                    {"props": ["letter"], "pose": {"mom": "read", "me": "stand"}},
                ),
                (
                    "Then she sat down on the floor and cried into her laundromat apron. I'd never seen her sit on the floor.",
                    {"pose": {"mom": "cry"}},
                ),
                (
                    "I said, I'll pay you back for everything one day. She laughed and said, you'll pay me back by being happy. That's the deal.",
                    {"pose": {"mom": "hug", "me": "hug"}, "loop": "Can he keep that deal with a secret?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "guilt",
            "office",
            opt=14,
            name="the speech",
            beats=[
                (
                    "At my first big job, I gave a speech about where I came from. A single mom. A laundromat. Hard work.",
                    {"pose": {"me": "point"}, "sfx": ["crowd"], "emotion": "pride"},
                ),
                (
                    "People clapped. Somebody cried. My boss shook my hand and said, your mother must be proud.",
                    {"pose": {"me": "arms_up"}},
                ),
                (
                    "I smiled and said, she is. And all I could think about was a coffee jar with a piece of tape on it.",
                    {"pose": {"me": "sad"}, "emotion": "guilt", "accent": ["coffee jar"]},
                ),
            ],
        ),
        sec(
            "escalation",
            "determination",
            "cafe",
            opt=15,
            name="first paycheck",
            who=["me", "mom"],
            beats=[
                (
                    "My first real paycheck, I took her to a restaurant with cloth napkins. She ordered the cheapest thing on the menu out of habit.",
                    {"pose": {"mom": "sit", "me": "sit"}},
                ),
                (
                    "I said, Mom, get the steak. She said, I'm not that hungry. Those words again.",
                    {"pose": {"me": "point", "mom": "shrug"}, "accent": ["not that hungry"], "emotion": "guilt"},
                ),
                (
                    "I paid the bill, and on the drive home I almost told her. Almost. I turned up the radio instead.",
                    {"scene": "road", "pose": {"me": "sit"}, "loop": "When will he finally say it?"},
                ),
            ],
        ),
        sec(
            "turn",
            "grief",
            "cafe",
            who=["me"],
            beats=[
                ("I opened it.", {"pose": {"me": "read"}, "props": ["book"], "cam": "hold", "mus": 0.1}),
                (
                    "It was her budget. Every week for years, in pencil. And one page had a date I knew by heart.",
                    {"pose": {"me": "read"}, "palette": "grief_grey"},
                ),
                (
                    "Seven short. Skip lunch, Monday to Friday. Don't tell him. He'll tell me when he's ready.",
                    {
                        "accent": ["Seven short"],
                        "pose": {"me": "kneel_cry"},
                        "cam": "shake",
                        "sfx": ["sub_hit"],
                        "mus": 0.2,
                        "card": {
                            "type": "phone",
                            "title": "Green notebook",
                            "lines": ["Seven short.", "Skip lunch Mon-Fri.", "Don't tell him."],
                        },
                    },
                ),
            ],
        ),
        sec(
            "consequence",
            "guilt",
            "road",
            beats=[
                (
                    "I sat in my car in the parking lot until it got dark. I read that line maybe a hundred times.",
                    {"pose": {"me": "sit"}, "props": ["book"]},
                ),
                (
                    "She knew. She knew that same night. She skipped five lunches, worked five double shifts, and still slid her plate onto mine.",
                    {"pose": {"me": "head_in_hands"}, "accent": ["five lunches"]},
                ),
                ("And then she waited. Not for the money. For me.", {"pose": {"me": "cry"}, "cam": "push_in"}),
            ],
        ),
        sec(
            "consequence",
            "shame",
            "concept_space",
            opt=2,
            name="shame leaves",
            who=["me", "shame"],
            beats=[
                (
                    "Shame was in the passenger seat, like always. But for once, it had nothing to say.",
                    {"pose": {"shame": "sit", "me": "sit"}},
                ),
                (
                    "I realized Shame had never protected her. It only protected me. From one hard conversation.",
                    {"pose": {"me": "point", "shame": "shrug"}, "emotion": "anger"},
                ),
                (
                    "I opened the door and told it to get out. Twenty years late, but I said it.",
                    {"moves": {"shame": "exit"}, "pose": {"me": "stand"}},
                ),
            ],
        ),
        sec(
            "consequence",
            "warmth",
            "kitchen_table",
            opt=4,
            name="the confession",
            who=["me", "mom"],
            beats=[
                (
                    "I drove to her apartment. She opened the door in her slippers. I held up the green notebook.",
                    {"scene": "house", "pose": {"mom": "stand", "me": "hold_out"}, "props": ["book"]},
                ),
                (
                    "Mom, I said. The jar. I took seven dollars. I'm so sorry. I'm so sorry it took me this long.",
                    {"pose": {"me": "cry"}, "accent": ["seven dollars"]},
                ),
                (
                    "She looked at me for a long time. Then she said, I know, baby. I've known for twenty years.",
                    {"pose": {"mom": "hug", "me": "hug"}},
                ),
                (
                    "I wasn't waiting for the money, she said. I was waiting for you to become the kind of man who'd come back for it.",
                    {"pose": {"mom": "hug", "me": "hug"}, "cam": "close", "emotion": "hope"},
                ),
            ],
        ),
        sec(
            "consequence",
            "grief",
            "kitchen_table",
            opt=6,
            name="the math",
            beats=[
                (
                    "That night I did the math. Five lunches. Twenty years. Every Sunday plate she slid across the table.",
                    {"pose": {"me": "sit"}, "card": {"type": "counter", "value": 5, "label": "LUNCHES SKIPPED"}},
                ),
                (
                    "The real price of seven dollars was never seven dollars. It was her hunger and my silence.",
                    {"pose": {"me": "sad"}, "accent": ["hunger"]},
                ),
            ],
        ),
        sec(
            "consequence",
            "memory",
            "cafe",
            opt=8,
            name="the owner",
            beats=[
                (
                    "Before I left, the old laundromat owner shook my hand. He said, your mom never took a lunch break. Not once in twenty-six years.",
                    {"pose": {"me": "stand"}},
                ),
                (
                    "Except one week, he said. A long time ago. She sat in the back and drank water and told me she was saving up.",
                    {"pose": {"me": "hold_chest"}, "accent": ["one week"], "cam": "push_in"},
                ),
                ("Saving up for what, I asked. He shrugged. She said, for the day my son grows up.", {"pose": {"me": "cry"}}),
            ],
        ),
        sec(
            "consequence",
            "warmth",
            "room_lamp",
            opt=9,
            name="sami asks",
            who=["me", "kid"],
            beats=[
                (
                    "A few weeks later, Sami asked me why I always carry exactly seven dollars in my wallet.",
                    {"pose": {"kid": "point", "me": "sit"}, "props": ["cash"]},
                ),
                (
                    "So I told him. All of it. The jar, the game, Leo, the green notebook. He listened without blinking.",
                    {"pose": {"me": "sit", "kid": "sit"}},
                ),
                (
                    "When I finished, he was quiet. Then he said, Dad, Grandma was really hungry. I said, yes. She really was.",
                    {"pose": {"kid": "sad", "me": "hug"}, "emotion": "grief"},
                ),
                (
                    "He went to his room and came back with a jar of his own. He asked me for a piece of tape.",
                    {"pose": {"kid": "hold_out"}, "props": ["cup"], "emotion": "hope", "loop": "What will Sami do with it?"},
                ),
            ],
        ),
        sec(
            "consequence",
            "joy",
            "kitchen_table",
            opt=10,
            name="the old jar",
            who=["me", "mom"],
            beats=[
                (
                    "At Sunday dinner, I opened Mom's cupboard and found it. The old coffee jar. The tape still said lunch.",
                    {"props": ["cup"], "pose": {"me": "reach"}, "accent": ["lunch"]},
                ),
                (
                    "I put a five and two ones inside and set it back on top of the fridge.",
                    {"props": ["cash"], "pose": {"me": "hold_out"}},
                ),
                (
                    "Mom saw it, and she laughed so hard she had to sit down. Paid in full, she said. Now eat your peas.",
                    {"pose": {"mom": "arms_up", "me": "sit"}, "emotion": "joy"},
                ),
            ],
        ),
        sec(
            "consequence",
            "gratitude",
            "classroom",
            opt=11,
            name="the lunch line",
            beats=[
                (
                    "I went with Sami to his school to ask about the lunch line. The lady at the register told me some kids skip lunch every week.",
                    {"pose": {"me": "stand"}},
                ),
                (
                    "They say they're not hungry, she said. I had to step outside for a minute.",
                    {"pose": {"me": "head_in_hands"}, "accent": ["not hungry"], "emotion": "grief"},
                ),
            ],
        ),
        sec(
            "payoff",
            "hope",
            "classroom",
            who=["me", "kid"],
            beats=[
                (
                    "Now, every Monday, I go to my son's school before the bell. There's a jar by the lunch line. I put seven dollars in it.",
                    {"props": ["cash"], "pose": {"me": "hold_out", "kid": "stand"}, "accent": ["seven dollars"], "mus": 0.6},
                ),
                (
                    "The tape on it says lunch. In my handwriting. Underneath, smaller, it says, someone skipped lunch for you once.",
                    {"pose": {"me": "stand"}, "cam": "close", "palette": "dawn_pink", "mus": 0.8},
                ),
            ],
        ),
        sec(
            "question",
            "hope",
            "classroom",
            beats=[
                ("So tell me. What did someone quietly pay for you?", {"pose": {"me": "look_up"}, "cam": "hold"}),
            ],
        ),
    ],
}
