"""Quick tap with three fingers = undo (Ctrl+Z to the focused app)."""
import math


class Undo:
    def __init__(self, on_undo, xr):
        self.on_undo = on_undo
        self.xr = xr
        self.t0 = None
        self.armed = False
        self.off_at = None
        self.moved = 0.0
        self.last = {}

    def reset(self):
        self.t0 = None
        self.armed = False
        self.off_at = None
        self.moved = 0.0
        self.last = {}

    def pending(self):
        return self.armed

    def frame3(self, ids, pts, now):
        if self.t0 is None:
            self.t0 = now
            self.armed = True
            self.off_at = None
            self.moved = 0.0
            self.last = {s: (p[0], p[1]) for s, p in zip(ids, pts)}
            return
        if now - self.t0 > 0.5:
            self.armed = False
        for s, p in zip(ids, pts):
            q = self.last.get(s)
            if q is not None:
                self.moved += math.hypot(p[0] - q[0], p[1] - q[1])
        self.last = {s: (p[0], p[1]) for s, p in zip(ids, pts)}
        if self.moved > 0.15 * self.xr:
            self.armed = False

    def released(self, n_live, now):
        """Call on every frame with n != 3; state survives 3->2->1->0 so a
        quick tap still fires undo when the last finger leaves."""
        if n_live == 3 or self.t0 is None:
            return
        if self.armed and self.off_at is None:
            self.off_at = now
        if n_live == 0:
            if (self.armed and self.off_at is not None
                    and now - self.off_at <= 0.3 and now - self.t0 <= 0.9):
                self.on_undo()
            self.reset()
        elif not self.armed:
            self.reset()
