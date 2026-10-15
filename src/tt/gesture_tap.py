"""Single/two-finger touch machine: pointer hover, drawing triggers (left
button, quick double-tap hold, Shift held, CapsLock), momentary eraser (right
button) and the persistent eraser MODE toggled by "one finger still + the
other taps twice quickly"."""
import math

from .config import caps_on, notify


class Tap:
    def __init__(self, tablet):
        self.t = tablet
        self.btn = {"left": False, "right": False}
        self.er_mode = False
        self.tap = {"t": None, "pos": None}
        self.stroke = {"down": False, "t0": 0.0, "moved": 0.0,
                       "pos": None, "taplock": False}
        self.ep = {"fs": {}, "mv": {}, "pos": {}, "still": {},
                   "anchor": None, "count": 0, "t_last": 0.0}

    # -- inputs -----------------------------------------------------------
    def button(self, code, value, ecodes):
        if code == ecodes.BTN_LEFT:
            self.btn["left"] = bool(value)
        elif code == ecodes.BTN_RIGHT:
            self.btn["right"] = bool(value)

    def reset_episode(self):
        for d in (self.ep["fs"], self.ep["mv"], self.ep["pos"], self.ep["still"]):
            d.clear()
        self.ep["anchor"] = None
        self.ep["count"] = 0

    # -- episode tracker (runs on every frame, n<=2) -----------------------
    def _track(self, ids, pts, now, xr):
        eps = 0.05 * xr
        m = {s: (p[0], p[1]) for s, p in zip(ids, pts)}
        for s, (x, y) in m.items():
            if s not in self.ep["fs"]:
                self.ep["fs"][s] = now
                self.ep["mv"][s] = 0.0
                self.ep["still"][s] = (x, y, now)
            else:
                ox, oy = self.ep["pos"].get(s, (x, y))
                self.ep["mv"][s] += math.hypot(x - ox, y - oy)
                sx, sy, st = self.ep["still"][s]
                if math.hypot(x - sx, y - sy) > eps:
                    self.ep["still"][s] = (x, y, now)
            self.ep["pos"][s] = (x, y)
        anchors = [s for s in m if now - self.ep["still"][s][2] >= 0.3]
        toggled = False
        for s in [q for q in list(self.ep["fs"]) if q not in m]:
            age = now - self.ep["fs"].get(s, now)
            if (s != self.ep["anchor"] and self.ep["anchor"] in m
                    and age < 0.35 and self.ep["mv"].get(s, 9e9) < 0.12 * xr):
                if self.ep["count"] and now - self.ep["t_last"] < 0.7:
                    self.ep["count"] += 1
                else:
                    self.ep["count"] = 1
                self.ep["t_last"] = now
                if self.ep["count"] >= 2:
                    self.ep["count"] = 0
                    self.ep["anchor"] = None
                    self.er_mode = not self.er_mode
                    toggled = True
                    print(f"eraser mode: {'ON' if self.er_mode else 'OFF'} "
                          "(still finger + two quick taps)", flush=True)
                    notify("TABLET: APAGANDO — repeat the gesture to draw again"
                           if self.er_mode else "TABLET: DESENHANDO")
            for d in (self.ep["fs"], self.ep["mv"], self.ep["pos"], self.ep["still"]):
                d.pop(s, None)
        if not m:
            self.ep["anchor"] = None
            self.ep["count"] = 0
        elif self.ep["anchor"] is not None and self.ep["anchor"] not in m:
            self.ep["anchor"] = None
            self.ep["count"] = 0
        active = False
        if len(m) == 2 and anchors:
            a = anchors[0]
            self.ep["anchor"] = a
            other = [s for s in m if s != a]
            if self.ep["count"] > 0 or (other and now - self.ep["fs"][other[0]] < 0.4):
                active = True
        elif self.ep["count"] > 0 and len(m) == 1 and self.ep["anchor"] in m:
            active = True
        return active, toggled

    # -- frame dispatch -----------------------------------------------------
    def frame(self, ids, pts, now, xr, shift_held):
        """Call for frames with 0, 1 or 2 fingers. Returns True if this frame
        belongs to the eraser-toggle episode (2-finger gestures like scroll
        should be suppressed)."""
        active, _tg = self._track(ids, pts, now, xr)
        n = len(pts)
        if n == 2:
            self.t.hide()
            self.stroke["down"] = False
            self.stroke["taplock"] = False
            self.tap["t"] = None
            return active
        if n == 1:
            p = pts[0]
            if active:
                self.t.hover_frame(p[0], p[1])
                return True
            if not self.stroke["down"]:
                self.stroke["down"] = True
                self.stroke["t0"] = now
                self.stroke["moved"] = 0.0
                self.stroke["pos"] = p
                if (self.tap["t"] is not None and now - self.tap["t"] < 0.35
                        and math.hypot(p[0] - self.tap["pos"][0],
                                       p[1] - self.tap["pos"][1]) < 0.15 * xr):
                    self.stroke["taplock"] = True
                self.tap["t"] = None
            else:
                if self.stroke["pos"] is not None:
                    self.stroke["moved"] += math.hypot(p[0] - self.stroke["pos"][0],
                                                       p[1] - self.stroke["pos"][1])
                self.stroke["pos"] = p
            writing = (caps_on() or shift_held or self.btn["left"]
                       or self.btn["right"] or self.stroke["taplock"])
            if writing:
                self.t.pen_frame(p[0], p[1], True,
                                 self.btn["right"] or self.er_mode)
            else:
                self.t.hover_frame(p[0], p[1])
            return False
        # no fingers left
        if self.stroke["down"]:
            quick_tap = (not self.stroke["taplock"]
                         and now - self.stroke["t0"] < 0.25
                         and self.stroke["moved"] < 0.08 * xr
                         and self.stroke["pos"] is not None)
            if quick_tap:
                self.tap["t"] = now
                self.tap["pos"] = self.stroke["pos"]
            else:
                self.tap["t"] = None
            self.stroke["down"] = False
            self.stroke["taplock"] = False
        self.t.hide()
        return active

    def three(self):
        """3+ fingers down: hide the tool, clear the stroke bookkeeping."""
        self.t.hide()
        self.stroke["down"] = False
        self.stroke["taplock"] = False
        self.tap["t"] = None
        self.reset_episode()
