"""Single/two-finger touch machine: pointer hover, drawing triggers (left
button, quick double-tap hold, Shift held, CapsLock), momentary eraser (right
button) and the persistent eraser MODE toggled by "one finger still + the
other taps twice quickly"."""
import math

from .config import caps_on, notify


class Drawing:
    """Decides, from the live fingers, whether the tablet draws, erases or
    just moves the cursor, and tracks the eraser-toggle episode."""

    def __init__(self, tablet):
        self.tablet = tablet
        self.button_state = {"left": False, "right": False}
        self.eraser_mode = False
        self.last_tap = {"time": None, "position": None}
        self.stroke = {"active": False, "start_time": 0.0, "distance": 0.0,
                       "position": None, "hold_locked": False}
        self.episode = {"first_touch": {}, "movement": {}, "position": {},
                        "still_anchor": {}, "still_slot": None,
                        "tap_count": 0, "last_tap_time": 0.0}

    # -- inputs -----------------------------------------------------------
    def handle_button(self, code, value, ecodes):
        if code == ecodes.BTN_LEFT:
            self.button_state["left"] = bool(value)
        elif code == ecodes.BTN_RIGHT:
            self.button_state["right"] = bool(value)

    def reset_episode(self):
        for d in (self.episode["first_touch"], self.episode["movement"],
                  self.episode["position"], self.episode["still_anchor"]):
            d.clear()
        self.episode["still_slot"] = None
        self.episode["tap_count"] = 0

    # -- episode tracker (runs on every frame, n<=2) -----------------------
    def _track(self, ids, pts, now, pad_x_range):
        """Update the eraser-toggle episode; return (active, toggled)."""
        still_epsilon = 0.05 * pad_x_range
        episode = self.episode
        touch = {slot: (p[0], p[1]) for slot, p in zip(ids, pts)}
        for slot, (x, y) in touch.items():
            if slot not in episode["first_touch"]:
                episode["first_touch"][slot] = now
                episode["movement"][slot] = 0.0
                episode["still_anchor"][slot] = (x, y, now)
            else:
                old_x, old_y = episode["position"].get(slot, (x, y))
                episode["movement"][slot] += math.hypot(x - old_x, y - old_y)
                still_x, still_y, still_time = episode["still_anchor"][slot]
                if math.hypot(x - still_x, y - still_y) > still_epsilon:
                    episode["still_anchor"][slot] = (x, y, now)
            episode["position"][slot] = (x, y)
        still_slots = [slot for slot in touch
                       if now - episode["still_anchor"][slot][2] >= 0.3]
        toggled = False
        lifted = [slot for slot in list(episode["first_touch"])
                  if slot not in touch]
        for slot in lifted:
            tap_age = now - episode["first_touch"].get(slot, now)
            quick_tap = (slot != episode["still_slot"]
                         and episode["still_slot"] in touch
                         and tap_age < 0.35
                         and episode["movement"].get(slot, 9e9)
                         < 0.12 * pad_x_range)
            if quick_tap:
                if (episode["tap_count"]
                        and now - episode["last_tap_time"] < 0.7):
                    episode["tap_count"] += 1
                else:
                    episode["tap_count"] = 1
                episode["last_tap_time"] = now
                if episode["tap_count"] >= 2:
                    episode["tap_count"] = 0
                    episode["still_slot"] = None
                    self.eraser_mode = not self.eraser_mode
                    toggled = True
                    print(f"eraser mode: {'ON' if self.eraser_mode else 'OFF'} "
                          "(still finger + two quick taps)", flush=True)
                    notify("TABLET: APAGANDO — repeat the gesture to draw again"
                           if self.eraser_mode else "TABLET: DESENHANDO")
            for d in (episode["first_touch"], episode["movement"],
                      episode["position"], episode["still_anchor"]):
                d.pop(slot, None)
        if not touch:
            episode["still_slot"] = None
            episode["tap_count"] = 0
        elif (episode["still_slot"] is not None
                and episode["still_slot"] not in touch):
            episode["still_slot"] = None
            episode["tap_count"] = 0
        episode_active = False
        if len(touch) == 2 and still_slots:
            still_slot = still_slots[0]
            episode["still_slot"] = still_slot
            tappers = [slot for slot in touch if slot != still_slot]
            if (episode["tap_count"] > 0
                    or (tappers
                        and now - episode["first_touch"][tappers[0]] < 0.4)):
                episode_active = True
        elif (episode["tap_count"] > 0 and len(touch) == 1
                and episode["still_slot"] in touch):
            episode_active = True
        return episode_active, toggled

    # -- frame dispatch -----------------------------------------------------
    def frame(self, ids, pts, now, pad_x_range, shift_held):
        """Call for frames with 0, 1 or 2 fingers. Returns True if this frame
        belongs to the eraser-toggle episode (2-finger gestures like scroll
        should be suppressed)."""
        episode_active, _toggled = self._track(ids, pts, now, pad_x_range)
        n = len(pts)
        if n == 2:
            self.tablet.hide()
            self.stroke["active"] = False
            self.stroke["hold_locked"] = False
            self.last_tap["time"] = None
            return episode_active
        if n == 1:
            p = pts[0]
            if episode_active:
                self.tablet.cursor_frame(p[0], p[1])
                return True
            if not self.stroke["active"]:
                self.stroke["active"] = True
                self.stroke["start_time"] = now
                self.stroke["distance"] = 0.0
                self.stroke["position"] = p
                if (self.last_tap["time"] is not None
                        and now - self.last_tap["time"] < 0.35
                        and math.hypot(p[0] - self.last_tap["position"][0],
                                       p[1] - self.last_tap["position"][1])
                        < 0.15 * pad_x_range):
                    self.stroke["hold_locked"] = True
                self.last_tap["time"] = None
            else:
                if self.stroke["position"] is not None:
                    self.stroke["distance"] += math.hypot(
                        p[0] - self.stroke["position"][0],
                        p[1] - self.stroke["position"][1])
                self.stroke["position"] = p
            # "Drawing trigger": explicit intent to use the pen tool (Krita,
            # Inkscape, etc.).  A plain button press alone is NOT enough —
            # that is treated as a pointer click-drag so the cursor stays
            # visible while dragging windows, selecting text, etc.
            drawing_trigger = (caps_on() or shift_held
                               or self.stroke["hold_locked"])
            if drawing_trigger:
                self.tablet.draw_frame(
                    p[0], p[1], True,
                    self.button_state["right"] or self.eraser_mode)
            else:
                # Pointer mode: stay on BTN_TOOL_MOUSE so the system cursor
                # remains visible; forward button state as real BTN_LEFT/RIGHT.
                self.tablet.cursor_frame(
                    p[0], p[1],
                    left=self.button_state["left"],
                    right=self.button_state["right"])
            return False
        # no fingers left
        if self.stroke["active"]:
            quick_tap = (not self.stroke["hold_locked"]
                         and now - self.stroke["start_time"] < 0.25
                         and self.stroke["distance"] < 0.08 * pad_x_range
                         and self.stroke["position"] is not None)
            if quick_tap:
                self.last_tap["time"] = now
                self.last_tap["position"] = self.stroke["position"]
            else:
                self.last_tap["time"] = None
            self.stroke["active"] = False
            self.stroke["hold_locked"] = False
        self.tablet.hide()
        return episode_active

    def on_three_fingers(self):
        """3+ fingers down: hide the tool, clear the stroke bookkeeping."""
        self.tablet.hide()
        self.stroke["active"] = False
        self.stroke["hold_locked"] = False
        self.last_tap["time"] = None
        self.reset_episode()
