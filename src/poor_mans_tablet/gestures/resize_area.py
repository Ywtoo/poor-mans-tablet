"""Three fingers = resize / move the mapped screen area (pad aspect is
preserved). One finger sits in one of the four pad CORNERS as the anchor:
it only signals that the gesture is active. The other two fingers do the
work — their distance scales the area, their midpoint pans it. Independent
module: it only calls a commit callback to persist the new area."""
import math

from ..core.geometry import axis_range
from .corners import CORNER_X_ZONE, CORNER_Y_ZONE

MIN_SIZE = 0.05       # smallest allowed area side (screen fraction)
MAX_SCALE_STEP = 2.0  # per-frame scale vs previous frame, clamped both ways
JUMP_GUARD = 0.5      # centroid jumps over half the pad range are re-baselines


class ResizeMoveArea:
    def __init__(self, screen_area, fit_to_pad_aspect, pad_aspect,
                 screen_width, screen_height, commit, x_axis, y_axis):
        self.screen_area = screen_area  # the live area dict, mutated in place
        self.fit_to_pad_aspect = fit_to_pad_aspect
        self.pad_aspect = pad_aspect
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.commit = commit  # callback(screen_area): persists + push_state
        self.x_axis, self.y_axis = x_axis, y_axis
        self.pad_x_range = axis_range(x_axis)
        self.pad_y_range = axis_range(y_axis)
        self.anchor_slot = None
        self.previous_baseline = None  # (moving-pair distance, midpoint x, y)
        self.has_changes = False

    # -- corner anchor ------------------------------------------------------
    def _corner_depth(self, pad_x, pad_y):
        """Distance to the nearest pad corner when the point lies inside a
        corner zone; None otherwise."""
        corner_distance_x = min(abs(pad_x - self.x_axis.min), abs(pad_x - self.x_axis.max))
        corner_distance_y = min(abs(pad_y - self.y_axis.min), abs(pad_y - self.y_axis.max))
        if corner_distance_x <= CORNER_X_ZONE * self.pad_x_range \
                and corner_distance_y <= CORNER_Y_ZONE * self.pad_y_range:
            return math.hypot(corner_distance_x, corner_distance_y)
        return None

    def _pick_anchor(self, positions):
        """Keep the current corner finger if it still qualifies, else adopt
        the closest corner finger."""
        if self.anchor_slot in positions \
                and self._corner_depth(*positions[self.anchor_slot]) is not None:
            return self.anchor_slot
        best_slot, best_depth = None, None
        for slot, (pad_x, pad_y) in positions.items():
            depth = self._corner_depth(pad_x, pad_y)
            if depth is not None and (best_depth is None or depth < best_depth):
                best_slot, best_depth = slot, depth
        self.anchor_slot = best_slot
        return best_slot

    # -- lifecycle ------------------------------------------------------------
    def reset(self):
        if self.has_changes:
            self.commit(self.screen_area)
            self.has_changes = False
        self.previous_baseline = None
        self.anchor_slot = None

    def hold(self):
        """This frame belongs to another 3-finger gesture (undo/toggle):
        forget the baseline so the next applied frame re-baselines instead of
        jumping."""
        self.previous_baseline = None

    # -- frame ---------------------------------------------------------------
    def frame(self, finger_ids, finger_points, current_time, movement_by_id=None):
        if len(finger_points) != 3:
            self.reset()
            return
        positions = {slot: (finger_point[0], finger_point[1])
                     for slot, finger_point in zip(finger_ids, finger_points)}
        anchor = self._pick_anchor(positions)
        if anchor is None:
            self.previous_baseline = None
            return
        movers = [(slot, positions[slot]) for slot in finger_ids if slot != anchor]
        if len(movers) != 2:
            self.previous_baseline = None
            return
        (left_id, (left_x, left_y)), (right_id, (right_x, right_y)) = movers
        # Raw pad units: only the ratio to the previous frame matters here.
        # (The wheel normalizes per axis because its thresholds are fractions.)
        finger_distance = math.hypot(right_x - left_x, right_y - left_y)
        midpoint_x = (left_x + right_x) / 2.0
        midpoint_y = (left_y + right_y) / 2.0
        if self.previous_baseline is None:
            self.previous_baseline = (finger_distance, midpoint_x, midpoint_y)
            return
        baseline_distance, baseline_midpoint_x, baseline_midpoint_y = self.previous_baseline
        if movement_by_id is not None:
            left_delta = movement_by_id.get(left_id, (0.0, 0.0))
            right_delta = movement_by_id.get(right_id, (0.0, 0.0))
            delta_x = (left_delta[0] + right_delta[0]) / 2.0
            delta_y = (left_delta[1] + right_delta[1]) / 2.0
        else:
            delta_x = midpoint_x - baseline_midpoint_x
            delta_y = midpoint_y - baseline_midpoint_y
        if (abs(delta_x) > JUMP_GUARD * self.pad_x_range
                or abs(delta_y) > JUMP_GUARD * self.pad_y_range):
            self.previous_baseline = (finger_distance, midpoint_x, midpoint_y)
            return
        scale = (max(1.0 / MAX_SCALE_STEP,
                     min(MAX_SCALE_STEP, finger_distance / baseline_distance))
                 if baseline_distance > 0 else 1.0)
        area = self.screen_area
        width = (area["x1"] - area["x0"]) * scale
        height = (area["y1"] - area["y0"]) * scale
        if width < MIN_SIZE or height < MIN_SIZE:
            self.previous_baseline = (finger_distance, midpoint_x, midpoint_y)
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
        self.previous_baseline = (finger_distance, midpoint_x, midpoint_y)
