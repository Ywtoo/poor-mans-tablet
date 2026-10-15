"""Three fingers = pinch resizes / drag moves the mapped screen area (the pad
aspect is preserved). Independent module: it only calls a commit callback to
persist the new area."""
import math


class ResizeMoveArea:
    def __init__(self, screen_area, fit_to_pad_aspect, pad_aspect,
                 screen_width, screen_height, commit,
                 pad_x_range, pad_y_range):
        self.screen_area = screen_area  # the live area dict, mutated in place
        self.fit_to_pad_aspect = fit_to_pad_aspect
        self.pad_aspect = pad_aspect
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.commit = commit  # callback(screen_area): persists + push_state
        self.pad_x_range = pad_x_range
        self.pad_y_range = pad_y_range
        self.prev_baseline = None  # (finger_distance, centroid_x, centroid_y)
        self.has_changes = False

    def reset(self):
        if self.prev_baseline is not None and self.has_changes:
            self.commit(self.screen_area)
            self.has_changes = False
        self.prev_baseline = None

    def hold(self):
        """This frame belongs to another 3-finger gesture (undo/toggle):
        forget the baseline so the next applied frame re-baselines instead of
        jumping."""
        self.prev_baseline = None

    def frame(self, pts, now):
        if len(pts) != 3:
            self.reset()
            return
        pairs = [(pts[i][0], pts[i][1], pts[j][0], pts[j][1])
                 for i in range(3) for j in range(i + 1, 3)]
        finger_distance = sum(math.hypot(x2 - x1, y2 - y1)
                              for x1, y1, x2, y2 in pairs) / 3.0
        centroid_x = sum(p[0] for p in pts) / 3.0
        centroid_y = sum(p[1] for p in pts) / 3.0
        if self.prev_baseline is None:
            self.prev_baseline = (finger_distance, centroid_x, centroid_y)
            return
        base_distance, base_x, base_y = self.prev_baseline
        delta_x = centroid_x - base_x
        delta_y = centroid_y - base_y
        if (abs(delta_x) > 0.5 * self.pad_x_range
                or abs(delta_y) > 0.5 * self.pad_y_range):
            self.prev_baseline = (finger_distance, centroid_x, centroid_y)
            return
        scale = (max(0.5, min(2.0, finger_distance / base_distance))
                 if base_distance > 0 else 1.0)
        area = self.screen_area
        width = (area["x1"] - area["x0"]) * scale
        height = (area["y1"] - area["y0"]) * scale
        if width < 0.05 or height < 0.05:
            self.prev_baseline = (finger_distance, centroid_x, centroid_y)
            return
        center_x = (area["x0"] + area["x1"]) / 2
        center_y = (area["y0"] + area["y1"]) / 2
        new_area = {"x0": center_x - width / 2, "y0": center_y - height / 2,
                    "x1": center_x + width / 2, "y1": center_y + height / 2}
        new_area["x0"] += delta_x / self.pad_x_range
        new_area["x1"] += delta_x / self.pad_x_range
        new_area["y0"] += delta_y / self.pad_y_range
        new_area["y1"] += delta_y / self.pad_y_range
        new_area = self.fit_to_pad_aspect(new_area, self.pad_aspect,
                                          self.screen_width,
                                          self.screen_height)
        changed = any(abs(new_area[key] - area[key]) > 1e-4
                      for key in ("x0", "y0", "x1", "y1"))
        if changed:
            area.clear()
            area.update(new_area)
            self.has_changes = True
        self.prev_baseline = (finger_distance, centroid_x, centroid_y)
