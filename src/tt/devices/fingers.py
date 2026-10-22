"""Parses multitouch Protocol B events (ABS_MT_SLOT / TRACKING_ID /
POSITION_X/Y) into live finger frames, so the serve loop and the OFF watcher
share one implementation."""
import time

from evdev import ecodes


class FingerTracker:
    """Feed every pad event to handle(); on a completed report (handle
    returns True) call snapshot() for the current finger frames."""

    def __init__(self, x_axis, y_axis):
        self.x_axis, self.y_axis = x_axis, y_axis
        self.reset()

    def reset(self):
        self.slot_positions = {}   # slot -> [x, y]
        self.live_slots = set()
        self.touch_times = {}      # slot -> monotonic time the finger landed
        self.touch_start_y = {}    # slot -> first reported Y (None until seen)
        self.current_slot = 0

    def _drop_slot(self, slot):
        self.slot_positions.pop(slot, None)
        self.touch_times.pop(slot, None)
        self.touch_start_y.pop(slot, None)

    def _position(self, slot):
        return self.slot_positions.setdefault(
            slot, [self.x_axis.min, self.y_axis.min])

    def handle(self, event):
        """One input event; True when it is the SYN_REPORT closing a frame."""
        if event.type == ecodes.EV_ABS:
            if event.code == ecodes.ABS_MT_SLOT:
                self.current_slot = event.value
            elif event.code == ecodes.ABS_MT_TRACKING_ID:
                if event.value >= 0:
                    self.live_slots.add(self.current_slot)
                    self.touch_times[self.current_slot] = time.monotonic()
                    self.touch_start_y[self.current_slot] = None
                else:
                    self.live_slots.discard(self.current_slot)
                    self._drop_slot(self.current_slot)
            elif event.code == ecodes.ABS_MT_POSITION_X:
                self._position(self.current_slot)[0] = event.value
            elif event.code == ecodes.ABS_MT_POSITION_Y:
                position = self._position(self.current_slot)
                position[1] = event.value
                if self.current_slot in self.touch_start_y:
                    if self.touch_start_y[self.current_slot] is None:
                        self.touch_start_y[self.current_slot] = event.value
        return (event.type == ecodes.EV_SYN
                and event.code == ecodes.SYN_REPORT)

    def snapshot(self):
        """Return finger IDs and (pad_x, pad_y, start_y, start_time) points."""
        finger_ids = [slot for slot in sorted(self.live_slots)
                      if slot in self.slot_positions]
        finger_points = [
            (self.slot_positions[slot][0], self.slot_positions[slot][1],
             self.touch_start_y.get(slot), self.touch_times.get(slot))
            for slot in finger_ids
        ]
        return finger_ids, finger_points

    def last_reported_point(self):
        """Position of the slot last touched (for the overlay live marker)."""
        return tuple(self._position(self.current_slot))
