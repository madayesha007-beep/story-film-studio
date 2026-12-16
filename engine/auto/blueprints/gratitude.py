"""Gratitude: a school bus driver who waited forty seconds every morning for twelve years."""

from ..blueprint_kit import sec

BLUEPRINT = {
    "id": "forty-seconds",
    "tone": "gratitude",
    "themes": [
        "school",
        "bus",
        "driver",
        "kindness",
        "stranger",
        "teacher",
        "mother",
        "nurse",
        "gratitude",
        "thank",
        "waiting",
        "late",
    ],
    "title": "Forty Seconds",
    "titles": [
        "A Bus Driver Waited 40 Seconds for Me. For 12 Years.",
        "The Man Who Waited For Me Every Morning",
        "Forty Seconds I Never Thanked Him For",
        "Why Bus Number 9 Was Always Late",
        "I Found Out Why the Bus Always Waited",
    ],
    "hooks": [
        "For twelve years, a bus driver waited forty seconds for me. I never knew.",
        "Bus number nine was late every morning. Forty seconds late. Because of me.",
        "Forty seconds a day. Twelve years. I only found out at graduation.",
    ],
    "anchor": {"text": "forty seconds", "kind": "number"},
    "question": [
        "Who waited for you without saying a word?",
        "Whose forty seconds carried you?",
        "Who held the door for you when you weren't looking?",
        "Who will you wait for tomorrow?",
        "What quiet kindness are you forgetting to thank?",
    ],
    "characters": [
        {"id": "me", "name": "I", "role": "protagonist", "markers": ["long_hair"]},
        {"id": "hal", "name": "Mr. Hal", "role": "support", "age": "old", "markers": ["cap", "beard"]},
        {"id": "mom", "name": "Mom", "role": "support", "markers": ["bun"]},
        {"id": "kid", "name": "Theo", "role": "support", "age": "child", "markers": ["glasses"]},
    ],
    "sections": [
        sec(
            "hook",
            "mystery",
            "empty_street",
            [
                (
                    "For twelve years, a bus driver waited forty seconds for me. I never knew.",
                    {
                        "accent": ["forty seconds"],
                        "pose": {"me": "run"},
                        "moves": {"me": "run"},
                        "cam": "push_in",
                        "loop": "Why did he wait, and why didn't she know?",
                        "card": {"type": "clock", "text": "7:14 AM"},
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
                    "My mom was a night nurse. She worked twelve-hour shifts and came home at seven every morning, smelling like hand soap.",
                    {"pose": {"mom": "hunch", "me": "sit"}},
                ),
                (
                    "Every morning she made my lunch with her coat still on. Every morning I was late.",
                    {"pose": {"mom": "hold_out"}, "props": ["bag"]},
                ),
                (
                    "The school bus stopped at the bottom of our hill at seven fourteen. I was always halfway down the hill at seven fourteen.",
                    {
                        "scene": "empty_street",
                        "who": ["me"],
                        "moves": {"me": "run"},
                        "card": {"type": "clock", "text": "7:14 AM"},
                    },
                ),
                (
                    "And every single morning, bus number nine was still there. Doors open. Engine humming. Like it had all the time in the world.",
                    {
                        "scene": "road",
                        "who": ["me", "hal"],
                        "pose": {"hal": "sit"},
                        "props": ["bus"],
                        "loop": "Why was bus nine always waiting?",
                    },
                ),
            ],
        ),
        sec(
            "setup",
            "joy",
            "road",
            opt=1,
            name="mr hal",
            who=["me", "hal"],
            beats=[
                (
                    "The driver was Mr. Hal. Big grey beard. Baseball cap. He hummed old songs and called every kid captain.",
                    {"pose": {"hal": "wave"}},
                ),
                (
                    "Morning, captain, he'd say as I climbed on, out of breath, with my shoelaces untied.",
                    {"pose": {"hal": "wave", "me": "hunch"}},
                ),
                (
                    "I never said good morning back. I was seven, then ten, then fourteen. I was too sleepy, then too shy, then too cool.",
                    {"pose": {"me": "sad"}, "emotion": "guilt"},
                ),
            ],
        ),
        sec(
            "setup",
            "memory",
            "kitchen_table",
            opt=3,
            name="first day",
            who=["me", "mom"],
            beats=[
                (
                    "I barely remember my first day of school. I remember a yellow backpack bigger than me, and my mom's hands shaking a little as she zipped it.",
                    {"pose": {"mom": "kneel", "me": "stand"}, "props": ["bag"]},
                ),
                (
                    "She'd just come off a double shift. She walked me down the hill and talked to the bus driver for a long time while I sat in the front seat.",
                    {"scene": "road", "pose": {"mom": "stand"}},
                ),
                (
                    "I didn't hear what she said. I was too busy looking at the big round mirror above his head.",
                    {"scene": "road", "pose": {"me": "look_up"}, "loop": "What did Mom say to him?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "anger",
            "road",
            who=["me", "hal"],
            beats=[
                (
                    "The other kids hated it. Why do we always wait for her, they said. Hal, she's late again. Just go.",
                    {"pose": {"me": "sad", "hal": "sit"}, "emotion": "shame"},
                ),
                (
                    "Mr. Hal always had an excuse. Engine's cold today, captain. Light was slow back there. Mirror needs adjusting.",
                    {"pose": {"hal": "shrug"}, "emotion": "calm"},
                ),
                (
                    "Once, a kid timed it on his watch. Forty seconds, he said. We wait forty seconds for her every day.",
                    {
                        "pose": {"hal": "stand"},
                        "accent": ["Forty seconds"],
                        "card": {"type": "counter", "value": 40, "label": "SECONDS"},
                    },
                ),
                (
                    "I wanted the floor to swallow me. I sat in the back after that. I never sat up front again.",
                    {"pose": {"me": "head_in_hands"}, "loop": "Will she ever learn why he waited?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "fear",
            "city_night_rain",
            opt=2,
            name="the storm",
            who=["me", "hal"],
            beats=[
                (
                    "In fourth grade, there was a storm so bad they almost closed the schools. Mom was stuck at the hospital.",
                    {"sfx": ["thunder", "rain"], "pose": {"me": "stand"}},
                ),
                (
                    "I walked down the hill alone in rain boots that were too big. The street was empty. I was sure I'd missed it.",
                    {"moves": {"me": "walk_right"}, "emotion": "loneliness"},
                ),
                (
                    "But bus number nine was there, hazard lights blinking in the rain. Mr. Hal was standing outside it with a giant umbrella.",
                    {"pose": {"hal": "stand"}, "props": ["umbrella"], "emotion": "warmth"},
                ),
                (
                    "He didn't say anything about the time. He just said, there you are, captain. I had a feeling.",
                    {"pose": {"hal": "wave"}, "loop": "How did he always know?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "shame",
            "road",
            opt=4,
            name="the rude day",
            who=["me", "hal"],
            beats=[
                (
                    "When I was fifteen, I had a terrible morning. I'd fought with my mom. I'd failed a test. My hair wouldn't work.",
                    {"scene": "kitchen_table", "who": ["me", "mom"], "pose": {"me": "angry", "mom": "sad"}, "emotion": "anger"},
                ),
                (
                    "I got on the bus and Mr. Hal said, morning, captain. And I said, stop calling me that. I'm not a kid.",
                    {"pose": {"me": "angry", "hal": "sit"}, "emotion": "anger"},
                ),
                (
                    "He just nodded. Fair enough, he said. And the next morning he said, morning, miss. Like it was nothing.",
                    {"pose": {"hal": "shrug"}, "emotion": "calm"},
                ),
                (
                    "He still waited forty seconds. He waited forty seconds for a girl who'd just been rude to him.",
                    {"pose": {"me": "sad"}, "accent": ["forty seconds"], "emotion": "guilt"},
                ),
            ],
        ),
        sec(
            "escalation",
            "loneliness",
            "bedroom",
            opt=6,
            name="sick day",
            who=["me"],
            beats=[
                (
                    "In eighth grade, I had the flu and missed a whole week. Mom was working, so I stayed home alone and watched the street from my window.",
                    {"pose": {"me": "lie_in_bed"}},
                ),
                (
                    "Every morning at seven fourteen, bus number nine stopped at the bottom of the hill. And sat there. Doors open.",
                    {"scene": "road", "who": ["hal"], "pose": {"hal": "sit"}, "card": {"type": "clock", "text": "7:14 AM"}},
                ),
                (
                    "Forty seconds. Then it left. Every day that week. Waiting for a girl who wasn't coming.",
                    {"pose": {"me": "hold_chest"}, "accent": ["Forty seconds"], "loop": "Who asked him to wait?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "memory",
            "kitchen_table",
            opt=7,
            name="mom tired",
            who=["me", "mom"],
            beats=[
                (
                    "By high school, I noticed how tired Mom really was. She'd fall asleep sitting up, holding a cup of coffee she never drank.",
                    {"pose": {"mom": "sit"}, "props": ["cup"]},
                ),
                (
                    "I'd take the cup out of her hands and cover her with a blanket, and I'd run down the hill, late again.",
                    {"pose": {"me": "hold_out"}},
                ),
                (
                    "I never told her the bus always waited. I didn't want her to feel like she owed anybody. We already owed so many people.",
                    {"pose": {"me": "sad"}, "emotion": "guilt"},
                ),
            ],
        ),
        sec(
            "escalation",
            "anger",
            "office",
            opt=8,
            name="the complaint",
            who=["hal"],
            beats=[
                (
                    "What I didn't know then was that a parent had complained to the bus company. Bus nine is always late, they wrote.",
                    {
                        "pose": {"hal": "sit"},
                        "card": {"type": "phone", "title": "Complaint", "lines": ["Bus 9 late again", "Every single day"]},
                    },
                ),
                (
                    "His manager called him in. Mr. Hal said the route was hard. He said the hill was steep. He said a lot of things.",
                    {"pose": {"hal": "shrug"}},
                ),
                (
                    "He lost his yearly bonus that spring. He never mentioned it to anyone.",
                    {"pose": {"hal": "sad"}, "accent": ["bonus"], "emotion": "guilt", "loop": "Why would he give that up?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "joy",
            "road",
            opt=9,
            name="the last ride",
            who=["me", "hal"],
            beats=[
                (
                    "On my last day of high school, I ran down the hill for the very last time. Late, of course.",
                    {"moves": {"me": "run"}, "card": {"type": "clock", "text": "7:14 AM"}},
                ),
                (
                    "Mr. Hal was waiting. Doors open. He said, last ride, miss. And for some reason I said, morning, Mr. Hal.",
                    {"pose": {"hal": "wave", "me": "wave"}, "accent": ["morning"]},
                ),
                (
                    "The first time in twelve years. He smiled so wide I could see it in the big round mirror.",
                    {"pose": {"hal": "arms_up"}, "emotion": "warmth"},
                ),
            ],
        ),
        sec(
            "escalation",
            "joy",
            "road",
            opt=10,
            name="peppermints",
            who=["me", "hal"],
            beats=[
                (
                    "Mr. Hal kept a jar of peppermints by the steering wheel. On your birthday, you got two.",
                    {"pose": {"hal": "hold_out"}, "props": ["cup"]},
                ),
                (
                    "He knew every kid's birthday. Forty kids. He never wrote them down. He just knew.",
                    {"pose": {"hal": "point"}, "emotion": "warmth"},
                ),
                (
                    "On my tenth birthday, Mom was working a double. Nobody at home remembered. Mr. Hal handed me two peppermints and said, double digits, captain.",
                    {"pose": {"hal": "hold_out", "me": "reach"}, "accent": ["two peppermints"]},
                ),
                (
                    "I ate one and kept the other in my pocket until it melted. I never told him that.",
                    {"pose": {"me": "hold_chest"}, "emotion": "memory"},
                ),
            ],
        ),
        sec(
            "escalation",
            "fear",
            "empty_street",
            opt=11,
            name="snow",
            who=["me", "hal"],
            beats=[
                (
                    "In sixth grade, it snowed so hard our hill turned to ice. No bus could stop at the bottom. I stood at our door, sure I'd miss school.",
                    {"pose": {"me": "sad"}, "emotion": "loneliness"},
                ),
                (
                    "Then I heard chains on the road. Bus number nine came all the way up the hill, slow, sideways, crunching. Right to our door.",
                    {"scene": "road", "props": ["bus"], "sfx": ["car_pass"]},
                ),
                (
                    "He said, hill's too slippery for a captain. Hop on. It took him twenty minutes to get back down. Everybody was late that day.",
                    {"pose": {"hal": "wave", "me": "run"}, "loop": "Why would he risk that for her?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "loneliness",
            "hospital",
            opt=12,
            name="mom's window",
            who=["mom"],
            beats=[
                (
                    "Mom told me later that on some mornings, if her shift ran long, she'd stand at the hospital window and look toward our hill.",
                    {"pose": {"mom": "look_back"}},
                ),
                (
                    "She couldn't see the bus from there. She just stood there for forty seconds, she said, and prayed that someone would wait.",
                    {"pose": {"mom": "pray"}, "accent": ["forty seconds"]},
                ),
                (
                    "She never knew for sure that he did. She just hoped. Every morning. Twelve years of hoping.",
                    {"pose": {"mom": "sad"}, "emotion": "guilt", "loop": "Did Mom know he kept waiting?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "shame",
            "classroom",
            opt=13,
            name="the joke",
            who=["me"],
            beats=[
                (
                    "In ninth grade, a boy in my class started calling me Forty. Hey Forty, he'd say. Running late, Forty?",
                    {"pose": {"me": "sad"}, "accent": ["Forty"]},
                ),
                (
                    "Everybody laughed. I laughed too, because that's what you do. Then I cried in the bathroom between classes.",
                    {"pose": {"me": "cry"}},
                ),
                (
                    "The next morning I got up at six. I made my own lunch. I ran down the hill and made the bus on time for the first time in my life.",
                    {"scene": "empty_street", "moves": {"me": "run"}, "emotion": "determination"},
                ),
                (
                    "Mr. Hal looked at me in his big round mirror for a long moment. Then he just said, well, look at you, captain. He didn't sound happy.",
                    {"scene": "road", "who": ["me", "hal"], "pose": {"hal": "sit"}, "loop": "Why wasn't he happy?"},
                ),
            ],
        ),
        sec(
            "escalation",
            "calm",
            "classroom",
            who=["me", "mom"],
            beats=[
                (
                    "At graduation, I looked for my mom in the crowd. She'd traded three shifts to be there. She was crying before they even said my name.",
                    {"pose": {"me": "arms_up", "mom": "cry"}, "sfx": ["crowd"]},
                ),
                (
                    "Afterwards, she pulled me aside. She said, there's someone outside who'd like to say goodbye. And then she told me.",
                    {"pose": {"mom": "point"}, "loop": "What did Mom tell her?", "mus": 0.3},
                ),
            ],
        ),
        sec(
            "turn",
            "grief",
            "road",
            who=["me", "mom"],
            beats=[
                ("Wait.", {"pose": {"me": "stand"}, "cam": "hold", "mus": 0.1}),
                (
                    "On my very first day of school, Mom had asked Mr. Hal one favor. Please wait for her. I can't always make it home in time.",
                    {"pose": {"mom": "sad", "me": "hold_chest"}, "palette": "grief_grey", "emotion": "grief"},
                ),
                (
                    "She meant that one morning. He'd waited every school morning for twelve years. Forty seconds, every day. Nobody asked him to keep going.",
                    {"accent": ["Forty seconds"], "pose": {"me": "cry"}, "cam": "shake", "sfx": ["sub_hit"], "mus": 0.2},
                ),
            ],
        ),
        sec(
            "consequence",
            "gratitude",
            "road",
            who=["me", "hal"],
            beats=[
                (
                    "He was standing by bus number nine in the parking lot, in a shirt that didn't fit, holding a small paper bag.",
                    {"pose": {"hal": "stand"}, "props": ["bag"]},
                ),
                (
                    "I couldn't say anything. I just hugged him. He smelled like engine oil and peppermint.",
                    {"pose": {"me": "hug", "hal": "hug"}, "cam": "close"},
                ),
                (
                    "He said, you made it, captain. I said, only because you waited. And he said, waiting's easy. Running down that hill every day, that's the hard part.",
                    {"pose": {"hal": "hug", "me": "hug"}, "accent": ["waited"]},
                ),
            ],
        ),
        sec(
            "consequence",
            "memory",
            "road",
            opt=2,
            name="the math",
            who=["me"],
            beats=[
                (
                    "That night, I did the math. Forty seconds. One hundred eighty school days. Twelve years.",
                    {"pose": {"me": "sit"}, "card": {"type": "counter", "value": 24, "label": "HOURS OF WAITING"}},
                ),
                (
                    "A full day of his life. Twenty-four hours, spent sitting at the bottom of my hill, with the doors open.",
                    {"pose": {"me": "hold_chest"}, "accent": ["Twenty-four hours"]},
                ),
                (
                    "I'd spent twelve years being embarrassed by those forty seconds. He'd spent them being kind.",
                    {"pose": {"me": "cry"}, "emotion": "guilt"},
                ),
            ],
        ),
        sec(
            "consequence",
            "warmth",
            "road",
            opt=4,
            name="the paper bag",
            who=["me", "hal"],
            beats=[
                (
                    "Inside the paper bag was a small brass bus bell. The kind you pull to say stop.",
                    {"props": ["gift"], "pose": {"me": "hold_out"}},
                ),
                (
                    "He said, they're retiring my old bus. I wanted you to have the bell. You were my best stop.",
                    {"pose": {"hal": "point"}, "accent": ["best stop"]},
                ),
                (
                    "I've kept it on my desk ever since. Every time I see it, I hear the doors open.",
                    {"scene": "classroom", "who": ["me"], "pose": {"me": "sit"}, "props": ["gift"]},
                ),
            ],
        ),
        sec(
            "consequence",
            "gratitude",
            "kitchen_table",
            opt=6,
            name="mom",
            who=["me", "mom"],
            beats=[
                (
                    "When we got home, I made Mom a cup of coffee and watched her actually drink it.",
                    {"props": ["cup"], "pose": {"mom": "sit", "me": "hold_out"}},
                ),
                (
                    "I said, you never told me. She said, he asked me not to. He said, let her think she's just lucky.",
                    {"pose": {"mom": "shrug"}, "accent": ["lucky"]},
                ),
                (
                    "Lucky. I'd been carried for twelve years and called it luck.",
                    {"pose": {"me": "head_in_hands"}, "emotion": "guilt"},
                ),
            ],
        ),
        sec(
            "consequence",
            "hope",
            "road",
            opt=8,
            name="letter to hal",
            who=["me", "hal"],
            beats=[
                (
                    "Years later, I wrote Mr. Hal a letter. Four pages. Every morning I could remember. The storm. The umbrella. The flu week.",
                    {"props": ["letter"], "pose": {"me": "type"}, "scene": "room_lamp", "who": ["me"]},
                ),
                (
                    "He called me after he read it. He didn't say much. He cleared his throat three times. Then he said, that's my best stop.",
                    {"pose": {"hal": "phone_to_ear"}, "props": ["phone"], "emotion": "warmth"},
                ),
            ],
        ),
        sec(
            "consequence",
            "warmth",
            "house",
            opt=10,
            name="his wife",
            who=["me", "hal"],
            beats=[
                (
                    "At Mr. Hal's retirement party, his wife found me by the snack table. She was tiny and fierce and wore his cap.",
                    {"pose": {"me": "stand"}},
                ),
                (
                    "She said, every evening for twelve years he came home and said the same three words. My captain made it.",
                    {"pose": {"me": "hold_chest"}, "accent": ["My captain made it"]},
                ),
                (
                    "I didn't know that I'd been part of his day. I thought he was just part of mine.",
                    {"pose": {"me": "cry"}, "emotion": "gratitude"},
                ),
            ],
        ),
        sec(
            "consequence",
            "determination",
            "classroom",
            opt=12,
            name="becoming a teacher",
            who=["me"],
            beats=[
                (
                    "I studied education. Four years. Lots of late nights. And every time I wanted to quit, I touched the brass bell on my desk.",
                    {"pose": {"me": "type"}, "props": ["gift"]},
                ),
                (
                    "Somebody waited for me once. Now it was my turn to do the waiting.",
                    {"pose": {"me": "stand"}, "emotion": "hope"},
                ),
            ],
        ),
        sec(
            "consequence",
            "memory",
            "road",
            opt=11,
            name="the mirror",
            who=["me", "hal"],
            beats=[
                (
                    "Before he drove away, I asked him about the morning I made it on time. Why he looked so sad.",
                    {"pose": {"me": "point", "hal": "sit"}},
                ),
                (
                    "He said, I thought something happened to your mom. A kid only stops being late when something at home changes.",
                    {"pose": {"hal": "shrug"}, "emotion": "warmth"},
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
                    "I'm a teacher now. Third grade. There's a boy in my class named Theo who's late every morning. His mom works nights.",
                    {"pose": {"me": "stand", "kid": "hunch"}, "mus": 0.5},
                ),
                (
                    "When the bell rings, I stand at the classroom door, and I wait. Forty seconds. Every day.",
                    {
                        "accent": ["Forty seconds"],
                        "pose": {"me": "stand"},
                        "card": {"type": "counter", "value": 40, "label": "SECONDS"},
                        "palette": "dawn_pink",
                        "mus": 0.7,
                    },
                ),
                (
                    "And when he runs in, out of breath, I say, morning, captain.",
                    {"pose": {"me": "wave", "kid": "run"}, "moves": {"kid": "run"}, "palette": "dawn_pink", "mus": 0.9},
                ),
            ],
        ),
        sec(
            "question",
            "hope",
            "classroom",
            beats=[
                ("So tell me. Who waited for you without saying a word?", {"pose": {"me": "look_up"}, "cam": "hold"}),
            ],
        ),
    ],
}
