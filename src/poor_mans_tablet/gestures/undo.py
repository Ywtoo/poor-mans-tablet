"""Quick tap with three fingers = undo (Ctrl+Z to the focused app)."""
import math

TAP_MAX_TIME = 0.5        # s the finger pair may stay down before it is not a tap
MAX_MOVEMENT = 0.15       # pad width the fingers may travel
RELEASE_WINDOW = 0.3      # s between the last finger leaving and the undo
MAX_DURATION = 0.9        # s for the whole tap, from touchdown to lift


class Undo:
    def __init__(self, on_undo, pad_x_range):
        self.on_undo = on_undo
        self.pad_x_range = pad_x_range
        self.reset()

    def reset(self):
        self.start_time = None
        self.armed = False
        self.released_at = None
        self.total_movement = 0.0
        self.last_positions = {}

    def is_pending(self):
        return self.armed

    def on_three_fingers(self, finger_ids, finger_points, current_time,
                         movement_by_id=None):
        if self.start_time is None:
            self.start_time = current_time
            self.armed = True
            self.released_at = None
            self.total_movement = 0.0
            self.last_positions = {slot: (finger_point[0], finger_point[1])
                                   for slot, finger_point in zip(finger_ids, finger_points)}
            return
        if current_time - self.start_time > TAP_MAX_TIME:
            self.armed = False
        for slot, finger_point in zip(finger_ids, finger_points):
            if movement_by_id is not None and slot in movement_by_id:
                delta_x, delta_y = movement_by_id[slot]
                self.total_movement += math.hypot(delta_x, delta_y)
            else:
                previous_position = self.last_positions.get(slot)
                if previous_position is not None:
                    self.total_movement += math.hypot(
                        finger_point[0] - previous_position[0],
                        finger_point[1] - previous_position[1])
        self.last_positions = {slot: (finger_point[0], finger_point[1])
                               for slot, finger_point in zip(finger_ids, finger_points)}
        if self.total_movement > MAX_MOVEMENT * self.pad_x_range:
            self.armed = False

    def on_finger_count(self, finger_count, current_time):
        """Call on frames without three fingers; state survives 3->2->1->0 so a
        quick tap fires undo when the last finger leaves."""
        if finger_count == 3 or self.start_time is None:
            return
        if self.armed and self.released_at is None:
            self.released_at = current_time
        if finger_count == 0:
            if (self.armed and self.released_at is not None
                    and current_time - self.released_at <= RELEASE_WINDOW
                    and current_time - self.start_time <= MAX_DURATION):
                self.on_undo()
            self.reset()
        elif not self.armed:
            self.reset()
