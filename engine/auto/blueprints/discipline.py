"""Discipline: the slowest girl on the team, four hundred mornings, Motivation and Habit as glowing figures."""

from ..blueprint_kit import sec

BLUEPRINT = {
    "id": "four-hundred-mornings",
    "tone": "discipline",
    "themes": [
        "running",
        "sport",
        "race",
        "discipline",
        "habit",
        "motivation",
        "training",
        "talent",
        "athlete",
        "goal",
        "morning",
        "consistency",
    ],
    "title": "Four Hundred Mornings",
    "titles": [
        "Motivation Quit on Day 3. Habit Stayed 400 Days.",
        "The Slowest Girl on the Team",
        "400 Mornings at 5:12 AM",
        "Talent Slept In. I Didn't.",
        "What 400 Boring Mornings Did to Me",
    ],
    "hooks": [
        "Motivation quit on me on day three. Habit stayed for four hundred days.",
        "I finished last. So I ran four hundred mornings in a row.",
        "Talent slept in. I set my alarm for five twelve.",
    ],
    "anchor": {"text": "four hundred", "kind": "number"},
    "question": [
        "What would four hundred mornings make of you?",
        "Which boring habit is building your future?",
        "What are you waiting to feel motivated for?",
        "Who would you be on day four hundred?",
        "What will you do tomorrow at five twelve?",
    ],
    "characters": [
        {"id": "me", "name": "I", "role": "protagonist", "markers": ["long_hair"]},
        {"id": "jade", "name": "Jade", "role": "support", "markers": ["bun"]},
        {"id": "coach", "name": "Coach Ray", "role": "support", "age": "old", "markers": ["cap"]},
        {"id": "motivation", "name": "Motivation", "role": "concept", "label": "MOTIVATION", "palette": "gold_victory"},
        {"id": "habit", "name": "Habit", "role": "concept", "label": "HABIT", "palette": "humble_green"},
    ],
    "sections": [
        sec(
            "hook",
            "determination",
            "track_stadium",
            [
                (
                    "Motivation quit on me on day three. Habit stayed for four hundred days.",
                    {
                        "accent": ["four hundred"],
                        "who": ["me", "motivation", "habit"],
                        "pose": {"me": "stand", "motivation": "arms_up", "habit": "stand"},
                        "cam": "push_in",
                        "loop": "What happened on those four hundred days?",
                        "card": {"type": "counter", "value": 400, "label": "MORNINGS"},
                    },
                ),
            ],
        ),
        sec(
            "setup",
            "shame",
            "track_stadium",
            who=["me", "jade"],
            beats=[
                (
                    "I was the slowest girl on my school's track team. Not kind of slow. Last. Every race. Every time.",
                    {
                        "pose": {"me": "sad", "jade": "arms_up"},
                        "card": {"type": "scoreboard", "rows": [["1ST", "JADE"], ["2ND", "KIM"], ["8TH", "ME"]], "highlight": 2},
                    },
                ),
                (
                    "Jade was the fastest. She never stretched. She ate candy before races. She still won by ten meters.",
                    {"pose": {"jade": "arms_crossed"}, "emotion": "pride"},
                ),
                (
                    "At the regional eight hundred meters, I finished so far behind that they'd already started the next heat.",
                    {"pose": {"me": "head_in_hands"}, "sfx": ["crowd"], "accent": ["eight hundred"]},
                ),
                (
                    "I sat on the bench and cried into my spikes. That night, I set an alarm for five twelve in the morning.",
                    {
                        "scene": "bedroom",
                        "who": ["me"],
                        "pose": {"me": "look_at_phone"},
                        "props": ["phone"],
                        "card": {"type": "clock", "text": "5:12 AM"},
                        "loop": "Why five twelve?",
                    },
                ),
            ],
        ),
        sec(
            "setup",
            "memory",
            "kitchen_table",
            opt=2,
            name="why 5:12",
            who=["me"],
            beats=[
                (
                    "Why five twelve? Because my dad used to leave for his bakery shift at five fifteen.",
                    {"pose": {"me": "sit"}, "emotion": "memory"},
                ),
                (
                    "When I was little, I'd hear the door click in the dark and think, he's already working while the whole world sleeps.",
                    {"pose": {"me": "sit"}, "sfx": ["door_knock"]},
                ),
                (
                    "He never talked about discipline. He just went. Every single morning, for twenty years. Even the morning after Mom's funeral.",
                    {"pose": {"me": "sad"}, "emotion": "grief"},
                ),
                (
                    "I wanted three minutes on him. Three minutes before the door clicked.",
                    {"pose": {"me": "stand"}, "accent": ["three minutes"]},
                ),
            ],
        ),
        sec(
            "setup",
            "loneliness",
            "empty_street",
            opt=4,
            name="laughed at",
            who=["me"],
            beats=[
                (
                    "Some girls on the team found out about my plan. They laughed. Not mean, exactly. Just certain.",
                    {"scene": "classroom", "pose": {"me": "sad"}},
                ),
                (
                    "One of them said, you can't train your way into talent. You either have it or you don't.",
                    {"scene": "classroom", "pose": {"me": "arms_crossed"}, "emotion": "anger"},
                ),
                (
                    "I didn't argue. I didn't have an argument. I only had an alarm clock.",
                    {"pose": {"me": "stand"}, "card": {"type": "clock", "text": "5:12 AM"}},
                ),
            ],
        ),
        sec(
            "escalation",
            "joy",
            "concept_space",
            who=["me", "motivation"],
            beats=[
                (
                    "Day one, Motivation showed up. Gold, glowing, loud. She ran next to me, shouting, you've got this.",
                    {
                        "moves": {"motivation": "enter"},
                        "pose": {"motivation": "arms_up", "me": "stand"},
                        "accent": ["Motivation"],
                        "sfx": ["shimmer"],
                    },
                ),
                (
                    "Day two, she was still there, but quieter. She kept checking her phone.",
                    {"pose": {"motivation": "look_at_phone"}, "emotion": "calm"},
                ),
                (
                    "Day three, it was raining. I opened the door, and Motivation was gone. Just gone. No note.",
                    {
                        "scene": "city_night_rain",
                        "who": ["me"],
                        "pose": {"me": "look_back"},
                        "emotion": "loneliness",
                        "sfx": ["rain"],
                        "loop": "Will she run without Motivation?",
                    },
                ),
            ],
        ),
        sec(
            "escalation",
            "determination",
            "concept_space",
            who=["me", "habit"],
            beats=[
                (
                    "But someone else was standing on my porch. Green. Quiet. Kind of boring, honestly.",
                    {"moves": {"habit": "enter"}, "pose": {"habit": "stand"}, "accent": ["Habit"]},
                ),
                (
                    "Habit didn't cheer. Habit didn't say I'd got this. Habit just tied its shoes and waited for me.",
                    {"pose": {"habit": "kneel", "me": "stand"}},
                ),
                (
                    "So I ran. Slowly. In the rain. And Habit ran next to me, not saying a word.",
                    {"scene": "city_night_rain", "who": ["me", "habit"], "moves": {"me": "run", "habit": "run"}, "sfx": ["rain"]},
                ),
            ],
        ),
        sec(
            "escalation",
            "fear",
            "bedroom",
            opt=1,
            name="day 19",
            who=["me"],
            beats=[
                (
                    "Day nineteen, I got sick. Fever. Sore throat. The perfect excuse, gift-wrapped.",
                    {"pose": {"me": "lie_in_bed"}, "card": {"type": "counter", "value": 19, "label": "DAYS"}},
                ),
                (
                    "At five twelve, the alarm went off, and I lay there arguing with myself for ten minutes.",
                    {"pose": {"me": "lie_in_bed"}, "card": {"type": "clock", "text": "5:12 AM"}, "sfx": ["clock_tick"]},
                ),
                (
                    "Habit didn't argue. Habit just said, walk to the corner and back. That counts.",
                    {"scene": "concept_space", "who": ["me", "habit"], "pose": {"habit": "point", "me": "stand"}},
                ),
                (
                    "So I walked to the corner in my pajamas and came home and went back to bed. Day nineteen. It counted.",
                    {
                        "scene": "empty_street",
                        "pose": {"me": "hunch"},
                        "moves": {"me": "walk_right"},
                        "loop": "Can one small walk really count?",
                    },
                ),
            ],
        ),
        sec(
            "escalation",
            "triumph",
            "track_stadium",
            opt=3,
            name="jade",
            who=["me", "jade"],
            beats=[
                (
                    "Jade noticed. One afternoon at practice, she jogged over and asked if I was the girl running at dawn.",
                    {"pose": {"jade": "point", "me": "stand"}},
                ),
                (
                    "Why, she said. You know you'll never catch me, right? She didn't say it to be cruel. She said it like weather.",
                    {"pose": {"jade": "shrug"}, "emotion": "pride"},
                ),
                (
                    "I said, I'm not trying to catch you. I'm trying to catch the girl I was yesterday. Jade laughed, but she didn't walk away right away.",
                    {"pose": {"me": "arms_crossed", "jade": "look_back"}, "loop": "What does Jade really think?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "calm",
            "track_stadium",
            opt=5,
            name="coach",
            who=["me", "coach"],
            beats=[
                (
                    "Coach Ray started leaving the stadium gate unlocked at five. He never mentioned it. He just did it.",
                    {"pose": {"coach": "stand"}, "props": ["keys"], "sfx": ["keys"]},
                ),
                (
                    "Some mornings he'd be in the stands with a thermos, timing me without telling me.",
                    {"pose": {"coach": "sit"}, "card": {"type": "clock", "text": "2:41"}},
                ),
                (
                    "Day sixty, he finally spoke. He said, you're not getting faster yet. You're getting harder to stop. That comes first.",
                    {"pose": {"coach": "point", "me": "stand"}, "accent": ["harder to stop"]},
                ),
            ],
        ),
        sec(
            "escalation",
            "loneliness",
            "empty_street",
            opt=6,
            name="the middle",
            who=["me", "habit"],
            beats=[
                (
                    "Nobody tells you about the middle. Day one hundred feels exactly like day ninety-nine. No fireworks. No crowd.",
                    {
                        "pose": {"me": "hunch"},
                        "card": {"type": "counter", "value": 100, "label": "DAYS"},
                        "accent": ["one hundred"],
                    },
                ),
                (
                    "My friends went to parties. I went to bed at nine. My best friend said I'd become boring. She wasn't wrong.",
                    {"scene": "bedroom", "who": ["me"], "pose": {"me": "sad"}},
                ),
                (
                    "Habit is boring. That's the secret. It's supposed to be boring. Boring is what it looks like when you stop negotiating with yourself.",
                    {"scene": "concept_space", "pose": {"habit": "stand", "me": "stand"}},
                ),
            ],
        ),
        sec(
            "escalation",
            "joy",
            "concept_space",
            opt=7,
            name="motivation returns",
            who=["me", "motivation", "habit"],
            beats=[
                (
                    "Around day one fifty, Motivation came back. Like nothing happened. She said, wow, look at you, I knew you could do it.",
                    {"moves": {"motivation": "enter"}, "pose": {"motivation": "arms_up"}},
                ),
                (
                    "She stayed for one good week. Then a cold Tuesday came, and she disappeared again.",
                    {"moves": {"motivation": "exit"}, "emotion": "loneliness"},
                ),
                (
                    "I didn't even look for her. Habit was already at the door, tying its shoes.",
                    {"pose": {"habit": "kneel", "me": "stand"}, "loop": "Will Habit be enough on race day?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "fear",
            "track_stadium",
            opt=8,
            name="injury",
            who=["me", "coach"],
            beats=[
                (
                    "Day two hundred and eight, I twisted my ankle on a dark curb. Six weeks, the doctor said. No running.",
                    {"pose": {"me": "fall"}, "cam": "shake", "sfx": ["gasp"], "accent": ["six weeks"]},
                ),
                (
                    "I cried harder than I did after the race. I thought the streak was over. I thought I was over.",
                    {"pose": {"me": "cry"}},
                ),
                (
                    "Coach Ray handed me a notebook. He said, a streak isn't about running. It's about showing up. Show up and stretch. Show up and watch. Write it down.",
                    {"pose": {"coach": "hold_out"}, "props": ["book"]},
                ),
                (
                    "So for forty-two mornings I limped to the stadium at five twelve and stretched what I could. The streak survived.",
                    {"pose": {"me": "sit"}, "card": {"type": "clock", "text": "5:12 AM"}, "emotion": "determination"},
                ),
            ],
        ),
        sec(
            "escalation",
            "triumph",
            "track_stadium",
            opt=9,
            name="first win",
            who=["me", "jade"],
            beats=[
                (
                    "Day three hundred, I finished a race in fourth place. Not first. Fourth. I screamed like I'd won the Olympics.",
                    {
                        "pose": {"me": "arms_up"},
                        "sfx": ["crowd"],
                        "card": {"type": "scoreboard", "rows": [["1ST", "JADE"], ["4TH", "ME"]], "highlight": 1},
                    },
                ),
                (
                    "Jade crossed the finish line first, as usual. But this time she looked back to see where I was.",
                    {"pose": {"jade": "look_back"}},
                ),
                (
                    "That look was the best thing anyone had ever given me. It meant I was close enough to notice.",
                    {"pose": {"me": "hold_chest"}, "loop": "How close will she get?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "determination",
            "bedroom",
            opt=10,
            name="calendar",
            who=["me"],
            beats=[
                (
                    "I taped a paper calendar to my bedroom wall. Every morning after the run, I drew one red X.",
                    {"pose": {"me": "point"}, "props": ["book"]},
                ),
                (
                    "After a few weeks, the X's made a chain. And the chain started to matter more than the running.",
                    {"pose": {"me": "stand"}, "card": {"type": "counter", "value": 31, "label": "DAYS IN A ROW"}},
                ),
                (
                    "Some mornings I didn't run for me. I ran so I wouldn't have to look at a gap in that chain.",
                    {"pose": {"me": "arms_crossed"}, "loop": "What happens if the chain breaks?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "loneliness",
            "empty_street",
            opt=11,
            name="winter",
            who=["me", "habit"],
            beats=[
                (
                    "Then winter came. Five twelve in January is not morning. It's just a colder kind of night.",
                    {"pose": {"me": "hunch", "habit": "stand"}, "card": {"type": "clock", "text": "5:12 AM"}},
                ),
                (
                    "My fingers went numb inside two pairs of gloves. My breath froze on my scarf. The streetlights were still on.",
                    {"pose": {"me": "hunch"}, "sfx": ["wind_gust"]},
                ),
                (
                    "Habit ran beside me in silence. Some days that silence felt lonely. Some days it felt like the only friend who never lied to me.",
                    {"moves": {"me": "run", "habit": "run"}},
                ),
            ],
        ),
        sec(
            "escalation",
            "warmth",
            "kitchen_table",
            opt=12,
            name="dad worries",
            who=["me"],
            beats=[
                (
                    "One night, Dad caught me icing my shins at the kitchen table. He sat down across from me, still in his flour-covered shirt.",
                    {"pose": {"me": "sit"}},
                ),
                (
                    "He said, you don't have to be the best, you know. You just have to be you. I said, I know, Dad. I'm just practicing being me earlier.",
                    {"pose": {"me": "shrug"}, "emotion": "calm"},
                ),
                (
                    "He laughed, and then he said quietly, I hear you leave. Every morning. Three minutes before me.",
                    {
                        "pose": {"me": "hold_chest"},
                        "accent": ["three minutes"],
                        "emotion": "memory",
                        "loop": "What does Dad think of it?",
                    },
                ),
            ],
        ),
        sec(
            "escalation",
            "anger",
            "track_stadium",
            opt=13,
            name="excuses",
            who=["me", "jade"],
            beats=[
                (
                    "Around day two fifty, I got angry. Really angry. I'd done everything right, and Jade still beat me by thirty meters.",
                    {"pose": {"me": "angry", "jade": "arms_up"}},
                ),
                (
                    "I threw my water bottle at the fence. I told Coach Ray this was stupid. Some people are just born fast.",
                    {"pose": {"me": "angry"}, "sfx": ["glass_break"]},
                ),
                (
                    "He didn't argue. He just showed me my times from day one and my times from that week. Nineteen seconds faster. I hadn't even noticed.",
                    {
                        "who": ["me", "coach"],
                        "pose": {"coach": "hold_out", "me": "read"},
                        "props": ["book"],
                        "accent": ["Nineteen seconds"],
                    },
                ),
                (
                    "Progress is quiet, he said. That's why people quit right before it gets loud.",
                    {
                        "who": ["me", "coach"],
                        "pose": {"coach": "point"},
                        "emotion": "determination",
                        "loop": "When will it get loud?",
                    },
                ),
            ],
        ),
        sec(
            "escalation",
            "calm",
            "empty_street",
            opt=14,
            name="the baker",
            who=["me"],
            beats=[
                (
                    "Most mornings I ran past Dad's bakery just as the lights came on. Through the window I could see him kneading dough, alone.",
                    {"scene": "cafe", "pose": {"me": "stand"}},
                ),
                (
                    "He never looked up. He didn't need an audience. The bread got made either way.",
                    {"scene": "cafe", "pose": {"me": "look_back"}, "emotion": "memory"},
                ),
            ],
        ),
        sec(
            "escalation",
            "fear",
            "track_stadium",
            who=["me", "jade"],
            beats=[
                (
                    "Day three ninety-nine was the regional final. Eight hundred meters. Same track where I'd finished last.",
                    {"pose": {"me": "stand", "jade": "stand"}, "accent": ["three ninety-nine"], "sfx": ["crowd"]},
                ),
                (
                    "At the last turn, I was second. Second. Right on Jade's shoulder. I could hear her breathing.",
                    {
                        "moves": {"me": "run", "jade": "run"},
                        "card": {"type": "scoreboard", "rows": [["1ST", "JADE"], ["2ND", "ME"]], "highlight": 1},
                        "sfx": ["heartbeat"],
                        "cam": "shake",
                        "mus": 0.9,
                    },
                ),
            ],
        ),
        sec(
            "turn",
            "grief",
            "track_stadium",
            who=["me", "jade"],
            beats=[
                ("Then.", {"pose": {"me": "stand"}, "cam": "hold", "mus": 0.1}),
                (
                    "Jade's foot caught the rail. She went down hard, right in front of me.",
                    {"pose": {"jade": "fall"}, "cam": "shake", "sfx": ["sub_hit"], "palette": "grief_grey"},
                ),
                (
                    "Four hundred mornings had trained me for one thing. Keep going. And for the first time, I stopped.",
                    {"pose": {"me": "kneel_reach"}, "accent": ["stopped"], "mus": 0.2},
                ),
            ],
        ),
        sec(
            "consequence",
            "warmth",
            "track_stadium",
            who=["me", "jade"],
            beats=[
                (
                    "I knelt and held out my hand. Jade looked at it like she didn't understand what it was.",
                    {"pose": {"me": "reach", "jade": "sit"}, "cam": "close"},
                ),
                (
                    "Six girls ran past us. The crowd went quiet. Then Jade took my hand, and we got up together.",
                    {"pose": {"me": "hold_hands", "jade": "hold_hands"}, "sfx": ["crowd"]},
                ),
                (
                    "We crossed the line last. Together. Seventh and eighth. I didn't care which one I was.",
                    {"pose": {"me": "hold_hands", "jade": "hold_hands"}, "card": {"type": "tag", "text": "LAST"}},
                ),
            ],
        ),
        sec(
            "consequence",
            "calm",
            "track_stadium",
            opt=2,
            name="coach after",
            who=["me", "coach"],
            beats=[
                (
                    "After the race, Coach Ray found me sitting on the same bench where I'd cried a year before.",
                    {"pose": {"me": "sit", "coach": "stand"}},
                ),
                (
                    "I said, I'm sorry. I had it. I really had it. He sat down next to me and didn't say anything for a while.",
                    {"pose": {"coach": "sit"}},
                ),
                (
                    "Then he said, you didn't build four hundred mornings to win one race. You built them so you'd know exactly who you are when it counts. Now you know.",
                    {"pose": {"coach": "point"}, "accent": ["four hundred"], "emotion": "hope"},
                ),
            ],
        ),
        sec(
            "consequence",
            "gratitude",
            "concept_space",
            opt=4,
            name="habit speaks",
            who=["me", "habit", "motivation"],
            beats=[
                (
                    "That night, Motivation showed up again with balloons. Shame about the race, she said. Want to start over Monday?",
                    {"pose": {"motivation": "shrug"}, "moves": {"motivation": "enter"}},
                ),
                (
                    "I said no thanks. I don't start over. I just keep going.",
                    {"pose": {"me": "arms_crossed"}, "moves": {"motivation": "exit"}},
                ),
                (
                    "Habit didn't say anything. It never does. It just set the alarm.",
                    {"pose": {"habit": "stand"}, "card": {"type": "clock", "text": "5:12 AM"}},
                ),
            ],
        ),
        sec(
            "consequence",
            "memory",
            "kitchen_table",
            opt=6,
            name="dad",
            who=["me"],
            beats=[
                (
                    "When I got home, Dad was asleep at the kitchen table in his flour-covered shirt. He'd come straight from the bakery to watch the race.",
                    {"pose": {"me": "stand"}},
                ),
                (
                    "On the table was a note. I saw you stop. That's the fastest I've ever seen you.",
                    {"props": ["letter"], "pose": {"me": "read"}, "cam": "close", "accent": ["fastest"]},
                ),
            ],
        ),
        sec(
            "consequence",
            "warmth",
            "track_stadium",
            opt=8,
            name="jade confesses",
            who=["me", "jade"],
            beats=[
                (
                    "Later, Jade found me by the water fountain. She had ice on her knee and something else on her face.",
                    {"pose": {"jade": "stand", "me": "stand"}},
                ),
                (
                    "She said, I never trained like you. Not because I didn't need to. Because I was scared to find out how good I could be if I tried.",
                    {"pose": {"jade": "sad"}, "emotion": "fear"},
                ),
                (
                    "Talent is a nice place to hide, she said. Nobody can say you failed if you never really tried.",
                    {"pose": {"jade": "shrug"}, "accent": ["hide"], "loop": "What will Jade do now?"},
                ),
            ],
        ),
        sec(
            "consequence",
            "joy",
            "room_lamp",
            opt=9,
            name="the video",
            who=["me"],
            beats=[
                (
                    "Somebody in the stands had filmed it. Two girls, getting up together, crossing the line last.",
                    {
                        "props": ["phone"],
                        "pose": {"me": "look_at_phone"},
                        "card": {
                            "type": "comments",
                            "handle": "@trackmom22",
                            "followers": "",
                            "lines": ["I'm crying at a high school race", "This is what sport is for"],
                        },
                    },
                ),
                (
                    "By the weekend, strangers were writing to me. A boy who'd quit swimming. A woman learning to walk again after surgery.",
                    {"pose": {"me": "read"}, "props": ["phone"]},
                ),
                (
                    "They all asked the same thing. How do you keep going when nobody's watching? I wrote back the same answer. You don't decide every morning. You decided once.",
                    {"pose": {"me": "type"}, "emotion": "gratitude"},
                ),
            ],
        ),
        sec(
            "consequence",
            "calm",
            "bedroom",
            opt=10,
            name="the chain",
            who=["me"],
            beats=[
                (
                    "That night I looked at my bedroom wall. Three hundred and ninety-nine red X's. One empty square left.",
                    {"pose": {"me": "stand"}, "card": {"type": "counter", "value": 399, "label": "X'S"}},
                ),
                (
                    "I'd lost the race. And I'd never felt less like a loser in my whole life.",
                    {"pose": {"me": "look_up"}, "emotion": "hope"},
                ),
            ],
        ),
        sec(
            "consequence",
            "gratitude",
            "track_stadium",
            opt=11,
            name="the gate",
            who=["me", "coach"],
            beats=[
                (
                    "At the end of the season, Coach Ray gave me a small key on a red string. The stadium gate.",
                    {"props": ["keys"], "pose": {"coach": "hold_out", "me": "reach"}, "sfx": ["keys"]},
                ),
                (
                    "He said, I'm getting too old for five a.m. Somebody else has to open up now.",
                    {"pose": {"coach": "shrug"}, "emotion": "warmth"},
                ),
            ],
        ),
        sec(
            "consequence",
            "hope",
            "bedroom",
            opt=12,
            name="the alarm",
            who=["me"],
            beats=[
                (
                    "Before bed, I almost turned off the alarm. One morning off, I thought. I've earned it.",
                    {"pose": {"me": "look_at_phone"}, "props": ["phone"]},
                ),
                (
                    "Then I looked at the empty square on the wall and left it on. Five twelve. Like always.",
                    {"pose": {"me": "lie_in_bed"}, "card": {"type": "clock", "text": "5:12 AM"}},
                ),
            ],
        ),
        sec(
            "payoff",
            "hope",
            "track_stadium",
            who=["me", "jade", "habit"],
            beats=[
                (
                    "The next morning was day four hundred. At five twelve, I opened the door, and Habit was there, like always.",
                    {
                        "accent": ["four hundred"],
                        "pose": {"me": "stand", "habit": "stand"},
                        "card": {"type": "clock", "text": "5:12 AM"},
                        "mus": 0.5,
                    },
                ),
                (
                    "And next to Habit stood Jade. In running shoes. Yawning. She said, so is this how you do it?",
                    {"pose": {"jade": "shrug"}, "palette": "dawn_pink", "mus": 0.7},
                ),
                (
                    "Day four hundred and one, there were two of us. We're still running.",
                    {"moves": {"me": "run", "jade": "run"}, "palette": "dawn_pink", "mus": 0.9},
                ),
            ],
        ),
        sec(
            "question",
            "hope",
            "track_stadium",
            beats=[
                ("So I'll ask you. What would four hundred mornings make of you?", {"pose": {"me": "look_up"}, "cam": "hold"}),
            ],
        ),
    ],
}
