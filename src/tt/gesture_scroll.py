"""Two fingers = page scrolling (same intuition as the normal touchpad):
centroid movement becomes wheel events. No anchors, no corner rules."""


class Scroll:
    def __init__(self, synth, xr, yr):
        self.synth = synth
        self.xr = xr
        self.yr = yr
        self.prev = None

    def reset(self):
        self.prev = None
        self.synth.reset()

    def frame(self, pts, now):
        if len(pts) != 2:
            self.reset()
            return
        cx = (pts[0][0] + pts[1][0]) / 2.0
        cy = (pts[0][1] + pts[1][1]) / 2.0
        if self.prev is None:
            self.prev = (cx, cy)
            return
        dcx = cx - self.prev[0]
        dcy = cy - self.prev[1]
        self.prev = (cx, cy)
        if abs(dcx) > self.xr or abs(dcy) > self.yr:
            return
        self.synth.wheel(dcy / self.yr, dcx / self.xr)
