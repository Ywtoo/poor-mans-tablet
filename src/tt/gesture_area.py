"""Three fingers = pinch resizes / drag moves the mapped screen area (the pad
aspect is preserved). Independent module: it only calls a commit callback to
persist the new area."""
import math


class Area:
    def __init__(self, scr, fix_ar, pad_ar, sw, sh, commit, pad_xr, pad_yr):
        self.scr = scr            # the live area dict, mutated in place
        self.fix_ar = fix_ar
        self.pad_ar = pad_ar
        self.sw = sw
        self.sh = sh
        self.commit = commit      # callback(scr) -> persists + push_state
        self.pad_xr = pad_xr
        self.pad_yr = pad_yr
        self.prev = None          # (dist, cx, cy)
        self.dirty = False

    def reset(self):
        if self.prev is not None and self.dirty:
            self.commit(self.scr)
            self.dirty = False
        self.prev = None

    def hold(self):
        """This frame belongs to another 3-finger gesture (undo/toggle):
        forget the baseline so the next applied frame re-baselines instead of
        jumping."""
        self.prev = None

    def frame(self, pts, now):
        if len(pts) != 3:
            self.reset()
            return
        pairs = [(pts[i][0], pts[i][1], pts[j][0], pts[j][1])
                 for i in range(3) for j in range(i + 1, 3)]
        dist = sum(math.hypot(x2 - x1, y2 - y1)
                   for x1, y1, x2, y2 in pairs) / 3.0
        cx = sum(p[0] for p in pts) / 3.0
        cy = sum(p[1] for p in pts) / 3.0
        if self.prev is None:
            self.prev = (dist, cx, cy)
            return
        gd, gcx, gcy = self.prev
        dcx = cx - gcx
        dcy = cy - gcy
        if abs(dcx) > 0.5 * self.pad_xr or abs(dcy) > 0.5 * self.pad_yr:
            self.prev = (dist, cx, cy)
            return
        f = max(0.5, min(2.0, dist / gd)) if gd > 0 else 1.0
        w = (self.scr["x1"] - self.scr["x0"]) * f
        h = (self.scr["y1"] - self.scr["y0"]) * f
        if w < 0.05 or h < 0.05:
            self.prev = (dist, cx, cy)
            return
        ccx = (self.scr["x0"] + self.scr["x1"]) / 2
        ccy = (self.scr["y0"] + self.scr["y1"]) / 2
        s = {"x0": ccx - w / 2, "y0": ccy - h / 2, "x1": ccx + w / 2,
             "y1": ccy + h / 2}
        s["x0"] += dcx / self.pad_xr
        s["x1"] += dcx / self.pad_xr
        s["y0"] += dcy / self.pad_yr
        s["y1"] += dcy / self.pad_yr
        s = self.fix_ar(s, self.pad_ar, self.sw, self.sh)
        if (abs(s["x0"] - self.scr["x0"]) > 1e-4 or abs(s["x1"] - self.scr["x1"]) > 1e-4
                or abs(s["y0"] - self.scr["y0"]) > 1e-4 or abs(s["y1"] - self.scr["y1"]) > 1e-4):
            self.scr.clear()
            self.scr.update(s)
            self.dirty = True
        self.prev = (dist, cx, cy)
