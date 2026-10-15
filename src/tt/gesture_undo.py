"""Quick tap with three fingers = undo (Ctrl+Z to the focused app)."""
import math


class Undo:
    def __init__(self, on_undo, pad_x_range):
        self.on_undo = on_undo
        self.pad_x_range = pad_x_range
        self.start_time = None
        self.armed = False
        self.released_at = None
        self.total_movement = 0.0
        self.last_positions = {}

    def reset(self):
        self.start_time = None
        self.armed = False
        self.released_at = None
        self.total_movement = 0.0
        self.last_positions = {}

    def is_pending(self):
        return self.armed

    def on_three_fingers(self, ids, pts, now):
        if self.start_time is None:
            self.start_time = now
            self.armed = True
            self.released_at = None
            self.total_movement = 0.0
            self.last_positions = {slot: (p[0], p[1])
                                   for slot, p in zip(ids, pts)}
            return
        if now - self.start_time > 0.5:
            self.armed = False
        for slot, p in zip(ids, pts):
            prev = self.last_positions.get(slot)
            if prev is not None:
                self.total_movement += math.hypot(p[0] - prev[0],
                                                  p[1] - prev[1])
        self.last_positions = {slot: (p[0], p[1]) for slot, p in zip(ids, pts)}
        if self.total_movement > 0.15 * self.pad_x_range:
            self.armed = False

    def on_finger_count(self, n_live, now):
        """Call on every frame with n != 3; state survives 3->2->1->0 so a
        quick tap fires undo when the last finger leaves."""
        if n_live == 3 or self.start_time is None:
            return
        if self.armed and self.released_at is None:
            self.released_at = now
        if n_live == 0:
            if (self.armed and self.released_at is not None
                    and now - self.released_at <= 0.3
                    and now - self.start_time <= 0.9):
                self.on_undo()
            self.reset()
        elif not self.armed:
            self.reset()
