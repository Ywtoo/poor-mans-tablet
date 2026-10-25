"""Coordinate competing gestures for each completed touchpad frame."""
from ..desktop import notify
from ..devices.fingers import TouchFrame
from .power_toggle import power_toggle_fires, power_toggle_pending


class GestureCoordinator:
    """Coordinate gesture ownership and conflicts for each touch frame.

    Recognizers keep their own movement rules. This class decides which ones
    may act on a frame: power/undo before area adjustment with three contacts,
    and the two-finger drawing episode before scroll/zoom.
    """

    def __init__(self, drawing, scroll, resize_move, undo, x_axis, y_axis):
        self.drawing = drawing
        self.scroll = scroll
        self.resize_move = resize_move
        self.undo = undo
        self.x_axis = x_axis
        self.y_axis = y_axis
        self.pad_x_range = max(1, x_axis.max - x_axis.min)

    def process(self, touch_frame, current_time, shift_held=False):
        """Consume the one shared contact snapshot produced by FingerTracker."""
        if not isinstance(touch_frame, TouchFrame):
            raise TypeError("process() expects a TouchFrame")
        return self.frame(touch_frame.contact_ids, touch_frame.points,
                          current_time, shift_held,
                          touch_frame.movement_by_id)

    def frame(self, finger_ids, finger_points, current_time, shift_held=False,
              movement_by_id=None):
        """Dispatch a frame. Return True when the tablet should stop."""
        finger_count = len(finger_points)
        if finger_count >= 4:
            return True
        if finger_count == 3:
            return self._three_fingers(finger_ids, finger_points, current_time,
                                       movement_by_id)

        self.undo.on_finger_count(finger_count, current_time)
        self.resize_move.frame(finger_ids, finger_points, current_time,
                                movement_by_id)
        eraser_pending = self.drawing.frame(
            finger_ids, finger_points, current_time, self.pad_x_range,
            shift_held, movement_by_id)
        if finger_count == 2 and not eraser_pending:
            self.scroll.frame(finger_points, current_time, movement_by_id, finger_ids)
        else:
            self.scroll.reset()
        return False

    def _three_fingers(self, finger_ids, finger_points, current_time,
                       movement_by_id=None):
        self.drawing.on_three_fingers()
        self.scroll.reset()
        self.undo.on_three_fingers(finger_ids, finger_points, current_time,
                                   movement_by_id)
        if power_toggle_fires(finger_points, self.x_axis, self.y_axis, current_time):
            print("3 fingers: side+swipe -> toggle fired", flush=True)
            notify("OFF — normal touchpad")
            return True
        if (power_toggle_pending(finger_points, self.x_axis, self.y_axis, current_time)
                or self.undo.is_pending()):
            self.resize_move.hold()
        else:
            self.resize_move.frame(finger_ids, finger_points, current_time,
                                   movement_by_id)
        return False


# Keep the former name available for existing imports while new code uses the
# role-oriented GestureCoordinator name.
GestureRouter = GestureCoordinator
