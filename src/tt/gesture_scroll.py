"""Two fingers = page scrolling (same intuition as the normal touchpad):
centroid movement becomes wheel events on BOTH axes freely (diagonal works),
like a real touchpad. Direction honors the system natural-scroll setting."""


class Scroll:
    def __init__(self, synthetic_input, pad_x_range, pad_y_range):
        self.synthetic_input = synthetic_input
        self.pad_x_range = pad_x_range
        self.pad_y_range = pad_y_range
        self.prev_centroid = None

    def reset(self):
        self.prev_centroid = None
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
        self.synthetic_input.scroll(delta_y / self.pad_y_range,
                                    delta_x / self.pad_x_range)
