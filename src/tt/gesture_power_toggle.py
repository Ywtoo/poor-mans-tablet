"""On/off gesture (stateless, usable by the watcher when the tablet is OFF):
two fingers anchored in the SAME side band + a third sweeping vertically."""

SIDE_BAND = 0.35     # side band = last 35% of the width on each side
SWIPE_TIME = 2.5     # the third finger must travel within this many seconds
FULL_SWIPE = 0.35    # ... this far (fraction of the height) to toggle
HALF_SWIPE = 0.15    # this far: gesture undecided, other 3-finger uses pause


def _sweep_in_progress(pts, x_axis, y_axis, now, min_travel):
    """True when some finger has swept at least `min_travel` (fraction of the
    pad height, from its touch point) while the other two stay anchored in
    the same side band."""
    if len(pts) != 3:
        return False
    pad_x_range = max(1, x_axis.max - x_axis.min)
    pad_y_range = max(1, y_axis.max - y_axis.min)
    left_edge = x_axis.min + SIDE_BAND * pad_x_range
    right_edge = x_axis.max - SIDE_BAND * pad_x_range
    for sweep_index in range(3):
        anchors = [pts[i] for i in range(3) if i != sweep_index]
        same_side = (all(p[0] < left_edge for p in anchors)
                     or all(p[0] > right_edge for p in anchors))
        if not same_side:
            continue
        x, y, start_y, start_time = pts[sweep_index]
        base_y = start_y if start_y is not None else y
        if (start_time is not None and (now - start_time) <= SWIPE_TIME
                and abs(y - base_y) >= min_travel * pad_y_range):
            return True
    return False


def power_toggle_fires(pts, x_axis, y_axis, now):
    """True when the toggle gesture fires right now."""
    return _sweep_in_progress(pts, x_axis, y_axis, now, FULL_SWIPE)


def power_toggle_pending(pts, x_axis, y_axis, now):
    """True while the sweep is halfway (undecided): other 3-finger gestures
    must wait so a toggle attempt does not also drag the area."""
    return _sweep_in_progress(pts, x_axis, y_axis, now, HALF_SWIPE)
