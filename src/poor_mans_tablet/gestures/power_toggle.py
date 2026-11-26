"""On/off gesture (stateless, usable by the watcher when the tablet is OFF):
two fingers anchored in the SAME side band + a third sweeping vertically."""
from ..core.geometry import axis_range

SIDE_BAND = 0.35     # side band = last 35% of the width on each side
SWIPE_TIME = 2.5     # the third finger must travel within this many seconds
FULL_SWIPE = 0.35    # ... this far (fraction of the height) to toggle
HALF_SWIPE = 0.15    # this far: gesture undecided, other 3-finger uses pause


def _sweep_in_progress(finger_points, x_axis, y_axis, current_time, minimum_travel_fraction):
    """True when some finger has swept at least `min_travel` (fraction of the
    pad height, from its touch point) while the other two stay anchored in
    the same side band."""
    if len(finger_points) != 3:
        return False
    pad_x_range = axis_range(x_axis)
    pad_y_range = axis_range(y_axis)
    left_edge = x_axis.min + SIDE_BAND * pad_x_range
    right_edge = x_axis.max - SIDE_BAND * pad_x_range
    for sweep_index in range(3):
        anchors = [finger_points[finger_index] for finger_index in range(3)
                   if finger_index != sweep_index]
        same_side = (all(anchor_point[0] < left_edge for anchor_point in anchors)
                     or all(anchor_point[0] > right_edge for anchor_point in anchors))
        if not same_side:
            continue
        sweep_x, sweep_y, start_y, start_time = finger_points[sweep_index]
        initial_y = start_y if start_y is not None else sweep_y
        if (start_time is not None and (current_time - start_time) <= SWIPE_TIME
                and abs(sweep_y - initial_y) >= minimum_travel_fraction * pad_y_range):
            return True
    return False


def power_toggle_fires(finger_points, x_axis, y_axis, current_time):
    """True when the toggle gesture fires right now."""
    return _sweep_in_progress(finger_points, x_axis, y_axis, current_time, FULL_SWIPE)


def power_toggle_pending(finger_points, x_axis, y_axis, current_time):
    """True while the sweep is halfway (undecided): other 3-finger gestures
    must wait so a toggle attempt does not also drag the area."""
    return _sweep_in_progress(finger_points, x_axis, y_axis, current_time, HALF_SWIPE)
