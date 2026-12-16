"""Runtime evaluation of a compiled scene: where every actor/object/feature is at time t.
Shared by the video renderer and the audio event builder so picture and sound agree."""

from __future__ import annotations

import bisect
import math

from . import rig
from .common import GROUND, clamp, ease_in, ease_io, ease_io5, ease_out, lerp
from .sets import SETS, ecg_value

TURN_DUR = 0.28
RAMP = 0.35
DOOR_TIMES = {"open": 0.9, "close": 0.6, "slam": 0.22}
CAR_DUR = 3.4
TRAIN_LEN = 2300.0


def _last(events, t, key=0):
    """Last event with event[key] <= t (events sorted by time)."""
    lo, hi = 0, len(events)
    while lo < hi:
        mid = (lo + hi) // 2
        if events[mid][key] <= t:
            lo = mid + 1
        else:
            hi = mid
    return events[lo - 1] if lo else None


def walk_dist(w, tau):
    """Distance covered tau seconds into walk w=[t0,t1,x0,x1,gait] with accel/decel ramps."""
    t0, t1, x0, x1 = w[0], w[1], w[2], w[3]
    T = t1 - t0
    D = abs(x1 - x0)
    r = min(RAMP, T / 2)
    v = D / max(1e-6, T - r)
    tau = clamp(tau, 0, T)
    if tau < r:
        return v * tau * tau / (2 * r)
    if tau < T - r:
        return v * (tau - r / 2)
    return D - v * (T - tau) ** 2 / (2 * r)


class SceneRT:
    def __init__(self, sc: dict):
        self.sc = sc
        self.set = SETS[sc["set"]]
        self.actors = sc["actors"]
        self.objects = sc["objects"]

    # ------------------------------------------------------------ actors
    def actor_x(self, a, t):
        walks = a["walks"]
        w = _last(walks, t)
        if w is None:
            return a["x"]
        if t >= w[1]:
            return w[3]
        d = walk_dist(w, t - w[0])
        return w[2] + math.copysign(d, w[3] - w[2])

    def walk_state(self, a, t):
        """(phase, weight, gait) of the walk active at t, or None."""
        w = _last(a["walks"], t)
        if w is None or t > w[1] + 0.25:
            return None
        g = w[4]
        speed, amp, lean = rig.GAITS[g]
        d = walk_dist(w, min(t, w[1]) - w[0])
        phase = math.pi * d / rig.step_len(amp)
        wt = min(clamp((t - w[0]) / 0.25), clamp((w[1] + 0.25 - t) / 0.4))
        return phase, ease_io(wt), g

    def facing(self, a, t):
        tr = _last(a["turns"], t)
        if tr is None:
            return a["face"]
        u = (t - tr[0]) / TURN_DUR
        if u >= 1:
            return tr[2]
        return lerp(tr[1], tr[2], ease_io(u))

    def pose(self, a, t):
        pc = _last(a["poses"], t)
        if pc is None:
            return dict(rig.POSES[a["pose"]]), a["pose"]
        t0, dur, src, dst = pc
        u = (t - t0) / max(1e-3, dur)
        if u >= 1:
            return dict(rig.POSES[dst]), dst
        return rig.lerp_pose(rig.POSES[src], rig.POSES[dst], ease_io(u)), dst

    def opacity(self, a, t):
        f = _last(a["fades"], t)
        if f is None:
            return a["opacity"]
        u = (t - f[0]) / max(1e-3, f[1])
        return lerp(f[2], f[3], ease_io(u)) if u < 1 else f[3]

    def holding(self, a, t):
        h = _last(a["holds"], t)
        return a["hold"] if h is None else h[1]

    def surface(self, a, t):
        s = _last(a["surfaces"], t)
        return a["surface"] if s is None else s[1]

    def actor_pts(self, aid, t):
        a = self.actors[aid]
        p, name = self.pose(a, t)
        if a.get("age") == "old":
            p["t"] += 12
            p["h"] += 5
        ws = self.walk_state(a, t)
        if ws:
            phase, w, g = ws
            speed, amp, lean = rig.GAITS[g]
            gl = rig.gait_legs(phase, amp, run=(g == "run"))
            for k, v in gl.items():
                kw = w * (0.85 if k.startswith("a") else 1.0)
                p[k] = lerp(p[k], v, kw)
            p["t"] += lean * w
        p = rig.apply_osc(p, p.get("osc"), t, a["phase"], extra=a["knocks"] or None)
        f = self.facing(a, t)
        fs = 1.0 if f >= 0 else -1.0
        fx = math.copysign(max(0.18, abs(f)), f) if abs(f) < 1 else f
        x = self.actor_x(a, t)
        surf = self.surface(a, t)
        pts = rig.place(p, x, fx, a["scale"], surf)
        return pts, fs, surf

    def markers(self, a, t):
        p, _ = self.pose(a, t)
        if p["rot"] > 40:
            return [m for m in a["markers"] if m not in ("dress", "cane")]
        return a["markers"]

    def visible_actors(self, t):
        out = []
        for aid, a in self.actors.items():
            op = self.opacity(a, t)
            if op > 0.005:
                out.append((aid, a, op))
        return out

    # ------------------------------------------------------------ objects & props
    def object_state(self, o, t):
        vis = 1.0 if o["visible"] else 0.0
        x, y = o["x"], o["y"]
        lit, shake = 0.0, 0.0
        for ev in o["events"]:
            t0, kind, dur = ev[0], ev[1], ev[2]
            if t < t0:
                break
            u = (t - t0) / max(1e-3, dur)
            if kind == "show":
                vis = ease_io(u)
            elif kind == "hide":
                vis = 1 - ease_io(u)
            elif kind == "drop":
                y1 = GROUND
                g = 2600.0
                fall = math.sqrt(max(0.0, 2 * (y1 - o["y"]) / g))
                tt = t - t0
                y = min(y1, o["y"] + 0.5 * g * tt * tt) if tt < fall else y1
                x = o["x"] + (18 if tt > fall else 18 * tt / max(fall, 1e-3))
            elif kind in ("ring", "vibrate", "notify") and u < 1:
                lit = 1.0
                shake = 1.0 if kind != "notify" else 0.0
        return vis, x, y, lit, shake

    def transfer_pos(self, tr, t):
        t0, t1, item, src, dst = tr
        if not (t0 <= t <= t1):
            return None
        pa, _, _ = self.actor_pts(src, t)
        pb, _, _ = self.actor_pts(dst, t)
        u = ease_io((t - t0) / (t1 - t0))
        return item, lerp(pa["haF"][0], pb["haF"][0], u), lerp(pa["haF"][1], pb["haF"][1], u)

    def drop_pos(self, d, t):
        t0, item, x, y0, y1, tl = d[:6]
        if t < t0:
            return None
        if t >= tl:
            return item, x + (0 if len(d) > 6 and d[6] else 22), y1, True
        tt = t - t0
        return item, x + 22 * tt / max(1e-3, tl - t0), min(y1, y0 + 1300.0 * tt * tt), False

    # ------------------------------------------------------------ features
    def door_open(self, t):
        ev = _last(self.sc["door"], t)
        if ev is None:
            return 0.0
        t0, state = ev
        prev = _last(self.sc["door"], t0 - 1e-6)
        start = 0.0
        if prev is not None:
            start = 1.0 if prev[1] == "open" else 0.0
        target = 1.0 if state == "open" else 0.0
        u = (t - t0) / DOOR_TIMES.get(state, 0.6)
        e = ease_io(u) if state == "open" else ease_in(u) if state == "slam" else ease_io(u)
        return lerp(start, target, clamp(e))

    def monitor_state(self, t):
        ev = _last(self.sc["monitor"], t)
        if ev is None:
            return ("beat", 72.0, self.sc["t0"]) if self.sc["set"] == "hospital" else None
        return ev[1], ev[2], ev[0]

    def ecg(self, tau):
        st = self.monitor_state(tau)
        if st is None:
            return None
        state, bpm, ts = st
        if state in ("flatline", "off"):
            return 0.0
        period = 60.0 / bpm
        return ecg_value((((tau - ts) / period) + 0.3) % 1.0)

    def beep_times(self, t0, t1):
        out = []
        evs = list(self.sc["monitor"]) or []
        if self.sc["set"] == "hospital" and (not evs or evs[0][0] > self.sc["t0"]):
            evs = [[self.sc["t0"], "beat", 72.0]] + evs
        for i, (ts, state, bpm) in enumerate(evs):
            te = evs[i + 1][0] if i + 1 < len(evs) else t1
            if state not in ("beat", "slow"):
                continue
            period = 60.0 / bpm
            k = 0
            while True:
                tb = ts + k * period
                if tb >= te:
                    break
                if t0 <= tb < t1:
                    out.append(tb)
                k += 1
        return out

    def car_x(self, t):
        for t0, d, *k in self.sc["cars"]:
            if t0 <= t <= t0 + CAR_DUR:
                u = (t - t0) / CAR_DUR
                return (lerp(-500, 2400, u) if d == "right" else lerp(2400, -500, u)), d, (k[0] if k else "car")
        return None

    def train_front(self, t):
        """x of the train's front (it moves right->left). None when no train in view."""
        evs = self.sc["trains"]
        x = None
        for t0, kind in evs:
            if t < t0:
                break
            u = (t - t0) / 6.0
            if kind == "arrive":
                x = lerp(2700, 300, ease_out(u)) if u < 1 else 300
            elif kind == "depart":
                x = lerp(300, -TRAIN_LEN - 600, ease_in(u)) if u < 1 else None
            elif kind == "pass":
                uu = (t - t0) / 4.5
                x = lerp(2700, -TRAIN_LEN - 800, uu) if uu < 1 else None
        return x

    # ------------------------------------------------------------ camera & glow
    def focus_x(self, focus, t):
        if focus is None:
            return 960.0
        if isinstance(focus, (int, float)):
            return float(focus)
        if focus in self.actors:
            return self.actor_x(self.actors[focus], t)
        return 960.0

    def camera(self, t):
        """(zoom, cx, cy) in world coords."""
        kf = self.sc["camera_kf"]
        i = bisect.bisect_right([k[0] for k in kf], t)
        if i == 0:
            k = kf[0]
            return self._cam_point(k, t)
        if i >= len(kf):
            return self._cam_point(kf[-1], t)
        a, b = kf[i - 1], kf[i]
        u = ease_io5((t - a[0]) / max(1e-3, b[0] - a[0]))
        za, xa, ya = self._cam_point(a, t)
        zb, xb, yb = self._cam_point(b, t)
        return lerp(za, zb, u), lerp(xa, xb, u), lerp(ya, yb, u)

    def _cam_point(self, k, t):
        _, zoom, focus, w, dx = k
        fx = self.focus_x(focus, t)
        cx = lerp(960.0, fx, w) + dx
        # keep ground and heads in frame when zoomed
        cy = lerp(540.0, 600.0, clamp((zoom - 1.0) / 0.25))
        return zoom, cx, cy

    def shake(self, t):
        ox = oy = 0.0
        for t0, amp in self.sc["shakes"]:
            u = t - t0
            if 0 <= u < 0.7:
                k = amp * (1 - u / 0.7) ** 2
                ox += k * 14 * math.sin(u * 71.0)
                oy += k * 10 * math.sin(u * 53.0 + 1.3)
        return ox, oy

    def flash(self, t):
        """(strength 0..1, colour or None). Lightning double-flickers; a colour flash is one soft burst."""
        v, col = 0.0, None
        for t0, c, kind in self.sc["flashes"]:
            u = t - t0
            if kind == "lightning" and 0 <= u < 0.5:
                v = max(v, math.exp(-u * 18) + 0.6 * math.exp(-max(0, u - 0.16) * 14) * (u > 0.16))
            elif kind != "lightning" and 0 <= u < 0.9:
                k = math.exp(-u * 5.5)
                if k > v:
                    v, col = k, c
        return clamp(v), col

    def rack_blur(self, t):
        r = self.sc.get("rack")
        if not r:
            return 0.0
        u = (t - r[0]) / r[1]
        return 0.0 if u >= 1 or u < 0 else (1 - u) ** 2

    def glow(self, t):
        kf = self.sc["glow_kf"]
        i = bisect.bisect_right([k[0] for k in kf], t)
        if i == 0:
            return kf[0][1]
        if i >= len(kf):
            return kf[-1][1]
        a, b = kf[i - 1], kf[i]
        return lerp(a[1], b[1], ease_io((t - a[0]) / max(1e-3, b[0] - a[0])))
