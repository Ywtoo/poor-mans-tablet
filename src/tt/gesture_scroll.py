"""Two fingers = page scrolling (same intuition as the normal touchpad):
centroid movement becomes wheel events. No anchors, no corner rules.

Axis lock: the first decisive finger delta of an episode picks vertical or
horizontal; the other axis is ignored until all fingers lift. Without this,
a "vertical" sweep always drags a few horizontal units and pages shift
sideways."""


class Scroll:
    def __init__(self, synthetic_input, pad_x_range, pad_y_range):
        self.synthetic_input = synthetic_input
        self.pad_x_range = pad_x_range
        self.pad_y_range = pad_y_range
        self.prev_centroid = None
        self.axis = None  # None undecided, "v" or "h"
        self._dead_x = 0.01 * pad_x_range
        self._dead_y = 0.01 * pad_y_range

    def reset(self):
        self.prev_centroid = None
        self.axis = None
        self.synthetic_input.reset()

    def frame(self, pts, now):
        if len(pts) != 2:
            self.reset()
            return
        centroid_x = (pts[0][0] + pts[1][0]) / 2.0
        centroid_y = (pts[0][1] + pts[1][1]) / 2.0
        if self.prev_centroid is None:
            self.prev_centroid = (centroid_x, centroid_y)
            return
        delta_x = centroid_x - self.prev_centroid[0]
        delta_y = centroid_y - self.prev_centroid[1]
        self.prev_centroid = (centroid_x, centroid_y)
        if abs(delta_x) > self.pad_x_range or abs(delta_y) > self.pad_y_range:
            return
        if self.axis is None:
            if abs(delta_y) > self._dead_y and abs(delta_y) >= abs(delta_x):
                self.axis = "v"
            elif abs(delta_x) > self._dead_x and abs(delta_x) > abs(delta_y):
                self.axis = "h"
            else:
                return
        if self.axis == "v":
            delta_x = 0.0
        else:
            delta_y = 0.0
        self.synthetic_input.scroll(delta_y / self.pad_y_range,
                                    delta_x / self.pad_x_range)
