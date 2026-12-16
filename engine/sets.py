"""Set library: static backgrounds (pre-rendered, lit by warm spotlights from below),
named anchors for blocking, and dynamic set features (door, clock, heart monitor, car, train)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .common import BG, GROUND, SEAT_TOP, stable_seed

SEAT_Y = GROUND - SEAT_TOP

LIGHTS = {  # key light colour, ambient multiplier, sky top, sky horizon
    "warm": ((255, 172, 92), 0.30, (9, 9, 12), (34, 22, 16)),
    "neutral": ((236, 212, 180), 0.28, (9, 9, 12), (22, 20, 20)),
    "cold": ((128, 158, 214), 0.24, (7, 8, 13), (16, 20, 30)),
    "night": ((112, 134, 196), 0.17, (5, 6, 11), (12, 15, 24)),
    "hospital": ((206, 224, 236), 0.30, (9, 10, 12), (20, 22, 26)),
    "sunrise": ((255, 168, 110), 0.30, (12, 10, 18), (70, 38, 30)),
    "memory": ((255, 206, 150), 0.36, (12, 11, 11), (40, 30, 22)),
}

# landscape and vertical stage regions in world px (x0, y0, x1, y1)
REGIONS = {"landscape": (-260, -160, 2180, 1240), "vertical": (-260, -620, 2180, 1700)}


@dataclass
class SetDef:
    name: str
    anchors: dict
    lights: list  # (x, y, radius, intensity)
    exterior: bool
    floor: str  # footstep surface: wood, tile, concrete, grass, gravel
    ambience: str
    surfaces: dict = field(default_factory=dict)
    windows: list = field(default_factory=list)  # (x0, y0, x1, y1) for indoor rain/snow
    features: dict = field(default_factory=dict)
    draw: object = None


class Painter:
    """Draws set pieces in world coords onto coverage/albedo (supersampled) and emissive layers."""

    def __init__(self, region, r, ss=2):
        self.x0, self.y0, self.x1, self.y1 = region
        self.r, self.ss = r, ss
        W = int((self.x1 - self.x0) * r)
        H = int((self.y1 - self.y0) * r)
        self.size = (W, H)
        self.cov = Image.new("L", (W * ss, H * ss), 0)
        self.alb = Image.new("L", (W * ss, H * ss), 0)
        self.dc, self.da = ImageDraw.Draw(self.cov), ImageDraw.Draw(self.alb)
        self.emis = Image.new("RGB", (W, H), (0, 0, 0))
        self.de = ImageDraw.Draw(self.emis)
        self.halos = []

    def P(self, x, y, k=None):
        k = self.ss if k is None else k
        return ((x - self.x0) * self.r * k, (y - self.y0) * self.r * k)

    def L(self, v, k=None):
        return v * self.r * (self.ss if k is None else k)

    def rect(self, x0, y0, x1, y1, a, r=0):
        a0, a1 = self.P(x0, y0), self.P(x1, y1)
        box = (a0[0], a0[1], a1[0], a1[1])
        self.dc.rounded_rectangle(box, radius=self.L(r), fill=255)
        self.da.rounded_rectangle(box, radius=self.L(r), fill=a)

    def poly(self, pts, a):
        q = [self.P(x, y) for x, y in pts]
        self.dc.polygon(q, fill=255)
        self.da.polygon(q, fill=a)

    def line(self, pts, w, a):
        q = [self.P(x, y) for x, y in pts]
        self.dc.line(q, fill=255, width=max(1, int(self.L(w))), joint="curve")
        self.da.line(q, fill=a, width=max(1, int(self.L(w))), joint="curve")
        rr = self.L(w) / 2
        for x, y in q:
            self.dc.ellipse((x - rr, y - rr, x + rr, y + rr), fill=255)
            self.da.ellipse((x - rr, y - rr, x + rr, y + rr), fill=a)

    def ellipse(self, cx, cy, rx, ry, a):
        a0, a1 = self.P(cx - rx, cy - ry), self.P(cx + rx, cy + ry)
        self.dc.ellipse((a0[0], a0[1], a1[0], a1[1]), fill=255)
        self.da.ellipse((a0[0], a0[1], a1[0], a1[1]), fill=a)

    def arc_ring(self, cx, cy, r, w, a):
        a0, a1 = self.P(cx - r, cy - r), self.P(cx + r, cy + r)
        self.dc.ellipse((a0[0], a0[1], a1[0], a1[1]), outline=255, width=max(1, int(self.L(w))))
        self.da.ellipse((a0[0], a0[1], a1[0], a1[1]), outline=a, width=max(1, int(self.L(w))))

    # emissive (light sources, lit windows, screens, moon): additive, with soft halo
    def glow_rect(self, x0, y0, x1, y1, col, halo=0.0):
        a0, a1 = self.P(x0, y0, 1), self.P(x1, y1, 1)
        self.de.rectangle((a0[0], a0[1], a1[0], a1[1]), fill=col)
        if halo:
            self.halos.append(((x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0) * 1.2, col, halo))

    def glow_disc(self, cx, cy, rad, col, halo=0.0):
        a0, a1 = self.P(cx - rad, cy - rad, 1), self.P(cx + rad, cy + rad, 1)
        self.de.ellipse((a0[0], a0[1], a1[0], a1[1]), fill=col)
        if halo:
            self.halos.append((cx, cy, rad * 4, col, halo))

    def glow_poly(self, pts, col, halo=0.0):
        self.de.polygon([self.P(x, y, 1) for x, y in pts], fill=col)
        if halo:
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            self.halos.append(
                ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(max(xs) - min(xs), max(ys) - min(ys)), col, halo)
            )


# ------------------------------------------------------------------ shared furniture
def bench(p, x0, x1, back=True, a=58):
    p.rect(x0, SEAT_Y, x1, SEAT_Y + 14, a, r=3)
    for lx in (x0 + 30, x1 - 30):
        p.line([(lx, SEAT_Y + 10), (lx - 6, GROUND)], 10, a - 8)
    if back:
        p.rect(x0 + 6, SEAT_Y - 66, x1 - 6, SEAT_Y - 52, a, r=3)
        p.rect(x0 + 6, SEAT_Y - 38, x1 - 6, SEAT_Y - 26, a, r=3)
        for lx in (x0 + 34, x1 - 34):
            p.line([(lx, SEAT_Y - 70), (lx, SEAT_Y)], 9, a - 6)


def chair(p, x, face=1, a=60):
    """Seat centred so a sitting stickman at x fits; backrest behind (opposite facing)."""
    sx0, sx1 = x - 14 * face - 40, x - 14 * face + 40
    lo, hi = min(sx0, sx1), max(sx0, sx1)
    p.rect(lo, SEAT_Y, hi, SEAT_Y + 11, a, r=2)
    bx = x - face * 54
    p.line([(bx, SEAT_Y + 6), (bx - face * 4, SEAT_Y - 128)], 10, a)
    p.line([(lo + 8, SEAT_Y + 8), (lo + 4, GROUND)], 8, a - 8)
    p.line([(hi - 8, SEAT_Y + 8), (hi - 4, GROUND)], 8, a - 8)


def table(p, x0, x1, top, a=56, round_=False):
    p.rect(x0, top, x1, top + 14, a, r=3)
    if round_:
        cx = (x0 + x1) / 2
        p.line([(cx, top + 10), (cx, GROUND - 8)], 12, a - 6)
        p.rect(cx - 50, GROUND - 10, cx + 50, GROUND, a - 6, r=3)
    else:
        for lx in (x0 + 18, x1 - 18):
            p.line([(lx, top + 10), (lx, GROUND)], 11, a - 8)


def bed(p, x0, x1, head_right=False, a=58):
    p.rect(x0, SEAT_Y, x1, SEAT_Y + 26, 74, r=8)  # mattress / sheet
    p.rect(x0 - 6, SEAT_Y + 26, x1 + 6, SEAT_Y + 40, a - 6, r=3)
    hx = x1 if head_right else x0
    p.rect(hx - 12, SEAT_Y - 120, hx + 12, GROUND, a, r=4)  # headboard
    fx = x0 if head_right else x1
    p.rect(fx - 9, SEAT_Y - 44, fx + 9, GROUND, a - 4, r=3)
    px = x1 - 70 if head_right else x0 + 70
    p.ellipse(px, SEAT_Y - 8, 46, 15, 84)  # pillow


def window(p, x0, y0, x1, y1, a=52, panes=True, blinds=False):
    p.rect(x0 - 10, y0 - 10, x1 + 10, y1 + 10, a, r=2)
    p.rect(x0, y0, x1, y1, 14)
    if panes:
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        p.line([(mx, y0), (mx, y1)], 9, a)
        p.line([(x0, my), (x1, my)], 9, a)
    if blinds:
        y = y0 + 16
        while y < y1 - 6:
            p.line([(x0 + 4, y), (x1 - 4, y)], 4, a - 8)
            y += 24
    p.rect(x0 - 24, y1 + 10, x1 + 24, y1 + 22, a + 4, r=2)


def skyline(p, x0, x1, base, seed, a=26, lit=(255, 190, 120)):
    rng = np.random.default_rng(seed)
    x = x0
    while x < x1:
        w = float(rng.uniform(90, 200))
        h = float(rng.uniform(120, 420))
        p.rect(x, base - h, x + w - 8, base, a + int(rng.integers(-4, 5)))
        for wy in np.arange(base - h + 22, base - 20, 34):
            for wx in np.arange(x + 14, x + w - 26, 30):
                if rng.random() < 0.16:
                    k = float(rng.uniform(0.35, 0.7))
                    c = tuple(int(v * k) for v in lit)
                    p.glow_rect(wx, wy, wx + 11, wy + 15, c)
        x += w


def moon(p, x, y):
    p.glow_disc(x, y, 34, (196, 204, 220), halo=0.35)


def stars(p, seed, n=40, y_max=420):
    rng = np.random.default_rng(seed)
    for _ in range(n):
        sx, sy = rng.uniform(-200, 2100), rng.uniform(-500, y_max)
        v = int(rng.uniform(50, 120))
        p.glow_disc(sx, sy, rng.uniform(1.2, 2.4), (v, v, int(v * 1.1)))


def tree(p, x, top=430, a=36, canopy=True, seed=1):
    p.poly([(x - 26, GROUND), (x - 12, top + 80), (x + 12, top + 80), (x + 30, GROUND)], a)
    rng = np.random.default_rng(seed)
    for _i in range(7):
        ang = -math.pi / 2 + rng.uniform(-1.1, 1.1)
        ln = rng.uniform(110, 230)
        sy = top + 80 + rng.uniform(0, 120)
        ex, ey = x + math.cos(ang) * ln, sy + math.sin(ang) * ln
        p.line([(x, sy), (ex, ey)], rng.uniform(7, 13), a)
        if not canopy:
            for _j in range(2):
                a2 = ang + rng.uniform(-0.7, 0.7)
                p.line([(ex, ey), (ex + math.cos(a2) * ln * 0.45, ey + math.sin(a2) * ln * 0.45)], 5, a)
    if canopy:
        for _i in range(9):
            cx = x + rng.uniform(-190, 190)
            cy = top + rng.uniform(-40, 130)
            p.ellipse(cx, cy, rng.uniform(90, 150), rng.uniform(70, 110), a - 4)


def lamp_post(p, x, top=400, a=46, col=(255, 196, 120)):
    p.line([(x, GROUND), (x, top + 20)], 14, a)
    p.line([(x, top + 20), (x + 46, top + 4)], 10, a)
    p.poly([(x + 22, top + 2), (x + 72, top + 2), (x + 62, top + 26), (x + 32, top + 26)], a + 6)
    p.glow_poly([(x + 34, top + 24), (x + 60, top + 24), (x + 56, top + 32), (x + 38, top + 32)], col, halo=0.55)


# ------------------------------------------------------------------ set definitions
def _park(p, light):
    if light in ("cold", "night"):
        moon(p, 1620, 150)
        stars(p, 11)
    tree(p, 400, seed=3)
    bench(p, 800, 1120)
    lamp_post(p, 1560)
    for i, x in enumerate(range(-200, 2200, 26)):
        h = 10 + (stable_seed("g", i) % 12)
        p.line([(x, GROUND + 2), (x + 4, GROUND - h)], 3, 30)


def _room(p, light):
    p.rect(-400, GROUND - 6, 2400, GROUND + 6, 40)
    window(p, 520, 300, 820, 620)
    p.glow_rect(530, 310, 810, 610, (18, 24, 40) if light != "warm" else (30, 24, 20))
    table(p, 1200, 1490, GROUND - 120)
    chair(p, 1080, face=1)
    chair(p, 1620, face=-1)
    p.arc_ring(1340, 360, 50, 8, 64)
    p.ellipse(1340, 360, 6, 6, 70)
    p.rect(1440, GROUND - 160, 1470, GROUND - 120, 52)
    p.poly([(1418, GROUND - 160), (1492, GROUND - 160), (1478, GROUND - 200), (1432, GROUND - 200)], 66)
    p.glow_poly(
        [(1424, GROUND - 162), (1486, GROUND - 162), (1478, GROUND - 168), (1432, GROUND - 168)], (255, 190, 120), halo=0.35
    )
    p.rect(160, 330, 260, 450, 46, r=2)
    p.rect(172, 342, 248, 438, 22)


def _bedroom(p, light):
    p.rect(-400, GROUND - 6, 2400, GROUND + 6, 40)
    bed(p, 260, 820, head_right=False)
    window(p, 1250, 300, 1550, 620)
    p.glow_rect(1260, 310, 1540, 610, (18, 24, 40) if light != "warm" else (30, 24, 20))
    p.rect(900, GROUND - 110, 1010, GROUND, 52, r=3)
    p.rect(940, GROUND - 150, 960, GROUND - 110, 54)
    p.poly([(918, GROUND - 150), (982, GROUND - 150), (970, GROUND - 190), (930, GROUND - 190)], 66)
    p.glow_poly([(924, GROUND - 152), (976, GROUND - 152), (970, GROUND - 158), (930, GROUND - 158)], (255, 190, 120), halo=0.3)


def _office(p, light):
    p.rect(-400, GROUND - 6, 2400, GROUND + 6, 40)
    window(p, 280, 250, 700, 600, panes=False, blinds=True)
    p.glow_rect(290, 260, 690, 590, (14, 18, 28))
    table(p, 1000, 1480, GROUND - 140)
    p.rect(1170, 560, 1390, 700, 54, r=6)
    p.glow_rect(1182, 572, 1378, 688, (60, 84, 110), halo=0.3)
    p.line([(1280, 700), (1280, GROUND - 140)], 14, 52)
    p.rect(1220, GROUND - 150, 1340, GROUND - 140, 52, r=2)
    p.rect(1130, GROUND - 156, 1160, GROUND - 141, 60, r=2)
    # office chair facing right at x=960
    p.rect(890, SEAT_Y, 990, SEAT_Y + 14, 58, r=4)
    p.rect(886, SEAT_Y - 150, 906, SEAT_Y + 4, 58, r=6)
    p.line([(940, SEAT_Y + 12), (940, GROUND - 20)], 12, 50)
    p.line([(890, GROUND - 14), (990, GROUND - 14)], 9, 50)
    p.rect(1640, 520, 1760, GROUND, 40, r=2)
    p.rect(1660, 470, 1740, 520, 48, r=8)


def _hospital(p, light):
    p.rect(-400, GROUND - 6, 2400, GROUND + 6, 44)
    window(p, 200, 270, 520, 600, panes=False, blinds=True)
    p.glow_rect(210, 280, 510, 590, (14, 18, 28))
    bed(p, 760, 1240, head_right=True, a=64)
    for wx in (790, 1210):
        p.ellipse(wx, GROUND - 7, 9, 9, 60)
    p.line([(1300, GROUND), (1300, 360)], 7, 60)
    p.line([(1270, GROUND), (1330, GROUND)], 7, 60)
    p.rect(1282, 360, 1318, 420, 70, r=10)
    p.line([(1300, 420), (1250, 520), (1225, SEAT_Y - 4)], 3, 58)
    p.line([(1420, GROUND), (1420, 560)], 9, 56)
    p.rect(1340, 410, 1530, 560, 52, r=8)
    p.glow_rect(1352, 422, 1518, 548, (10, 16, 18))
    chair(p, 620, face=1)


def _rooftop(p, light):
    moon(p, 300, 170)
    stars(p, 21, 60, 360)
    skyline(p, 1180, 2300, GROUND - 40, 5)
    skyline(p, -300, 760, GROUND - 40, 9)
    p.rect(1240, SEAT_Y, 2400, GROUND, 50)
    p.rect(1240, SEAT_Y - 8, 2400, SEAT_Y + 4, 60)
    p.rect(120, GROUND - 260, 330, GROUND, 40)
    p.rect(160, GROUND - 210, 250, GROUND, 24)
    p.glow_rect(160, GROUND - 210, 250, GROUND - 200, (90, 70, 50))
    p.line([(720, GROUND), (720, 360)], 6, 36)
    p.line([(690, 400), (750, 400)], 4, 36)


def _street(p, light):
    if light in ("cold", "night"):
        moon(p, 1700, 140)
    skyline(p, -300, 2300, GROUND - 74, 7, a=24)
    p.rect(-400, GROUND - 74, 2400, GROUND - 60, 22)
    p.rect(-400, GROUND - 4, 2400, GROUND + 8, 44)
    lamp_post(p, 470)
    lamp_post(p, 1430)
    p.rect(1760, GROUND - 60, 1790, GROUND, 52, r=6)
    p.rect(1754, GROUND - 66, 1796, GROUND - 56, 56, r=4)


def _grave(p, light):
    if light in ("cold", "night", "memory"):
        moon(p, 1640, 160)
        stars(p, 31, 50, 380)
    tree(p, 360, top=380, canopy=False, seed=8)
    for gx, gh in ((620, 70), (780, 58), (1560, 66), (1740, 54)):
        p.rect(gx - 30, GROUND - 24 - gh, gx + 30, GROUND - 24, 24, r=20)
    p.rect(1090, 700, 1210, GROUND, 62, r=48)
    p.line([(1112, 760), (1188, 760)], 4, 40)
    p.line([(1120, 784), (1180, 784)], 4, 40)
    p.ellipse(1150, GROUND + 4, 150, 16, 40)


def _house(p, light):
    if light in ("cold", "night"):
        moon(p, 260, 150)
        stars(p, 41, 40, 300)
    p.poly([(660, 420), (1100, 240), (1540, 420)], 40)
    p.rect(700, 420, 1500, GROUND, 34)
    p.rect(1050, 610, 1190, GROUND, 50)  # door frame
    p.rect(1060, 620, 1180, GROUND, 12)  # doorway (dark)
    window(p, 790, 520, 960, 680, a=46)
    p.glow_rect(800, 530, 950, 670, (120, 84, 46), halo=0.25)
    window(p, 1280, 520, 1430, 680, a=46)
    p.glow_rect(1290, 530, 1420, 670, (70, 52, 32))
    p.rect(1100, 576, 1140, 592, 60, r=4)
    p.glow_rect(1106, 592, 1134, 600, (255, 196, 120), halo=0.5)
    p.rect(1020, GROUND - 10, 1220, GROUND, 46)


def _cafe(p, light):
    p.rect(-400, GROUND - 6, 2400, GROUND + 6, 42)
    window(p, 200, 260, 700, 640, panes=False)
    rng = np.random.default_rng(4)
    for _ in range(9):
        p.glow_disc(rng.uniform(230, 670), rng.uniform(300, 600), rng.uniform(8, 18), (110, 80, 46), halo=0.12)
    table(p, 880, 1040, GROUND - 120, round_=True)
    chair(p, 820, face=1)
    chair(p, 1100, face=-1)
    p.line([(960, -200), (960, 450)], 3, 44)
    p.poly([(910, 490), (1010, 490), (985, 450), (935, 450)], 60)
    p.glow_poly([(916, 488), (1004, 488), (998, 496), (922, 496)], (255, 196, 120), halo=0.5)
    p.rect(1560, GROUND - 170, 2400, GROUND, 40)
    p.rect(1540, GROUND - 180, 2400, GROUND - 166, 52)


def _station(p, light):
    p.rect(-400, GROUND - 330, 2400, GROUND - 318, 26)
    p.rect(-400, GROUND - 30, 2400, GROUND + 8, 46)
    p.rect(-400, GROUND - 34, 2400, GROUND - 28, 64)
    for px in (300, 1620):
        p.rect(px - 22, 40, px + 22, GROUND - 30, 44)
    p.rect(820, 230, 1100, 300, 46, r=6)
    p.glow_rect(834, 244, 1086, 286, (90, 70, 40))
    p.arc_ring(1400, 260, 38, 7, 60)
    bench(p, 500, 760, a=56)


# ------------------------------------------------------------------ v1.2 sets (motivational stories)
def _track(p, light):
    stars(p, 61, 30, 200)
    # stands: three dark tiers with a crowd texture
    rng = np.random.default_rng(12)
    for i, (y0, y1) in enumerate(((430, 520), (520, 610), (610, 700))):
        p.rect(-400, y0, 2400, y1, 26 + 4 * i)
        for _ in range(70):
            hx = rng.uniform(-300, 2300)
            p.ellipse(hx, y0 + 26, 13, 15, 34 + 4 * i)
    p.rect(-400, 700, 2400, 760, 30)
    p.rect(-400, 760, 2400, 772, 52)  # rail
    for px_ in range(-300, 2400, 160):
        p.line([(px_, 772), (px_, GROUND - 40)], 5, 44)
    # floodlights
    for fx in (160, 1760):
        p.line([(fx, 700), (fx, 120)], 16, 40)
        p.rect(fx - 90, 80, fx + 90, 130, 46, r=6)
        for k in range(4):
            p.glow_disc(fx - 66 + 44 * k, 104, 13, (255, 246, 220), halo=0.45)
    # running track: lane lines on the floor
    p.rect(-400, GROUND - 6, 2400, GROUND + 60, 34)
    for ly in (GROUND - 2, GROUND + 18, GROUND + 38):
        p.rect(-400, ly, 2400, ly + 3, 70)
    p.rect(1496, GROUND - 6, 1504, GROUND + 60, 90)  # finish line
    bench(p, 180, 440, back=True, a=72)


def _road(p, light):
    if light in ("cold", "night"):
        moon(p, 1560, 150)
        stars(p, 71, 50, 380)
    # far hills and a distant town
    p.poly([(-400, 640), (200, 560), (700, 610), (1200, 540), (1800, 600), (2400, 560), (2400, 760), (-400, 760)], 22)
    rng = np.random.default_rng(5)
    for _ in range(26):
        p.glow_disc(rng.uniform(-200, 2200), rng.uniform(610, 700), rng.uniform(1.5, 3.2), (150, 120, 80))
    p.rect(-400, 760, 2400, GROUND - 74, 18)
    # guard rail
    p.rect(-400, GROUND - 150, 2400, GROUND - 138, 48)
    for px_ in range(-300, 2400, 220):
        p.rect(px_, GROUND - 150, px_ + 12, GROUND - 74, 44)
    # road with dashed centre line
    p.rect(-400, GROUND - 74, 2400, GROUND + 8, 30)
    for dx in range(-380, 2400, 200):
        p.rect(dx, GROUND - 38, dx + 110, GROUND - 32, 74)
    lamp_post(p, 360, top=380)
    lamp_post(p, 1520, top=380)


def _classroom(p, light):
    p.rect(-400, GROUND - 6, 2400, GROUND + 6, 42)
    p.rect(620, 260, 1300, 560, 34, r=4)  # board
    p.rect(632, 272, 1288, 548, 20, r=2)
    p.line([(700, 330), (860, 330)], 4, 60)
    p.line([(700, 380), (980, 380)], 4, 56)
    p.rect(640, 560, 1280, 572, 50)
    window(p, 120, 280, 420, 600)
    p.glow_rect(130, 290, 410, 590, (30, 28, 22) if light in ("warm", "neutral") else (16, 20, 34))
    for dx in (700, 1220):  # student desks with chairs
        table(p, dx + 40, dx + 210, GROUND - 120, a=54)
        chair(p, dx, face=1)
    p.rect(1560, GROUND - 150, 1820, GROUND - 136, 56, r=3)  # teacher desk
    p.rect(1570, GROUND - 136, 1810, GROUND, 44)
    p.arc_ring(1500, 240, 38, 7, 60)


def _mountain(p, light):
    stars(p, 81, 70, 300)
    p.poly(
        [
            (-400, 700),
            (100, 380),
            (420, 560),
            (760, 300),
            (1100, 520),
            (1500, 260),
            (1900, 520),
            (2400, 420),
            (2400, 900),
            (-400, 900),
        ],
        16,
    )
    p.poly([(-400, 820), (300, 640), (700, 760), (1250, 620), (1800, 760), (2400, 660), (2400, 900), (-400, 900)], 24)
    # summit rock the actors stand on
    p.poly([(380, GROUND + 60), (560, GROUND - 4), (1360, GROUND - 6), (1540, GROUND + 60)], 40)
    p.line([(1300, GROUND - 6), (1300, GROUND - 200)], 6, 60)  # flag pole
    p.poly([(1300, GROUND - 200), (1380, GROUND - 180), (1300, GROUND - 160)], 70)


def _kitchen(p, light):
    p.rect(-400, GROUND - 6, 2400, GROUND + 6, 44)
    # counter and cabinets on the left
    p.rect(-200, GROUND - 170, 600, GROUND, 40)
    p.rect(-220, GROUND - 182, 620, GROUND - 166, 54)
    for cx in (-120, 120, 360):
        p.rect(cx, 240, cx + 200, 420, 40, r=4)
        p.ellipse(cx + 180, 330, 5, 5, 62)
    window(p, 160, 470, 420, 640, a=48)
    p.glow_rect(170, 480, 410, 630, (36, 28, 18) if light == "warm" else (16, 20, 32))
    # fridge on the right with notes stuck on the door
    p.rect(1540, 360, 1760, GROUND, 52, r=10)
    p.line([(1544, 560), (1756, 560)], 4, 40)
    rng = np.random.default_rng(3)
    for _ in range(9):
        nx, ny = rng.uniform(1560, 1720), rng.uniform(380, 540)
        p.rect(nx, ny, nx + 26, ny + 30, 74, r=1)
    # table, two chairs, hanging lamp
    table(p, 880, 1040, GROUND - 120, round_=True)
    chair(p, 820, face=1)
    chair(p, 1100, face=-1)
    p.line([(960, -200), (960, 430)], 3, 44)
    p.poly([(910, 470), (1010, 470), (985, 430), (935, 430)], 60)
    p.glow_poly([(916, 468), (1004, 468), (998, 476), (922, 476)], (255, 196, 120), halo=0.5)
    p.arc_ring(1300, 330, 40, 7, 60)


def _bridge(p, light):
    moon(p, 300, 160)
    stars(p, 91, 50, 320)
    skyline(p, -300, 2300, 600, 13, a=22)
    # river with light reflections
    p.rect(-400, 600, 2400, GROUND - 150, 12)
    rng = np.random.default_rng(9)
    for _ in range(40):
        rx, ry = rng.uniform(-300, 2300), rng.uniform(620, GROUND - 170)
        p.glow_rect(rx, ry, rx + rng.uniform(20, 70), ry + 3, (60, 52, 36))
    # railing and deck
    p.rect(-400, GROUND - 150, 2400, GROUND - 138, 56)
    p.rect(-400, GROUND - 96, 2400, GROUND - 88, 50)
    for px_ in range(-380, 2400, 60):
        p.line([(px_, GROUND - 140), (px_, GROUND - 6)], 5, 46)
    p.rect(-400, GROUND - 6, 2400, GROUND + 8, 42)
    lamp_post(p, 420, top=360, col=(255, 210, 150))
    lamp_post(p, 1500, top=360, col=(255, 210, 150))


def _void(p, light):
    pass


def _A(**kw):
    out = {}
    for k, v in kw.items():
        out[k] = v if isinstance(v, dict) else {"x": v}
    return out


_EDGE = dict(offscreen_left=-180, offscreen_right=2100, left=320, center=960, right=1600)

SETS: dict[str, SetDef] = {
    "park": SetDef(
        "park",
        _A(
            **_EDGE,
            bench_left={"x": 880, "seat": True},
            bench_center={"x": 960, "seat": True},
            bench_right={"x": 1040, "seat": True},
            tree=560,
            lamp=1500,
        ),
        [(960, 900, 520, 1.0), (430, 910, 420, 0.7), (1560, 420, 520, 0.9)],
        True,
        "grass",
        "park",
        surfaces={"bench": SEAT_Y, "ground": GROUND},
        draw=_park,
    ),
    "room": SetDef(
        "room",
        _A(
            **_EDGE,
            chair_left={"x": 1080, "seat": True, "face": 1},
            chair_right={"x": 1620, "seat": True, "face": -1},
            table=1345,
            window=670,
        ),
        [(1450, 700, 520, 0.9), (700, 900, 480, 0.7), (1150, 920, 480, 0.6)],
        False,
        "wood",
        "room",
        surfaces={"table": GROUND - 120, "ground": GROUND},
        windows=[(530, 310, 810, 610)],
        features={"clock": (1340, 360, 50)},
        draw=_room,
    ),
    "bedroom": SetDef(
        "bedroom",
        _A(
            **_EDGE,
            bed={"x": 560, "floor": SEAT_Y + 4, "face": 1},
            bed_edge={"x": 760, "seat": True, "face": 1},
            nightstand=955,
            window=1400,
        ),
        [(955, 700, 480, 0.85), (560, 910, 460, 0.6), (1400, 900, 460, 0.6)],
        False,
        "wood",
        "room",
        surfaces={"nightstand": GROUND - 110, "bed": SEAT_Y, "ground": GROUND},
        windows=[(1260, 310, 1540, 610)],
        draw=_bedroom,
    ),
    "office": SetDef(
        "office",
        _A(**_EDGE, desk_chair={"x": 960, "seat": True, "face": 1}, desk=1240, window=490, cooler=1580),
        [(1280, 640, 420, 0.7), (900, 910, 480, 0.8), (1600, 910, 420, 0.5)],
        False,
        "tile",
        "office",
        surfaces={"desk": GROUND - 140, "ground": GROUND},
        windows=[(290, 260, 690, 590)],
        draw=_office,
    ),
    "hospital": SetDef(
        "hospital",
        _A(
            **_EDGE,
            bed={"x": 980, "floor": SEAT_Y + 4, "face": -1},
            visitor_chair={"x": 620, "seat": True, "face": 1},
            bedside=700,
            monitor=1440,
        ),
        [(1000, 300, 640, 0.75), (700, 910, 460, 0.6), (1300, 910, 460, 0.55)],
        False,
        "tile",
        "hospital",
        surfaces={"bed": SEAT_Y, "ground": GROUND},
        windows=[(210, 280, 510, 590)],
        features={"monitor": (1352, 422, 1518, 548)},
        draw=_hospital,
    ),
    "rooftop": SetDef(
        "rooftop",
        _A(
            **_EDGE,
            ledge={"x": 1460, "seat": True, "face": 1},
            ledge_left={"x": 1320, "seat": True, "face": 1},
            roof_door=205,
            antenna=720,
        ),
        [(960, 910, 520, 0.8), (1460, 900, 420, 0.6), (205, 900, 380, 0.5)],
        True,
        "concrete",
        "rooftop",
        surfaces={"ledge": SEAT_Y, "ground": GROUND},
        draw=_rooftop,
    ),
    "street": SetDef(
        "street",
        _A(**_EDGE, lamp_left=540, lamp_right=1500, hydrant=1775),
        [(530, 410, 520, 0.95), (1490, 410, 520, 0.95), (960, 910, 420, 0.45)],
        True,
        "concrete",
        "street",
        surfaces={"ground": GROUND},
        features={"road": GROUND - 66},
        draw=_street,
    ),
    "grave": SetDef(
        "grave",
        _A(**_EDGE, grave=1150, kneel_spot=1030, tree=470),
        [(1150, 910, 460, 0.95), (520, 910, 420, 0.55)],
        True,
        "grass",
        "grave",
        surfaces={"grave": GROUND, "ground": GROUND},
        draw=_grave,
    ),
    "house": SetDef(
        "house",
        _A(**_EDGE, door=1120, porch_left=960, porch_right=1290, window=875),
        [(1120, 600, 460, 0.95), (875, 900, 420, 0.5)],
        True,
        "concrete",
        "house",
        surfaces={"ground": GROUND},
        features={"door": (1060, 620, 1180, GROUND)},
        draw=_house,
    ),
    "cafe": SetDef(
        "cafe",
        _A(
            **_EDGE,
            chair_left={"x": 820, "seat": True, "face": 1},
            chair_right={"x": 1100, "seat": True, "face": -1},
            table=960,
            counter=1660,
            window=450,
        ),
        [(960, 520, 540, 1.0), (450, 900, 420, 0.5), (1650, 900, 420, 0.45)],
        False,
        "wood",
        "cafe",
        surfaces={"table": GROUND - 120, "counter": GROUND - 170, "ground": GROUND},
        windows=[(200, 260, 700, 640)],
        draw=_cafe,
    ),
    "station": SetDef(
        "station",
        _A(**_EDGE, bench_left={"x": 580, "seat": True}, bench_right={"x": 690, "seat": True}, platform_edge=1150, pillar=1620),
        [(630, 910, 460, 0.8), (1150, 910, 460, 0.75), (960, 260, 420, 0.5)],
        False,
        "concrete",
        "station",
        surfaces={"bench": SEAT_Y, "ground": GROUND},
        features={"track": (GROUND - 318, GROUND - 40)},
        draw=_station,
    ),
    "track": SetDef(
        "track",
        _A(**_EDGE, start=520, finish=1500, rail=960, bench={"x": 310, "seat": True}),
        [(160, 140, 900, 0.9), (1760, 140, 900, 0.9), (960, 910, 520, 0.6)],
        True,
        "concrete",
        "track",
        surfaces={"bench": SEAT_Y, "ground": GROUND},
        draw=_track,
    ),
    "road": SetDef(
        "road",
        _A(**_EDGE, roadside_left=520, roadside_right=1420, rail=960),
        [(400, 400, 560, 0.95), (1560, 400, 560, 0.95), (960, 910, 420, 0.4)],
        True,
        "concrete",
        "road",
        surfaces={"ground": GROUND},
        features={"road": GROUND - 30},
        draw=_road,
    ),
    "classroom": SetDef(
        "classroom",
        _A(
            **_EDGE,
            desk_left={"x": 700, "seat": True, "face": 1},
            desk_right={"x": 1220, "seat": True, "face": 1},
            teacher_desk=1690,
            board=960,
            window=270,
        ),
        [(960, 420, 620, 0.9), (270, 900, 460, 0.6), (1690, 900, 420, 0.6)],
        False,
        "tile",
        "classroom",
        surfaces={"desk": GROUND - 120, "ground": GROUND},
        windows=[(130, 290, 410, 590)],
        draw=_classroom,
    ),
    "mountain": SetDef(
        "mountain",
        _A(**_EDGE, summit=960, edge_left=640, edge_right=1260),
        [(960, 300, 900, 0.7), (960, 910, 520, 0.7)],
        True,
        "gravel",
        "mountain",
        surfaces={"ground": GROUND},
        draw=_mountain,
    ),
    "kitchen": SetDef(
        "kitchen",
        _A(
            **_EDGE,
            chair_left={"x": 820, "seat": True, "face": 1},
            chair_right={"x": 1100, "seat": True, "face": -1},
            table=960,
            fridge=1650,
            counter=300,
            window=290,
        ),
        [(960, 520, 560, 1.0), (300, 900, 440, 0.55), (1650, 900, 420, 0.5)],
        False,
        "tile",
        "kitchen",
        surfaces={"table": GROUND - 120, "counter": GROUND - 170, "ground": GROUND},
        windows=[(170, 480, 410, 630)],
        features={"clock": (1300, 330, 40)},
        draw=_kitchen,
    ),
    "bridge": SetDef(
        "bridge",
        _A(**_EDGE, rail_left=640, rail_center=960, rail_right=1280),
        [(450, 380, 560, 0.9), (1530, 380, 560, 0.9), (960, 910, 420, 0.4)],
        True,
        "concrete",
        "bridge",
        surfaces={"ground": GROUND},
        draw=_bridge,
    ),
    "void": SetDef(
        "void", _A(**_EDGE), [(960, 910, 560, 1.0)], False, "concrete", "void", surfaces={"ground": GROUND}, draw=_void
    ),
}

SET_NAMES = sorted(SETS)
LIGHT_NAMES = sorted(LIGHTS)


def anchor_x(setname, value):
    if isinstance(value, (int, float)):
        return float(value)
    return float(SETS[setname].anchors[value]["x"])


# ------------------------------------------------------------------ pre-render
def _light_field(sd, light, region, size, q=4):
    """Low-res light map (RGB multipliers, 1.0 = albedo as drawn) and additive glow."""
    x0, y0, x1, y1 = region
    w, h = max(8, size[0] // q), max(8, size[1] // q)
    xs = np.linspace(x0, x1, w, dtype=np.float32)
    ys = np.linspace(y0, y1, h, dtype=np.float32)
    X, Y = np.meshgrid(xs, ys)
    key, amb, _, _ = LIGHTS[light]
    kc = np.array(key, np.float32) / 255.0
    L = np.full((h, w, 3), amb, np.float32)
    add = np.zeros((h, w, 3), np.float32)
    for lx, ly, rad, inten in sd.lights:
        d2 = ((X - lx) ** 2 + ((Y - ly) * 1.15) ** 2) / (rad * rad)
        f = np.exp(-d2 * 2.2) * inten
        L += f[..., None] * kc * 3.2
        if ly > GROUND - 40:
            # floor pool + soft upward beam (spotlight from below)
            pool = np.exp(-(((X - lx) / (rad * 0.75)) ** 2 + ((Y - GROUND - 8) / 34.0) ** 2)) * inten
            beam_w = rad * 0.32 * (1 + np.clip((GROUND - Y) / 900.0, 0, 1) * 0.9)
            beam = np.exp(-(((X - lx) / beam_w) ** 2)) * np.clip(1 - (GROUND - Y) / 760.0, 0, 1) * (Y < GROUND) * inten
            add += (pool * 0.16 + beam * 0.045)[..., None] * kc
        else:
            add += (np.exp(-d2 * 6.0) * inten * 0.05)[..., None] * kc
    return L, add


def _base_bg(sd, light, region, size, q=4):
    x0, y0, x1, y1 = region
    w, h = max(8, size[0] // q), max(8, size[1] // q)
    ys = np.linspace(y0, y1, h, dtype=np.float32)
    _, _, top, hor = LIGHTS[light]
    top, hor = np.array(top, np.float32), np.array(hor, np.float32)
    bg = np.array(BG, np.float32)
    out = np.zeros((h, w, 3), np.float32)
    if sd.exterior:
        u = np.clip((ys - (GROUND - 760)) / 760.0, 0, 1)[:, None]
        sky = top + (hor - top) * (u**1.6)
        out[:] = sky[:, None, :] * np.ones((1, w, 1), np.float32) if sky.ndim == 2 else sky
    else:
        wall = bg * 1.35 + (hor - top) * 0.25
        out[:] = wall
    floor_rows = ys >= GROUND
    fl = bg * 1.15
    grad = np.clip((ys[floor_rows] - GROUND) / 300.0, 0, 1)[:, None]
    out[floor_rows] = (fl * (1 - 0.35 * grad))[:, None, :]
    return out


def prerender(setname, light, orientation, r):
    """Full-detail static background for a set at pixel scale r (pixels per world px)."""
    return _prerender_cached(setname, light, orientation, round(r, 4))


@lru_cache(maxsize=4)
def _prerender_cached(setname, light, orientation, r):
    sd = SETS[setname]
    region = REGIONS[orientation]
    p = Painter(region, r)
    sd.draw(p, light)
    cov = p.cov.reduce(p.ss)
    alb = p.alb.reduce(p.ss)
    W, H = p.size
    L, add = _light_field(sd, light, region, (W, H))
    base = _base_bg(sd, light, region, (W, H))

    def up(a):
        return np.stack(
            [np.asarray(Image.fromarray(np.ascontiguousarray(a[..., c]), "F").resize((W, H), Image.BILINEAR)) for c in range(3)],
            axis=-1,
        )

    Lf = up(L)
    addf = up(add)
    basef = up(base)
    if not sd.exterior:
        basef = basef * (0.55 + 0.45 * Lf)
    covf = np.asarray(cov, np.float32)[..., None] / 255.0
    albf = np.asarray(alb, np.float32)[..., None] / np.maximum(covf * 255.0, 1.0) * 255.0
    lit = albf * Lf
    img = basef * (1 - covf) + lit * covf + addf * 255.0
    # emissive layer with halos
    emis = np.asarray(p.emis, np.float32)
    if p.halos:
        hal = Image.new("RGB", (W, H), (0, 0, 0))
        hd = ImageDraw.Draw(hal)
        for cx, cy, rad, col, k in p.halos:
            a0, a1 = p.P(cx - rad, cy - rad, 1), p.P(cx + rad, cy + rad, 1)
            hd.ellipse((a0[0], a0[1], a1[0], a1[1]), fill=tuple(int(c * k) for c in col))
        hal = hal.filter(ImageFilter.GaussianBlur(max(2.0, 40 * r)))
        emis = emis + np.asarray(hal, np.float32)
    img = img + emis
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


# ------------------------------------------------------------------ dynamic features
def ecg_value(ph):
    """One heartbeat waveform on phase 0..1 (R peak at 0.3)."""
    p = 0.12 * math.exp(-(((ph - 0.12) / 0.03) ** 2))
    p -= 0.15 * math.exp(-(((ph - 0.27) / 0.012) ** 2))
    p += 1.0 * math.exp(-(((ph - 0.3) / 0.012) ** 2))
    p -= 0.25 * math.exp(-(((ph - 0.33) / 0.012) ** 2))
    p += 0.22 * math.exp(-(((ph - 0.55) / 0.05) ** 2))
    return p
