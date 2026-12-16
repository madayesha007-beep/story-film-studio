"""Humility: an intern who pretended not to know his father, the night cleaner on the fourteenth floor."""

from ..blueprint_kit import sec

BLUEPRINT = {
    "id": "fourteenth-floor",
    "tone": "humility",
    "themes": [
        "father",
        "dad",
        "job",
        "work",
        "office",
        "ego",
        "pride",
        "humble",
        "humility",
        "cleaner",
        "intern",
        "success",
        "career",
    ],
    "title": "The Fourteenth Floor",
    "titles": [
        "My Dad Cleaned My Office. I Pretended Not to Know Him.",
        "The Fourteenth Floor",
        "I Was Too Proud to Say Hello to My Father",
        "Every Ego Starts on a Ground Floor",
        "The Cleaner Who Got Me Hired",
    ],
    "hooks": [
        "My father cleaned the fourteenth floor. I pretended I'd never met him.",
        "Fourteenth floor, nine p.m. My dad emptied my trash. I said nothing.",
        "I called him sir for a whole year. He was my father.",
    ],
    "anchor": {"text": "fourteenth floor", "kind": "object"},
    "question": [
        "Who are you too proud to stand next to?",
        "Who carried you to your fourteenth floor?",
        "Whose name do you leave out of your story?",
        "Who are you calling sir instead of family?",
        "What would you say to them tonight?",
    ],
    "characters": [
        {"id": "me", "name": "I", "role": "protagonist", "markers": ["tie"]},
        {"id": "dad", "name": "Dad", "role": "support", "markers": ["cap"]},
        {"id": "reyes", "name": "Ms. Reyes", "role": "support", "markers": ["long_hair", "glasses"]},
        {"id": "ego", "name": "Ego", "role": "concept", "label": "EGO", "palette": "ego_red"},
    ],
    "sections": [
        sec(
            "hook",
            "shame",
            "office",
            who=["me", "dad"],
            beats=[
                (
                    "My father cleaned the fourteenth floor. I pretended I'd never met him.",
                    {
                        "accent": ["fourteenth floor"],
                        "pose": {"me": "type", "dad": "hunch"},
                        "cam": "push_in",
                        "loop": "Why would a son pretend not to know his father?",
                        "card": {"type": "tag", "text": "FLOOR 14"},
                    },
                ),
            ],
        ),
        sec(
            "setup",
            "warmth",
            "kitchen_table",
            who=["me", "dad"],
            beats=[
                (
                    "My dad has cleaned office buildings at night since before I was born. He leaves at six in the evening and comes home at three in the morning.",
                    {"pose": {"dad": "hunch", "me": "sit"}},
                ),
                (
                    "When I was a kid, I'd wake up to the smell of lemon cleaner and find him asleep at the kitchen table, still in his grey uniform.",
                    {"pose": {"dad": "sit"}, "emotion": "memory"},
                ),
                (
                    "He used to say, every building looks the same at night. Quiet. Honest. Nobody pretending.",
                    {"pose": {"dad": "shrug"}, "accent": ["Nobody pretending"]},
                ),
                (
                    "I wanted to work in one of those buildings in the daytime. In a tie. In a glass office. And at twenty-two, I did.",
                    {
                        "scene": "office",
                        "who": ["me"],
                        "pose": {"me": "arms_up"},
                        "emotion": "triumph",
                        "loop": "Which building?",
                    },
                ),
            ],
        ),
        sec(
            "setup",
            "memory",
            "classroom",
            opt=1,
            name="drawings",
            who=["me"],
            beats=[
                (
                    "I'd always drawn buildings. On napkins, on homework, on the back of my hand. Towers with gardens on every floor.",
                    {"pose": {"me": "sit"}, "props": ["book"]},
                ),
                (
                    "Dad kept every drawing. He put them in a plastic folder that he carried in his work bag. I thought it was embarrassing.",
                    {"scene": "kitchen_table", "who": ["me", "dad"], "props": ["bag"], "pose": {"dad": "hold_out"}},
                ),
                (
                    "He'd say, one day somebody important is going to see these. I'd roll my eyes and say, Dad, nobody important talks to cleaners.",
                    {
                        "scene": "kitchen_table",
                        "who": ["me", "dad"],
                        "pose": {"me": "shrug", "dad": "sad"},
                        "emotion": "pride",
                        "loop": "Will somebody important see them?",
                    },
                ),
            ],
        ),
        sec(
            "setup",
            "determination",
            "kitchen_table",
            opt=3,
            name="his hands",
            who=["me", "dad"],
            beats=[
                (
                    "His hands were always cracked from the cleaning chemicals. In winter they bled. He wrapped them in tape and went to work anyway.",
                    {"pose": {"dad": "hold_out"}},
                ),
                (
                    "He paid for my college books with overtime. Sundays, holidays, Christmas Eve. I never once saw him take a sick day.",
                    {"pose": {"dad": "hunch"}, "emotion": "gratitude"},
                ),
                (
                    "When I graduated, he wore his only suit. It was brown and too big in the shoulders. I asked him not to stand so close to my friends.",
                    {"scene": "classroom", "pose": {"me": "arms_crossed", "dad": "sad"}, "emotion": "shame"},
                ),
            ],
        ),
        sec(
            "escalation",
            "pride",
            "office",
            who=["me", "dad"],
            beats=[
                (
                    "I got an internship at a design firm. Glass tower downtown. Fourteenth floor. My name on a little plastic badge.",
                    {"pose": {"me": "arms_up"}, "accent": ["Fourteenth floor"], "card": {"type": "tag", "text": "INTERN"}},
                ),
                (
                    "My first late night there, around nine, the elevator opened, and a man in a grey uniform pushed a cleaning cart onto my floor.",
                    {"moves": {"dad": "walk_in"}, "pose": {"dad": "hunch"}, "sfx": ["whoosh"]},
                ),
                (
                    "It was my dad. His company had just taken over the building. He looked at me. I looked at my screen.",
                    {"pose": {"me": "type", "dad": "stand"}, "cam": "close", "sfx": ["heartbeat"]},
                ),
                (
                    "He emptied my trash can and said, good evening, sir. And I said, thank you. Like he was a stranger.",
                    {
                        "pose": {"dad": "hunch", "me": "type"},
                        "accent": ["sir"],
                        "emotion": "shame",
                        "loop": "How long can he keep this up?",
                    },
                ),
            ],
        ),
        sec(
            "escalation",
            "anger",
            "concept_space",
            who=["me", "ego"],
            beats=[
                (
                    "That's when I met Ego. Red. Sharp suit. Very confident. It stood behind my chair and whispered.",
                    {"moves": {"ego": "enter"}, "pose": {"ego": "arms_crossed"}, "accent": ["Ego"], "palette": "ego_red"},
                ),
                (
                    "Ego said, nobody here needs to know. Ego said, you worked hard to get away from that uniform.",
                    {"pose": {"ego": "point"}},
                ),
                ("And every night, Ego got a little taller.", {"pose": {"ego": "arms_up", "me": "sad"}, "cam": "pull_back"}),
            ],
        ),
        sec(
            "escalation",
            "pride",
            "office",
            opt=2,
            name="the jokes",
            who=["me", "dad"],
            beats=[
                (
                    "The other interns made jokes about the cleaning crew. The guy with the cap moves like a snail, one of them said.",
                    {"pose": {"me": "type"}},
                ),
                (
                    "Everybody laughed. I laughed too. My father was twenty feet away, mopping the hallway.",
                    {"pose": {"me": "shrug", "dad": "hunch"}, "emotion": "shame", "cam": "push_in"},
                ),
                (
                    "He didn't look up. I don't know if he heard. I've wondered every day since.",
                    {"pose": {"dad": "sad"}, "loop": "Did he hear?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "warmth",
            "office",
            opt=4,
            name="the lunch",
            who=["me", "dad"],
            beats=[
                (
                    "One night, there was a paper bag on my desk when I came back from a meeting. Inside was a sandwich, wrapped in foil, the way only he wraps it.",
                    {"props": ["bag"], "pose": {"me": "stand"}},
                ),
                (
                    "No note. He knew I always forgot to eat when I worked late. I threw the bag in my drawer before anybody saw it.",
                    {"pose": {"me": "hunch"}, "emotion": "guilt"},
                ),
                (
                    "At three in the morning, I ate it alone in my car. It was the best thing I ate all year.",
                    {"scene": "road", "who": ["me"], "pose": {"me": "sit"}, "emotion": "memory"},
                ),
            ],
        ),
        sec(
            "escalation",
            "triumph",
            "office",
            opt=5,
            name="promotion",
            who=["me", "reyes"],
            beats=[
                (
                    "By spring, Ms. Reyes, the head of the firm, started asking me into her office. She liked my sketches.",
                    {"pose": {"reyes": "point", "me": "stand"}},
                ),
                (
                    "She said I had an eye for gardens on tall buildings. She said it was rare. She said it like she'd known for a while.",
                    {"pose": {"reyes": "read"}, "props": ["book"], "loop": "How long had she known?"},
                ),
                (
                    "Ego loved that. Ego bought a new watch with my first raise.",
                    {"scene": "concept_space", "who": ["me", "ego"], "pose": {"ego": "arms_up"}, "emotion": "pride"},
                ),
            ],
        ),
        sec(
            "escalation",
            "anger",
            "concept_space",
            opt=6,
            name="ego grows",
            who=["me", "ego"],
            beats=[
                (
                    "Ego started making decisions for me. Ego took the elevator so I wouldn't pass the cleaning closet.",
                    {"pose": {"ego": "point"}},
                ),
                (
                    "Ego skipped Sunday lunch at home. Ego said, you're too busy now. You're becoming someone.",
                    {"pose": {"ego": "arms_crossed"}},
                ),
                (
                    "Here's the thing nobody tells you. Ego always says you're becoming someone. It never tells you who you're leaving behind.",
                    {"pose": {"me": "sad"}, "cam": "push_in", "accent": ["leaving behind"]},
                ),
            ],
        ),
        sec(
            "escalation",
            "fear",
            "office",
            opt=7,
            name="the back",
            who=["me", "dad"],
            beats=[
                (
                    "In June, I noticed Dad was moving slower. He held his lower back when he bent over the bins. He stopped humming.",
                    {"pose": {"dad": "hunch"}},
                ),
                (
                    "I could have asked. I could have said, Dad, sit down, I'll do it. It would have taken two seconds.",
                    {"pose": {"me": "type"}, "emotion": "guilt"},
                ),
                ("I put my headphones on instead.", {"pose": {"me": "type"}, "loop": "What is he ignoring?"}),
            ],
        ),
        sec(
            "escalation",
            "fear",
            "office",
            opt=8,
            name="the slip",
            who=["me", "dad"],
            beats=[
                (
                    "One evening, he slipped on a wet patch near my desk. Just a stumble. He caught the cart.",
                    {"pose": {"dad": "fall"}, "cam": "shake", "sfx": ["gasp"]},
                ),
                (
                    "Another intern laughed. And I didn't move. I sat there with my hands on my keyboard while my father got up by himself.",
                    {"pose": {"me": "type", "dad": "kneel"}, "emotion": "shame"},
                ),
                (
                    "He looked right at me for one second. Not angry. Just tired. Then he said, sorry, sir, and kept mopping.",
                    {"pose": {"dad": "hunch"}, "accent": ["sorry, sir"], "cam": "close"},
                ),
            ],
        ),
        sec(
            "escalation",
            "guilt",
            "kitchen_table",
            opt=9,
            name="sunday lunch",
            who=["me", "dad"],
            beats=[
                (
                    "On the Sundays I did go home, Mom asked how work was going. I talked about clients and deadlines and my new desk.",
                    {"pose": {"me": "sit", "dad": "sit"}},
                ),
                (
                    "Dad didn't say a word about the fourteenth floor. When Mom asked if he ever saw me there, he said, it's a big building.",
                    {"pose": {"dad": "shrug"}, "accent": ["big building"]},
                ),
                (
                    "Then he looked at me and added, but I hear he works very hard. He was covering for me. At his own kitchen table.",
                    {"pose": {"dad": "point", "me": "sad"}, "emotion": "shame", "loop": "Why would he protect him?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "shame",
            "office",
            opt=10,
            name="the elevator",
            who=["me", "dad"],
            beats=[
                (
                    "Once we ended up in the same elevator. Me, two coworkers, and my dad with his cart.",
                    {"pose": {"me": "stand", "dad": "hunch"}, "sfx": ["whoosh"]},
                ),
                (
                    "Fourteen floors is a long ride when you're pretending. I stared at the numbers. He stared at his shoes.",
                    {"pose": {"me": "look_up", "dad": "sad"}, "card": {"type": "counter", "value": 14, "label": "FLOOR"}},
                ),
                (
                    "When the doors opened, he waited for all of us to step out first. Then he said, have a good night, sir, to the back of my head.",
                    {"pose": {"dad": "wave"}, "accent": ["sir"]},
                ),
            ],
        ),
        sec(
            "escalation",
            "mystery",
            "office",
            opt=11,
            name="reyes knows him",
            who=["me", "reyes", "dad"],
            beats=[
                (
                    "One night, I stayed past midnight. Ms. Reyes was still in her office too. Then I heard her laugh.",
                    {"pose": {"me": "type", "reyes": "stand"}},
                ),
                (
                    "She was standing in the hallway with my father, holding a cup of coffee, chatting like old friends. Goodnight, Daniel, she said. See you Thursday.",
                    {"pose": {"reyes": "wave", "dad": "wave"}, "props": ["cup"]},
                ),
                (
                    "The head of the whole firm knew my dad's name. I'd been pretending I didn't.",
                    {"pose": {"me": "head_in_hands"}, "loop": "How does she know him?", "emotion": "guilt"},
                ),
            ],
        ),
        sec(
            "escalation",
            "loneliness",
            "office",
            opt=12,
            name="his birthday",
            who=["me"],
            beats=[
                (
                    "In October, I forgot his birthday. Completely. I only remembered when I saw a cupcake with one candle on the cleaning cart.",
                    {"props": ["candle"], "pose": {"me": "stand"}},
                ),
                (
                    "The other cleaners had bought it for him. They'd sung in the stairwell where nobody could hear.",
                    {"pose": {"me": "sad"}, "sfx": ["crowd"]},
                ),
                (
                    "I texted him happy birthday from my desk, twenty feet away. He texted back a thumbs up. I could see him read it.",
                    {
                        "props": ["phone"],
                        "pose": {"me": "look_at_phone"},
                        "card": {"type": "phone", "title": "Dad", "lines": ["Happy birthday", "👍"]},
                    },
                ),
            ],
        ),
        sec(
            "escalation",
            "pride",
            "office",
            opt=13,
            name="the award",
            who=["me"],
            beats=[
                (
                    "In November, I won the intern award. Best new designer. There was a little glass trophy and a lot of handshakes.",
                    {"props": ["trophy"], "pose": {"me": "arms_up"}, "sfx": ["crowd"], "emotion": "triumph"},
                ),
                (
                    "In my speech, I thanked my professors, my team, and Ms. Reyes. I said I'd done it all on my own, from nothing.",
                    {"pose": {"me": "point"}, "accent": ["on my own"]},
                ),
                (
                    "At the back of the room, a man in a grey uniform was quietly stacking chairs. He clapped too. Louder than anyone.",
                    {"who": ["me", "dad"], "pose": {"dad": "hunch"}, "emotion": "shame", "loop": "How long can he hide this?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "loneliness",
            "road",
            opt=14,
            name="the drive",
            who=["me"],
            beats=[
                (
                    "Some nights I drove home at the same time he did. I could see his old car two lanes over at the red light.",
                    {"pose": {"me": "sit"}},
                ),
                (
                    "I never honked. I never waved. I just waited for the light to change and let him drive home alone.",
                    {"pose": {"me": "sad"}, "emotion": "guilt"},
                ),
            ],
        ),
        sec(
            "escalation",
            "calm",
            "office",
            who=["me", "reyes"],
            beats=[
                (
                    "At the end of the year, Ms. Reyes offered me a full-time job. She said, before you sign, there's something you should know.",
                    {
                        "pose": {"reyes": "hold_out", "me": "stand"},
                        "props": ["letter"],
                        "mus": 0.3,
                        "loop": "What should he know?",
                    },
                ),
            ],
        ),
        sec(
            "turn",
            "grief",
            "office",
            who=["me", "reyes"],
            beats=[
                ("Then.", {"pose": {"me": "stand"}, "cam": "hold", "mus": 0.1}),
                (
                    "She opened her drawer and took out a plastic folder. My drawings. Towers with gardens on every floor.",
                    {"props": ["book"], "pose": {"reyes": "hold_out"}, "palette": "grief_grey"},
                ),
                (
                    "She said, the night cleaner left these on my desk every week for three years, with a note. My son. Please just look.",
                    {"pose": {"me": "head_in_hands"}, "cam": "shake", "sfx": ["sub_hit"], "accent": ["three years"], "mus": 0.2},
                ),
            ],
        ),
        sec(
            "consequence",
            "guilt",
            "office",
            who=["me", "dad"],
            beats=[
                (
                    "I didn't sign anything. I walked out of her office and down the hall to the cleaning closet.",
                    {"moves": {"me": "walk_right"}},
                ),
                (
                    "He was there, sitting on an upside-down bucket, rubbing his back. He started to stand up and say, good evening, sir.",
                    {"pose": {"dad": "sit", "me": "stand"}},
                ),
                (
                    "I said, don't. Please don't. Dad. And I said it loud enough for the whole fourteenth floor to hear.",
                    {"pose": {"me": "cry", "dad": "stand"}, "accent": ["Dad"], "cam": "close", "keep": True},
                ),
            ],
        ),
        sec(
            "consequence",
            "warmth",
            "office",
            opt=2,
            name="the hug",
            who=["me", "dad"],
            beats=[
                (
                    "He didn't say anything. He just put his hand on the back of my neck, the way he did when I was little and had a fever.",
                    {"pose": {"dad": "hug", "me": "hug"}},
                ),
                (
                    "The interns were watching. Ego was watching. I didn't care. For the first time in a year, I didn't care what anyone saw.",
                    {"pose": {"dad": "hug", "me": "hug"}, "emotion": "hope"},
                ),
            ],
        ),
        sec(
            "consequence",
            "anger",
            "concept_space",
            opt=4,
            name="ego shrinks",
            who=["me", "ego"],
            beats=[
                (
                    "Ego tried to say something. It started with, people will think. I didn't let it finish.",
                    {"pose": {"ego": "point", "me": "arms_crossed"}},
                ),
                (
                    "I said, people already think. Let them think I'm his son. That's the best thing anyone could ever think about me.",
                    {"pose": {"me": "point"}, "emotion": "determination"},
                ),
                (
                    "Ego got smaller after that. It's still around. But it knows its place now. Behind me. Not in front.",
                    {"moves": {"ego": "exit"}, "pose": {"me": "stand"}},
                ),
            ],
        ),
        sec(
            "consequence",
            "memory",
            "kitchen_table",
            opt=6,
            name="why",
            who=["me", "dad"],
            beats=[
                ("That night at home, I asked him why he never told me about the folder.", {"pose": {"me": "sit", "dad": "sit"}}),
                (
                    "He said, if you knew, you'd think you got the job because of a cleaner. I wanted you to know you got it because of your drawings.",
                    {"pose": {"dad": "shrug"}, "accent": ["your drawings"]},
                ),
                (
                    "I said, Dad, I got it because of you. He said, same thing, and asked if I'd eaten.",
                    {"pose": {"me": "cry", "dad": "hold_out"}, "emotion": "warmth"},
                ),
            ],
        ),
        sec(
            "consequence",
            "gratitude",
            "office",
            opt=8,
            name="the interns",
            who=["me"],
            beats=[
                (
                    "The next week, the intern who'd laughed at my dad came to my desk. He said he was sorry. He said he didn't know.",
                    {"pose": {"me": "stand"}},
                ),
                (
                    "I said, you didn't need to know he was my father. You just needed to know he was a person.",
                    {"pose": {"me": "point"}, "accent": ["a person"]},
                ),
            ],
        ),
        sec(
            "consequence",
            "joy",
            "office",
            opt=10,
            name="lunch visit",
            who=["me", "dad"],
            beats=[
                (
                    "The next Monday, I asked Dad to come in at lunchtime. In daylight. In his brown suit.",
                    {"pose": {"dad": "stand", "me": "stand"}},
                ),
                (
                    "I walked him around the whole fourteenth floor. This is my father, I said, to every single desk. He built this place before you got here.",
                    {
                        "pose": {"me": "point", "dad": "shrug"},
                        "accent": ["my father"],
                        "moves": {"me": "walk_right", "dad": "walk_right"},
                    },
                ),
                (
                    "He was so embarrassed he kept fixing his tie. I've never seen him smile like that.",
                    {"pose": {"dad": "arms_up"}, "emotion": "joy"},
                ),
            ],
        ),
        sec(
            "consequence",
            "hope",
            "mountain_top",
            opt=11,
            name="the garden",
            who=["me", "dad"],
            beats=[
                (
                    "Two years later, my first building went up. Twenty floors. A garden on every one.",
                    {"pose": {"me": "look_up", "dad": "look_up"}},
                ),
                (
                    "The garden on the fourteenth floor has a small sign. It says, for the people who work at night.",
                    {"pose": {"me": "point"}, "accent": ["work at night"]},
                ),
            ],
        ),
        sec(
            "consequence",
            "gratitude",
            "kitchen_table",
            opt=12,
            name="the trophy",
            who=["me", "dad"],
            beats=[
                (
                    "I took the little glass trophy home and put it on the kitchen table in front of him.",
                    {"props": ["trophy"], "pose": {"me": "hold_out", "dad": "sit"}},
                ),
                (
                    "He said, that's yours. I said, no. That one's yours. I just carried it up fourteen floors.",
                    {"pose": {"me": "point", "dad": "hold_chest"}, "emotion": "warmth"},
                ),
            ],
        ),
        sec(
            "payoff",
            "hope",
            "office",
            who=["me", "dad"],
            beats=[
                (
                    "I signed the contract the next day. In the box that says referred by, I wrote his name.",
                    {"props": ["letter"], "pose": {"me": "type"}, "mus": 0.5},
                ),
                (
                    "Now every Friday night, I stay late on the fourteenth floor. I hold the bag while he empties the bins. We talk about nothing. It's my favorite meeting of the week.",
                    {
                        "pose": {"me": "hold_out", "dad": "hunch"},
                        "accent": ["fourteenth floor"],
                        "palette": "dawn_pink",
                        "mus": 0.8,
                    },
                ),
            ],
        ),
        sec(
            "question",
            "hope",
            "office",
            beats=[
                ("So be honest with me. Who are you too proud to stand next to?", {"pose": {"me": "look_up"}, "cam": "hold"}),
            ],
        ),
    ],
}
