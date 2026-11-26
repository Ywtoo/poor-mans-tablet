"""Coordinate competing gestures for each completed touchpad frame."""
from ..core.desktop import notify_off
from ..core.geometry import axis_range
from ..devices.fingers import TouchFrame
from .power_toggle import power_toggle_fires, power_toggle_pending


class GestureCoordinator:
    """Coordinate gesture ownership and conflicts for each touch frame.

    Recognizers keep their own movement rules. This class decides which ones
    may act on a frame: power/undo before area adjustment with three contacts,
    and the one-finger drawing episode before scroll/zoom.
    """

    def __init__(self, drawing, scroll, resize_move, undo, x_axis, y_axis,
                 wheel=None):
        self.drawing = drawing
        self.scroll = scroll
        self.resize_move = resize_move
        self.undo = undo
        self.wheel = wheel
        self.x_axis = x_axis
        self.y_axis = y_axis
        self.pad_x_range = axis_range(x_axis)
        self.write_lock_draining = False

    @property
    def write_lock_contact_id(self):
        """The drawing recognizer owns the contact; this layer enforces it."""
        return self.drawing.write_lock_contact_id

    @property
    def write_lock_drains_contacts(self):
        """Whether contacts left after the owner lifts stay suppressed."""
        return self.drawing.write_lock_drains_contacts

    def process(self, touch_frame, current_time):
        """Consume the one shared contact snapshot produced by FingerTracker."""
        if not isinstance(touch_frame, TouchFrame):
            raise TypeError("process() expects a TouchFrame")
        return self.frame(touch_frame.contact_ids, touch_frame.points,
                          current_time, touch_frame.movement_by_id)

    def frame(self, finger_ids, finger_points, current_time, movement_by_id=None):
        """Dispatch a frame. Return True when the tablet should stop."""
        finger_count = len(finger_points)

        # During a one-finger writing lock, keep ownership with the initiating
        # contact. Extra contacts (including palms) cannot become gestures.
        # Once the owner lifts, discard the rest of that episode until all
        # contacts are up, so a palm cannot turn into a scroll or emergency stop.
        owner_contact_id = self.write_lock_contact_id
        if owner_contact_id is not None:
            if owner_contact_id in finger_ids:
                index = finger_ids.index(owner_contact_id)
                contact_id = finger_ids[index]
                movement = ({contact_id: movement_by_id[contact_id]}
                            if movement_by_id and contact_id in movement_by_id
                            else None)
                self.scroll.reset()
                self.drawing.frame(
                    [contact_id], [finger_points[index]], current_time,
                    self.pad_x_range, movement)
                return False
            self.write_lock_draining = (self.write_lock_drains_contacts
                                        and finger_count > 0)
            self.scroll.reset()
            if self.write_lock_draining:
                self.drawing.frame([], [], current_time, self.pad_x_range,
                                   None)
                return False
        elif self.write_lock_draining:
            if finger_count:
                return False
            self.write_lock_draining = False

        if finger_count >= 4:
            return True
        if finger_count == 3:
            return self._three_fingers(finger_ids, finger_points, current_time,
                                       movement_by_id)

        self.undo.on_finger_count(finger_count, current_time)
        # The wheel needs both contacts: an anchor in a corner and a selector
        # near the centre. Three fingers are the area/undo/power gestures.
        if self.wheel is not None and finger_count <= 2:
            if self.wheel.frame(finger_ids, finger_points, current_time):
                self.drawing.cancel()
                self.scroll.reset()
                return False
        self.resize_move.frame(finger_ids, finger_points, current_time,
                               movement_by_id)
        if finger_count != 2:
            # Release synthetic scroll keys before the next pointer/stroke.
            self.scroll.reset()
        self.drawing.frame(finger_ids, finger_points, current_time,
                           self.pad_x_range, movement_by_id)
        if finger_count == 2:
            # A pair the wheel is still identifying must not zoom or scroll: its
            # selector moving near the centre looks like a pinch.
            allow_zoom = self.wheel is None or not self.wheel.identifying
            self.scroll.frame(finger_points, current_time, movement_by_id,
                              finger_ids, allow_zoom=allow_zoom)
        return False

    def _three_fingers(self, finger_ids, finger_points, current_time,
                       movement_by_id=None):
        if self.wheel is not None:
            self.wheel.reset()
        self.drawing.on_three_fingers()
        self.scroll.reset()
        self.undo.on_three_fingers(finger_ids, finger_points, current_time,
                                   movement_by_id)
        if power_toggle_fires(finger_points, self.x_axis, self.y_axis, current_time):
            print("3 fingers: side+swipe -> toggle fired", flush=True)
            notify_off()
            return True
        if (power_toggle_pending(finger_points, self.x_axis, self.y_axis, current_time)
                or self.undo.is_pending()):
            self.resize_move.hold()
        else:
            self.resize_move.frame(finger_ids, finger_points, current_time,
                                   movement_by_id)
        return False
