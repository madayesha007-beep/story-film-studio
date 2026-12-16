"""Resilience: twenty-three rejection letters, a storm, and a dumpling cart that refused to quit."""

from ..blueprint_kit import sec

BLUEPRINT = {
    "id": "twenty-three-letters",
    "tone": "resilience",
    "themes": [
        "rejection",
        "dream",
        "business",
        "shop",
        "food",
        "fail",
        "failure",
        "never give up",
        "resilience",
        "storm",
        "start",
        "quit",
    ],
    "title": "Twenty-Three Letters",
    "titles": [
        "23 People Told Me No. I Kept Every Letter.",
        "The 24th Door",
        "I Framed Every Rejection Letter",
        "A Storm Took My Dream. My Street Gave It Back.",
        "Why I Kept 23 Rejection Letters on My Fridge",
    ],
    "hooks": [
        "Twenty-three people told me no. I kept every single letter.",
        "Twenty-three letters said no. The storm said no louder.",
        "I was rejected twenty-three times. Then the sky joined in.",
    ],
    "anchor": {"text": "twenty-three", "kind": "number"},
    "question": [
        "What would your twenty-fourth try look like?",
        "Which no are you letting stop you?",
        "Who is waiting for you to knock again?",
        "What's on your fridge right now?",
        "How many no's are you willing to collect?",
    ],
    "characters": [
        {"id": "me", "name": "I", "role": "protagonist", "markers": ["bun"]},
        {"id": "gran", "name": "Gran", "role": "support", "age": "old", "markers": ["glasses"]},
        {"id": "kofi", "name": "Kofi", "role": "support", "markers": ["cap"]},
        {"id": "doubt", "name": "Doubt", "role": "concept", "label": "DOUBT", "palette": "violet_mystery"},
    ],
    "sections": [
        sec(
            "hook",
            "determination",
            "kitchen_table",
            [
                (
                    "Twenty-three people told me no. I kept every single letter.",
                    {
                        "accent": ["Twenty-three"],
                        "props": ["letter"],
                        "pose": {"me": "read"},
                        "cam": "push_in",
                        "loop": "Why keep the letters, and what came after twenty-three?",
                        "card": {"type": "counter", "value": 23, "label": "REJECTIONS"},
                    },
                ),
            ],
        ),
        sec(
            "setup",
            "memory",
            "kitchen_table",
            who=["me", "gran"],
            beats=[
                (
                    "My gran made dumplings every Saturday. Two hundred of them. Folded by hand, each one pinched exactly eleven times.",
                    {"pose": {"gran": "hold_out", "me": "sit"}},
                ),
                (
                    "She said the eleven pinches were for patience. One for every time life tells you to give up before lunch.",
                    {"pose": {"gran": "point"}, "accent": ["eleven"]},
                ),
                (
                    "When she passed, she left me two things. A wooden rolling pin and a recipe written on the back of an envelope.",
                    {"props": ["letter"], "pose": {"me": "hold_chest"}, "emotion": "grief"},
                ),
                (
                    "I decided to open a little dumpling shop with her name over the door. How hard could it be?",
                    {
                        "scene": "empty_street",
                        "who": ["me"],
                        "pose": {"me": "look_up"},
                        "emotion": "hope",
                        "loop": "How hard could it be?",
                    },
                ),
            ],
        ),
        sec(
            "setup",
            "joy",
            "kitchen_table",
            opt=1,
            name="saturdays",
            who=["me", "gran"],
            beats=[
                (
                    "As a kid I'd sit on the counter and steal dumplings straight from the steamer. Gran pretended not to see.",
                    {"pose": {"me": "sit", "gran": "arms_crossed"}},
                ),
                (
                    "She'd hum and fold, hum and fold, and the whole building would come knocking by noon. Neighbors with bowls. Strangers with coins.",
                    {"pose": {"gran": "hold_out"}, "sfx": ["door_knock"]},
                ),
                (
                    "She never charged anyone who said they were hungry. She said, a full stomach makes a kinder street.",
                    {"pose": {"gran": "wave"}, "accent": ["kinder street"]},
                ),
            ],
        ),
        sec(
            "escalation",
            "shame",
            "office",
            who=["me"],
            beats=[
                (
                    "The first no came from a landlord with a beautiful empty shop on the corner. Too risky, he said. Food places fail.",
                    {"pose": {"me": "sad"}, "props": ["letter"], "card": {"type": "counter", "value": 1, "label": "NO"}},
                ),
                (
                    "The fifth no came with a laugh. The tenth no didn't even come. Just silence, which is a no that saves postage.",
                    {"pose": {"me": "head_in_hands"}, "card": {"type": "counter", "value": 10, "label": "NO"}},
                ),
                (
                    "I stuck every letter on my fridge with a magnet. I don't know why. Maybe to remember. Maybe to be angry.",
                    {"scene": "kitchen_table", "pose": {"me": "point"}, "props": ["letter"], "emotion": "anger"},
                ),
                (
                    "By winter, there were twenty-three of them. The fridge door wouldn't close properly anymore.",
                    {
                        "scene": "kitchen_table",
                        "accent": ["twenty-three"],
                        "card": {"type": "counter", "value": 23, "label": "LETTERS"},
                        "loop": "Will she stop at twenty-three?",
                    },
                ),
            ],
        ),
        sec(
            "escalation",
            "mystery",
            "concept_space",
            who=["me", "doubt"],
            beats=[
                (
                    "That's when Doubt moved in. Purple. Soft-voiced. Very reasonable.",
                    {"moves": {"doubt": "enter"}, "pose": {"doubt": "arms_crossed"}, "accent": ["Doubt"]},
                ),
                (
                    "Doubt never shouted. Doubt just read the letters out loud at night, one by one, in a gentle voice.",
                    {"pose": {"doubt": "read"}, "props": ["letter"]},
                ),
            ],
        ),
        sec(
            "escalation",
            "determination",
            "city_night_rain",
            opt=2,
            name="the cart",
            who=["me", "kofi"],
            beats=[
                (
                    "If nobody would give me a shop, I'd build one. I bought an old metal food cart for the price of a used bicycle.",
                    {"scene": "empty_street", "pose": {"me": "hold_out"}, "emotion": "determination"},
                ),
                (
                    "Kofi, who sold coffee on the next corner, helped me paint it red. He said, red is good. Red is hungry.",
                    {"scene": "empty_street", "pose": {"kofi": "point", "me": "stand"}, "emotion": "joy"},
                ),
                (
                    "My first day, I sold nine dumplings. Kofi bought six of them. The rain ruined the rest.",
                    {
                        "pose": {"me": "sad"},
                        "sfx": ["rain"],
                        "card": {"type": "counter", "value": 9, "label": "SOLD"},
                        "loop": "Will the cart survive?",
                    },
                ),
            ],
        ),
        sec(
            "escalation",
            "loneliness",
            "kitchen_table",
            opt=3,
            name="four am",
            who=["me"],
            beats=[
                (
                    "I started folding at four every morning. Two hundred dumplings. Eleven pinches each. That's two thousand two hundred pinches before sunrise.",
                    {"pose": {"me": "hold_out"}, "card": {"type": "clock", "text": "4:00 AM"}},
                ),
                (
                    "My wrists hurt. My back hurt. Some mornings I cried into the dough and kept folding. Gran would've said, salt is salt.",
                    {"pose": {"me": "cry"}, "emotion": "grief"},
                ),
                (
                    "I sold maybe forty a day. I threw away the rest. Every night, Doubt was waiting with the numbers.",
                    {"scene": "concept_space", "who": ["me", "doubt"], "pose": {"doubt": "point"}, "emotion": "mystery"},
                ),
            ],
        ),
        sec(
            "escalation",
            "warmth",
            "empty_street",
            opt=4,
            name="regulars",
            who=["me", "kofi"],
            beats=[
                (
                    "Slowly, people started coming back. A nurse after night shift. A bus driver. Two teenagers who counted coins together.",
                    {"pose": {"me": "hold_out", "kofi": "stand"}},
                ),
                (
                    "One old man came every Tuesday and ate exactly four dumplings. He never talked. He always left a little more than the price.",
                    {"pose": {"me": "wave"}, "props": ["cash"]},
                ),
                (
                    "I started remembering orders. Names. Birthdays. Gran's cart was becoming a street again.",
                    {"pose": {"me": "arms_up"}, "emotion": "joy", "loop": "Can a cart become a shop?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "anger",
            "office",
            opt=5,
            name="number 24 almost",
            who=["me"],
            beats=[
                (
                    "In spring, I found one more empty shop. Tiny. Next to a laundromat. I wrote my twenty-fourth letter.",
                    {"props": ["letter"], "pose": {"me": "type"}},
                ),
                (
                    "The landlord met me in person. She tasted one dumpling. Then she said, come back when you've got a year of numbers.",
                    {"pose": {"me": "stand"}, "emotion": "fear"},
                ),
                (
                    "A year. I almost laughed. I wasn't sure I had a year of anything left.",
                    {"pose": {"me": "head_in_hands"}, "emotion": "anger"},
                ),
            ],
        ),
        sec(
            "escalation",
            "mystery",
            "concept_space",
            opt=6,
            name="doubt's offer",
            who=["me", "doubt"],
            beats=[
                (
                    "Doubt pulled up a chair one night. It said, let me be honest with you. Nobody would blame you for quitting.",
                    {"pose": {"doubt": "sit", "me": "sit"}},
                ),
                (
                    "It said, you could get a normal job. Sleep past four. Stop smelling like soy sauce. Gran would understand.",
                    {"pose": {"doubt": "shrug"}},
                ),
                (
                    "The worst part was, it sounded exactly like love. Doubt always does.",
                    {
                        "pose": {"me": "sad"},
                        "cam": "push_in",
                        "accent": ["sounded exactly like love"],
                        "loop": "Will she listen to Doubt?",
                    },
                ),
            ],
        ),
        sec(
            "escalation",
            "fear",
            "kitchen_table",
            opt=7,
            name="sick",
            who=["me"],
            beats=[
                (
                    "In summer, I got sick and couldn't work for nine days. No dumplings. No money. Rent due on the first.",
                    {"pose": {"me": "lie_in_bed"}, "card": {"type": "counter", "value": 9, "label": "DAYS CLOSED"}},
                ),
                (
                    "On day four, someone knocked. Kofi, with a bag of groceries and a list. Your regulars asked about you, he said. All of them.",
                    {
                        "who": ["me", "kofi"],
                        "pose": {"kofi": "hold_out"},
                        "props": ["bag"],
                        "sfx": ["door_knock"],
                        "emotion": "warmth",
                    },
                ),
                (
                    "The old man from Tuesdays had left money in an envelope. It just said, for the eleven pinches.",
                    {"props": ["letter"], "pose": {"me": "cry"}, "accent": ["eleven pinches"]},
                ),
            ],
        ),
        sec(
            "setup",
            "determination",
            "office",
            opt=8,
            name="quitting the job",
            who=["me"],
            beats=[
                (
                    "Before the dumplings, I worked at a desk, answering emails about other people's deadlines. Safe job. Grey carpet.",
                    {"pose": {"me": "type"}, "sfx": ["typing"]},
                ),
                (
                    "When I quit, my manager said, you'll be back in six months. He said it kindly, like a weather forecast.",
                    {"pose": {"me": "stand"}, "emotion": "fear"},
                ),
                (
                    "I carried my box of desk things to the bus stop and thought, he might be right. I got on the bus anyway.",
                    {"scene": "empty_street", "props": ["bag"], "pose": {"me": "look_back"}, "loop": "Will he be right?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "joy",
            "park",
            opt=9,
            name="the festival",
            who=["me", "kofi"],
            beats=[
                (
                    "In the fall, the neighborhood had a street festival. Kofi talked the organizers into giving me a corner spot.",
                    {"pose": {"kofi": "point", "me": "stand"}, "sfx": ["crowd"]},
                ),
                (
                    "I folded six hundred dumplings. I sold out in two hours. People were standing in line in the rain, holding umbrellas over strangers.",
                    {
                        "pose": {"me": "arms_up"},
                        "props": ["umbrella"],
                        "card": {"type": "counter", "value": 600, "label": "SOLD OUT"},
                    },
                ),
                (
                    "That night I couldn't sleep. For the first time, Doubt didn't come in. Hope is loud, and Doubt hates noise.",
                    {
                        "scene": "bedroom",
                        "who": ["me"],
                        "pose": {"me": "lie_in_bed"},
                        "emotion": "hope",
                        "loop": "Will the good feeling last?",
                    },
                ),
            ],
        ),
        sec(
            "escalation",
            "anger",
            "room_lamp",
            opt=10,
            name="the review",
            who=["me"],
            beats=[
                (
                    "The next week, someone wrote a review online. Overpriced street food. Dough too thick. Seller looked tired.",
                    {
                        "props": ["phone"],
                        "pose": {"me": "look_at_phone"},
                        "card": {
                            "type": "comments",
                            "handle": "@cityeats",
                            "followers": "",
                            "lines": ["Overpriced street food", "Seller looked tired"],
                        },
                    },
                ),
                (
                    "Four hundred people liked it. I read it maybe two hundred times.",
                    {"pose": {"me": "head_in_hands"}, "accent": ["Four hundred"]},
                ),
                (
                    "Seller looked tired. I was tired. I'd been tired for a year. Nobody writes reviews about that part.",
                    {"pose": {"me": "sad"}, "emotion": "grief"},
                ),
            ],
        ),
        sec(
            "escalation",
            "fear",
            "empty_street",
            opt=11,
            name="the inspector",
            who=["me"],
            beats=[
                (
                    "Then a city inspector showed up with a clipboard. My cart's sink was two inches too small. Closed until fixed.",
                    {"pose": {"me": "stand"}, "props": ["book"], "card": {"type": "tag", "text": "CLOSED"}},
                ),
                (
                    "It took three weeks and most of my savings to fix two inches. Doubt measured them every night.",
                    {"scene": "concept_space", "who": ["me", "doubt"], "pose": {"doubt": "point"}, "emotion": "mystery"},
                ),
                (
                    "The inspector came back, checked the sink, and nodded. On his way out he bought a dozen dumplings. He came back the next day for more.",
                    {"pose": {"me": "hold_out"}, "emotion": "joy"},
                ),
            ],
        ),
        sec(
            "escalation",
            "loneliness",
            "empty_street",
            opt=12,
            name="winter",
            who=["me"],
            beats=[
                (
                    "Winter on a street corner is a special kind of cold. The steam from the dumplings was the only warm thing for blocks.",
                    {"pose": {"me": "hunch"}, "sfx": ["wind_gust"]},
                ),
                (
                    "People came for the steam as much as the food. They'd stand with their hands over the pot and tell me about their day.",
                    {"pose": {"me": "hold_out"}, "emotion": "warmth"},
                ),
            ],
        ),
        sec(
            "escalation",
            "memory",
            "kitchen_table",
            opt=13,
            name="the rolling pin",
            who=["me", "gran"],
            beats=[
                (
                    "Some nights I'd hold Gran's wooden rolling pin and just sit there. It was smooth in two places, where her hands had been for fifty years.",
                    {"props": ["keys"], "pose": {"me": "sit"}},
                ),
                (
                    "I remembered her telling me about her first cart, long before I was born. How it got stolen in its first month.",
                    {"who": ["me", "gran"], "pose": {"gran": "sit"}, "emotion": "memory"},
                ),
                (
                    "She said she bought another one the next week with money she didn't have. I asked her why. She said, because I wasn't finished.",
                    {"pose": {"gran": "point"}, "accent": ["I wasn't finished"], "loop": "Is she finished?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "warmth",
            "empty_street",
            opt=14,
            name="kofi's story",
            who=["me", "kofi"],
            beats=[
                (
                    "One slow afternoon, Kofi told me his coffee stand was his third try. The first one burned. The second one went broke.",
                    {"pose": {"kofi": "shrug", "me": "stand"}},
                ),
                (
                    "I asked how he kept going. He laughed and said, I don't keep going. I just keep starting. Over and over.",
                    {"pose": {"kofi": "point"}, "emotion": "determination"},
                ),
            ],
        ),
        sec(
            "escalation",
            "determination",
            "empty_street",
            who=["me"],
            beats=[
                (
                    "By the end of the year, I had my numbers. Twelve months. Every dumpling counted. I wrote the landlord. She said, come Monday.",
                    {"pose": {"me": "arms_up"}, "props": ["book"], "emotion": "hope", "mus": 0.6},
                ),
                (
                    "On Sunday night, the radio warned about a storm. I tied the cart to the lamp post with two chains and went home.",
                    {
                        "scene": "city_night_rain",
                        "pose": {"me": "kneel"},
                        "sfx": ["wind_gust"],
                        "loop": "Will the cart survive the storm?",
                    },
                ),
            ],
        ),
        sec(
            "turn",
            "grief",
            "city_night_rain",
            who=["me"],
            beats=[
                ("Then.", {"pose": {"me": "stand"}, "cam": "hold", "mus": 0.1}),
                (
                    "In the morning, the cart was on its side in the middle of the street. Wheels bent. Roof gone. My notebook of numbers soaked into grey paste.",
                    {"pose": {"me": "kneel"}, "cam": "shake", "sfx": ["thunder", "sub_hit"], "palette": "grief_grey"},
                ),
                (
                    "I sat down in a puddle, in my good shirt for the meeting, and I didn't get up.",
                    {"pose": {"me": "sit"}, "emotion": "grief", "mus": 0.2},
                ),
            ],
        ),
        sec(
            "consequence",
            "grief",
            "kitchen_table",
            who=["me", "doubt"],
            beats=[
                (
                    "I didn't go to the meeting. I went home and looked at the fridge. Twenty-three letters.",
                    {"accent": ["Twenty-three"], "pose": {"me": "stand"}, "props": ["letter"]},
                ),
                (
                    "Doubt was sitting at my table. It didn't even need to talk. It just smiled, like it had been right all along.",
                    {"scene": "concept_space", "pose": {"doubt": "sit"}, "emotion": "mystery"},
                ),
                (
                    "I started taking the letters down one by one to throw them away. And then I saw the back of the last one.",
                    {"pose": {"me": "reach"}, "props": ["letter"], "cam": "close", "loop": "What was on the back?"},
                ),
            ],
        ),
        sec(
            "consequence",
            "memory",
            "kitchen_table",
            opt=2,
            name="gran's envelope",
            who=["me", "gran"],
            beats=[
                (
                    "It wasn't a rejection letter. It was Gran's envelope. The recipe. It had slipped in with the others.",
                    {"props": ["letter"], "pose": {"me": "read"}},
                ),
                (
                    "Under the recipe, in her shaky handwriting, a line I'd never noticed. Eleven pinches. If it tears, fold it again.",
                    {"pose": {"me": "cry"}, "accent": ["fold it again"], "cam": "close"},
                ),
            ],
        ),
        sec(
            "consequence",
            "warmth",
            "empty_street",
            opt=4,
            name="the street",
            who=["me", "kofi"],
            beats=[
                (
                    "When I got back to the corner, there were people around the broken cart. Kofi. The nurse. The two teenagers. The old man from Tuesdays.",
                    {"pose": {"kofi": "point", "me": "stand"}},
                ),
                (
                    "Kofi had a toolbox. The nurse had a tarp. The teenagers had painted a sign on cardboard. Gran's dumplings, open soon.",
                    {"pose": {"kofi": "kneel"}, "emotion": "gratitude", "props": ["bag"]},
                ),
                ("The old man said, the only word he ever said to me. Again.", {"pose": {"me": "cry"}, "accent": ["Again"]}),
            ],
        ),
        sec(
            "consequence",
            "determination",
            "office",
            opt=6,
            name="the landlord",
            who=["me"],
            beats=[
                (
                    "I called the landlord and told her everything. The storm. The notebook. The puddle.",
                    {"props": ["phone"], "pose": {"me": "phone_to_ear"}},
                ),
                (
                    "She was quiet for a long time. Then she said, I walked past your corner this morning. I saw the crowd. That's the only number I needed.",
                    {"pose": {"me": "hold_chest"}, "emotion": "hope", "accent": ["only number"]},
                ),
            ],
        ),
        sec(
            "consequence",
            "determination",
            "empty_street",
            opt=8,
            name="rebuilding",
            who=["me", "kofi"],
            beats=[
                (
                    "We spent the whole weekend rebuilding the cart. Bent wheels hammered straight. A roof made from an old shop sign.",
                    {"pose": {"me": "kneel", "kofi": "kneel"}, "sfx": ["keys"]},
                ),
                (
                    "The teenagers painted it red again. Kofi said, red is good. Red is stubborn.",
                    {"pose": {"kofi": "arms_up"}, "accent": ["Red is stubborn"], "emotion": "joy"},
                ),
                (
                    "On Monday morning, I folded two hundred dumplings. Eleven pinches each. The line was longer than ever.",
                    {"pose": {"me": "hold_out"}, "card": {"type": "counter", "value": 200, "label": "DUMPLINGS"}},
                ),
            ],
        ),
        sec(
            "consequence",
            "mystery",
            "concept_space",
            opt=9,
            name="doubt stays small",
            who=["me", "doubt"],
            beats=[
                (
                    "Doubt still visits sometimes. Usually around three in the morning. I don't fight it anymore.",
                    {"pose": {"doubt": "sit"}},
                ),
                (
                    "I just hand it an apron and say, if you're staying, you're folding. It never stays long.",
                    {"pose": {"me": "hold_out", "doubt": "shrug"}, "moves": {"doubt": "exit"}, "emotion": "joy"},
                ),
            ],
        ),
        sec(
            "consequence",
            "gratitude",
            "cafe",
            opt=10,
            name="first customer",
            who=["me"],
            beats=[
                (
                    "On opening day, the first customer through the door was the old man from Tuesdays. It was a Wednesday.",
                    {"pose": {"me": "wave"}},
                ),
                (
                    "He ordered four dumplings, ate them slowly, and left a little more than the price. Then he tapped the frames by the door and nodded.",
                    {"pose": {"me": "hold_chest"}, "emotion": "warmth"},
                ),
            ],
        ),
        sec(
            "consequence",
            "warmth",
            "kitchen_table",
            opt=11,
            name="the fridge",
            who=["me"],
            beats=[
                (
                    "That night, I put the letters back on the fridge. All twenty-three. This time I put them up in order, carefully, like trophies.",
                    {"props": ["letter"], "pose": {"me": "point"}, "accent": ["twenty-three"]},
                ),
                (
                    "They weren't proof that I'd failed. They were proof that I'd asked. Twenty-three times, I'd knocked on a door that scared me.",
                    {"pose": {"me": "look_up"}, "emotion": "hope"},
                ),
                (
                    "Gran pinched every dumpling eleven times. I'd pinched the world twenty-three times. One more wouldn't kill me.",
                    {"pose": {"me": "arms_crossed"}, "emotion": "determination"},
                ),
            ],
        ),
        sec(
            "consequence",
            "gratitude",
            "empty_street",
            opt=12,
            name="thank you",
            who=["me", "kofi"],
            beats=[
                (
                    "I tried to pay Kofi back for the toolbox, the paint, the weekends. He refused every time.",
                    {"pose": {"me": "hold_out", "kofi": "shrug"}, "props": ["cash"]},
                ),
                (
                    "Finally he said, okay. One dumpling a day, forever. That's the price. I've paid it every single day since.",
                    {"pose": {"kofi": "arms_up"}, "emotion": "joy"},
                ),
                (
                    "Some days I give him two. He pretends not to notice, the way Gran used to pretend not to see me stealing from the steamer.",
                    {"pose": {"me": "hold_out", "kofi": "stand"}, "emotion": "memory"},
                ),
            ],
        ),
        sec(
            "payoff",
            "hope",
            "cafe",
            who=["me", "kofi"],
            beats=[
                (
                    "Gran's Dumplings opened in the spring. Tiny place. Six stools. Always a line.",
                    {"pose": {"me": "arms_up", "kofi": "stand"}, "sfx": ["crowd"], "mus": 0.6},
                ),
                (
                    "And next to the door, in cheap black frames, hang all twenty-three letters. The twenty-fourth is in the middle. It says yes.",
                    {
                        "accent": ["twenty-three"],
                        "props": ["letter"],
                        "pose": {"me": "point"},
                        "palette": "dawn_pink",
                        "mus": 0.9,
                        "card": {"type": "counter", "value": 24, "label": "YES"},
                    },
                ),
            ],
        ),
        sec(
            "question",
            "hope",
            "cafe",
            beats=[
                ("So let me ask you. What would your twenty-fourth try look like?", {"pose": {"me": "look_up"}, "cam": "hold"}),
            ],
        ),
    ],
}
