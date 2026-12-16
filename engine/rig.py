"""Stickman skeleton, pose library and procedural motion (walk, breathing, oscillations).

Angle conventions (character facing right, screen y points down):
  * torso `t`: lean from vertical, positive = forward.
  * head `h`: extra head tilt on top of the torso, positive = chin down / forward.
  * limbs are (upper, lower) ABSOLUTE angles measured from straight down,
    positive = forward. 90 = horizontal forward, 180 = straight up.
  * `rot`: whole-body rotation around the hip (90 = lying on the back, head behind the facing direction).
Facing left mirrors x.
"""

from __future__ import annotations

import math

from .common import GROUND, clamp, ease_io, lerp

HEAD_R = 27.0
NECK = 10.0
TORSO = 116.0
SH_DROP = 14.0
UA = 66.0
FA = 62.0
TH = 84.0
SH = 84.0
LW = 14.0

ANGLE_KEYS = ("t", "h", "aFu", "aFl", "aBu", "aBl", "lFu", "lFl", "lBu", "lBl", "rot")


def _ik(tx, ty, bend=1):
    """Two-bone IK for an arm from the shoulder (0,0) to target (tx,ty).
    bend=+1 puts the elbow below/out, -1 the other side. Returns (upper, lower) angles."""
    d = math.hypot(tx, ty)
    d = clamp(d, abs(UA - FA) + 1, UA + FA - 0.5)
    phi = math.atan2(tx, ty)
    c = clamp((UA * UA + d * d - FA * FA) / (2 * UA * d), -1, 1)
    a = phi + bend * math.acos(c)
    ex, ey = UA * math.sin(a), UA * math.cos(a)
    b = math.atan2(tx - ex, ty - ey)
    return math.degrees(a), math.degrees(b)


def _geom(t, h):
    """Shoulder, neck, head centre relative to the hip for torso/head angles (facing right)."""
    tr, hr = math.radians(t), math.radians(t + h)
    up = (math.sin(tr), -math.cos(tr))
    S = ((TORSO - SH_DROP) * up[0], (TORSO - SH_DROP) * up[1])
    N = (TORSO * up[0], TORSO * up[1])
    Hc = (N[0] + (NECK + HEAD_R) * math.sin(hr), N[1] - (NECK + HEAD_R) * math.cos(hr))
    fwd_h = (math.cos(hr), math.sin(hr))
    return S, N, Hc, fwd_h, up


def _leg_points(lu, ll):
    k = (TH * math.sin(math.radians(lu)), TH * math.cos(math.radians(lu)))
    f = (k[0] + SH * math.sin(math.radians(ll)), k[1] + SH * math.cos(math.radians(ll)))
    return k, f


def _target(name, t, h, lF, dx=0.0, dy=0.0):
    """Hand target (relative to shoulder) for a named body landmark."""
    S, N, Hc, fwd, up = _geom(t, h)
    if name == "face":
        p = (Hc[0] + fwd[0] * HEAD_R * 0.75, Hc[1] + fwd[1] * HEAD_R * 0.75 + 6)
    elif name == "ear":
        p = (Hc[0] + fwd[0] * HEAD_R * 0.25, Hc[1] + fwd[1] * HEAD_R * 0.25 + 4)
    elif name == "head_top":
        p = (Hc[0] + up[0] * HEAD_R * 0.6 + fwd[0] * 10, Hc[1] + up[1] * HEAD_R * 0.6 + fwd[1] * 10)
    elif name == "chest":
        p = (S[0] - up[0] * 34 + 16, S[1] - up[1] * 34)
    elif name == "lap":
        k, _ = _leg_points(*lF)
        p = (k[0] * 0.62, k[1] * 0.62 - 10)
    elif name == "knee":
        k, _ = _leg_points(*lF)
        p = (k[0] + 2, k[1] - 12)
    elif name == "forward":
        p = (S[0] + 58, S[1] + 26)
    else:
        raise KeyError(name)
    return p[0] - S[0] + dx, p[1] - S[1] + dy


def _pose(t=0, h=0, aF=(12, 5), aB=(-12, -5), lF=(8, 3), lB=(-8, -3), rot=0, osc=None, tags=()):
    def arm(spec):
        if isinstance(spec, tuple) and spec and isinstance(spec[0], str):
            name, dx, dy, bend = (list(spec) + [0, 0, 1])[:4]
            return _ik(*_target(name, t, h, lF, dx, dy), bend=bend)
        return spec

    fu, fl = arm(aF)
    bu, bl = arm(aB)
    return {
        "t": t,
        "h": h,
        "aFu": fu,
        "aFl": fl,
        "aBu": bu,
        "aBl": bl,
        "lFu": lF[0],
        "lFl": lF[1],
        "lBu": lB[0],
        "lBl": lB[1],
        "rot": rot,
        "osc": osc,
        "tags": set(tags),
    }


SIT_L = ((88, 3), (82, -1))
FLOOR_L = ((124, 14), (116, 8))
KNEEL_L = ((2, -88), (-2, -92))

POSES = {
    # standing
    "stand": _pose(),
    "sad": _pose(t=10, h=26, aF=(5, 2), aB=(-3, -1), lF=(5, 2), lB=(-5, -2)),
    "look_up": _pose(t=-5, h=-24, aF=(10, 4), aB=(-10, -4)),
    "hold_chest": _pose(t=6, h=14, aF=("chest", 0, 0, 1), aB=(-8, -3)),
    "cry": _pose(t=16, h=30, aF=("face", 0, 2, 1), aB=("face", -4, 10, 1), lF=(4, 1), lB=(-4, -1), osc="sob", tags=("cry",)),
    "head_hands": _pose(
        t=18, h=34, aF=("head_top", 6, 0, -1), aB=("head_top", -8, 4, -1), lF=(5, 2), lB=(-5, -2), osc="sob", tags=("cry",)
    ),
    "phone": _pose(t=2, h=6, aF=("ear", 0, 0, -1), aB=(-10, -4)),
    "read": _pose(t=6, h=22, aF=("forward", -6, 6, 1), aB=("forward", -14, 12, 1)),
    "reach": _pose(t=8, h=-4, aF=(88, 90), aB=(-14, -6), lF=(12, 4), lB=(-14, -6)),
    "reach_up": _pose(t=-4, h=-20, aF=(165, 175), aB=(-10, -4)),
    "wave": _pose(aF=(140, 172), aB=(-10, -4), osc="wave"),
    "point": _pose(t=4, aF=(86, 86), aB=(-10, -4)),
    "hold_out": _pose(t=6, h=8, aF=(62, 76), aB=(-10, -4)),
    "hug": _pose(t=8, h=10, aF=(70, 118), aB=(62, 112), lF=(6, 2), lB=(-8, -3), tags=("hug",)),
    "hold_hand": _pose(t=2, h=4, aF=(26, 10), aB=(-10, -4)),
    "arms_crossed": _pose(t=-2, h=-2, aF=("chest", 6, 4, 1), aB=("chest", 0, 10, 1)),
    "celebrate": _pose(t=-4, h=-18, aF=(160, 172), aB=(-160, -172)),
    "shrug": _pose(h=6, aF=(28, 118), aB=(-28, -118)),
    "hunch": _pose(t=18, h=8, aF=(14, 8), aB=(4, 2), lF=(8, 4), lB=(-6, -2)),
    "knock": _pose(t=6, aF=(52, 150), aB=(-10, -4), osc="knock"),
    "angry": _pose(t=8, h=-6, aF=(30, 10), aB=(-30, -10), lF=(14, 6), lB=(-14, -6), osc="tremble"),
    # sitting on a seat (chair, bench, bed edge, ledge)
    "sit": _pose(t=4, h=4, aF=("lap", 0, 0, 1), aB=("lap", -6, 4, 1), lF=SIT_L[0], lB=SIT_L[1], tags=("sit",)),
    "sit_sad": _pose(t=24, h=26, aF=("knee", -8, -6, 1), aB=("knee", -16, 0, 1), lF=SIT_L[0], lB=SIT_L[1], tags=("sit",)),
    "sit_cry": _pose(
        t=30, h=30, aF=("face", 0, 2, 1), aB=("face", -4, 10, 1), lF=SIT_L[0], lB=SIT_L[1], osc="sob", tags=("sit", "cry")
    ),
    "sit_head_hands": _pose(
        t=34,
        h=38,
        aF=("head_top", 4, 0, -1),
        aB=("head_top", -8, 4, -1),
        lF=SIT_L[0],
        lB=SIT_L[1],
        osc="sob",
        tags=("sit", "cry"),
    ),
    "sit_phone": _pose(t=6, h=8, aF=("ear", 0, 0, -1), aB=("lap", -6, 4, 1), lF=SIT_L[0], lB=SIT_L[1], tags=("sit",)),
    "sit_read": _pose(t=10, h=24, aF=("forward", -8, 10, 1), aB=("forward", -16, 16, 1), lF=SIT_L[0], lB=SIT_L[1], tags=("sit",)),
    "sit_type": _pose(t=8, h=12, aF=(40, 92), aB=(34, 88), lF=SIT_L[0], lB=SIT_L[1], osc="type", tags=("sit", "type")),
    "sit_look_up": _pose(t=-4, h=-22, aF=("lap", 0, 0, 1), aB=("lap", -6, 4, 1), lF=SIT_L[0], lB=SIT_L[1], tags=("sit",)),
    # floor
    "sit_floor": _pose(t=12, h=14, aF=("knee", 0, 0, 1), aB=("knee", -8, 6, 1), lF=FLOOR_L[0], lB=FLOOR_L[1], tags=("floor",)),
    "sit_floor_sad": _pose(
        t=34, h=42, aF=("knee", -4, -2, 1), aB=("knee", -10, 4, 1), lF=FLOOR_L[0], lB=FLOOR_L[1], osc="sob", tags=("floor", "cry")
    ),
    "kneel": _pose(t=6, h=16, aF=(6, 2), aB=(-6, -2), lF=KNEEL_L[0], lB=KNEEL_L[1], tags=("kneel",)),
    "kneel_cry": _pose(
        t=30, h=30, aF=("face", 0, 2, 1), aB=("face", -4, 10, 1), lF=KNEEL_L[0], lB=KNEEL_L[1], osc="sob", tags=("kneel", "cry")
    ),
    "kneel_reach": _pose(t=12, h=-6, aF=(80, 84), aB=(-6, -2), lF=KNEEL_L[0], lB=KNEEL_L[1], tags=("kneel",)),
    "kneel_pray": _pose(
        t=6, h=22, aF=("chest", 10, -6, 1), aB=("chest", 6, -4, 1), lF=KNEEL_L[0], lB=KNEEL_L[1], tags=("kneel",)
    ),
    "kneel_one": _pose(t=0, h=-8, aF=(70, 84), aB=(-8, -3), lF=(90, 2), lB=(4, -88), tags=("kneel",)),
    # lying (on the floor, a bed...)
    "lie": _pose(t=0, h=0, aF=(6, 3), aB=(-6, -3), lF=(3, 1), lB=(-3, -1), rot=90, tags=("lie",)),
    "lie_curl": _pose(
        t=0, h=6, aF=("face", 0, 2, 1), aB=("face", -4, 10, 1), lF=(70, -70), lB=(60, -78), rot=90, osc="sob", tags=("lie", "cry")
    ),
}

POSE_NAMES = sorted(POSES)

# walk styles: speed (world px/s), stride amplitude (deg), torso lean (deg)
GAITS = {
    "slow": (125.0, 17.0, 6.0),
    "normal": (205.0, 24.0, 4.0),
    "fast": (320.0, 30.0, 7.0),
    "run": (560.0, 40.0, 14.0),
}


def step_len(amp_deg):
    return 2 * (TH + SH) * math.sin(math.radians(amp_deg)) * 0.82


def lerp_pose(p, q, u):
    out = {k: lerp(p[k], q[k], u) for k in ANGLE_KEYS}
    out["osc"] = q["osc"] if u >= 0.5 else p["osc"]
    out["tags"] = q["tags"] if u >= 0.5 else p["tags"]
    return out


def gait_legs(phase, amp, run=False):
    """Leg/arm angles for a walk/run cycle at `phase` (radians)."""
    s, c = math.sin(phase), math.cos(phase)
    bend = 55.0 if run else 38.0
    lFu, lBu = amp * s, -amp * s
    lFl = lFu - bend * max(0.0, c)
    lBl = lBu - bend * max(0.0, -c)
    arm = amp * (0.95 if run else 0.8)
    fore = 70.0 if run else 14.0
    return {
        "lFu": lFu,
        "lFl": lFl,
        "lBu": lBu,
        "lBl": lBl,
        "aFu": -arm * s,
        "aFl": -arm * s + fore,
        "aBu": arm * s,
        "aBl": arm * s + fore,
    }


def skeleton(pose, facing=1.0, scale=1.0, rot_extra=0.0):
    """Joint positions relative to the hip (unscaled world px * scale), facing applied."""
    t, h = pose["t"], pose["h"]
    S, N, Hc, _, _ = _geom(t, h)
    pts = {"hip": (0.0, 0.0), "neck": N, "head": Hc, "sh": S}
    for side in ("F", "B"):
        u, l = math.radians(pose[f"a{side}u"]), math.radians(pose[f"a{side}l"])
        e = (S[0] + UA * math.sin(u), S[1] + UA * math.cos(u))
        hnd = (e[0] + FA * math.sin(l), e[1] + FA * math.cos(l))
        pts[f"el{side}"], pts[f"ha{side}"] = e, hnd
        k, f = _leg_points(pose[f"l{side}u"], pose[f"l{side}l"])
        pts[f"kn{side}"], pts[f"ft{side}"] = k, f
    # lying = falling back onto the surface: head ends up BEHIND the facing direction, face up
    rot = math.radians(-(pose["rot"] + rot_extra))
    if rot:
        cr, sr = math.cos(rot), math.sin(rot)
        pts = {k: (x * cr - y * sr, x * sr + y * cr) for k, (x, y) in pts.items()}
    return {k: (x * facing * scale, y * scale) for k, (x, y) in pts.items()}


def ground_offset(pts, scale):
    """How far below the hip the lowest body point reaches (incl. line radius / head)."""
    low = -1e9
    for k, (_x, y) in pts.items():
        if k.startswith("ha") or k == "sh":
            continue
        r = HEAD_R * scale if k == "head" else LW * 0.5 * scale
        low = max(low, y + r)
    return low


def place(pose, x, facing, scale=1.0, surface=GROUND, lift=0.0):
    """World-space joints for a pose standing on `surface` at hip x."""
    pts = skeleton(pose, facing, scale)
    root_y = surface - ground_offset(pts, scale) - lift
    return {k: (x + px, root_y + py) for k, (px, py) in pts.items()}


def apply_osc(pose, osc, t, phase, extra=None):
    """Living motion: breathing for everyone plus pose-specific oscillation."""
    p = dict(pose)
    br = math.sin(2 * math.pi * t / 3.6 + phase)
    p["t"] += 0.9 * br
    p["h"] += 0.6 * br
    p["aFu"] += 1.4 * br
    p["aBu"] -= 1.4 * br
    if osc == "sob":
        burst = max(0.0, math.sin(2 * math.pi * 0.31 * t + phase)) ** 2
        shake = math.sin(2 * math.pi * 4.4 * t) * burst
        p["t"] += 3.2 * shake
        p["h"] += 2.5 * shake
    elif osc == "wave":
        p["aFl"] += 22 * math.sin(2 * math.pi * 2.0 * t)
    elif osc == "type":
        p["aFl"] += 5 * math.sin(2 * math.pi * 6.5 * t + phase)
        p["aBl"] += 5 * math.sin(2 * math.pi * 7.3 * t + 1.7 + phase)
    elif osc == "tremble":
        p["t"] += 1.2 * math.sin(2 * math.pi * 9 * t)
    elif osc == "knock" and extra is not None:
        # extra: list of absolute knock times -> fist snaps forward on each knock
        best = 0.0
        for kt in extra:
            d = t - kt
            if -0.12 < d < 0.18:
                best = max(best, 1 - abs(d) / (0.12 if d < 0 else 0.18))
        p["aFl"] -= 38 * (1 - best)
    return p


def smooth_transition(u):
    return ease_io(u)
