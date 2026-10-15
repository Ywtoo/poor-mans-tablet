"""On/off gesture (stateless, usable by the watcher when the tablet is OFF):
two fingers anchored in the SAME side band + a third sweeping vertically."""

SIDE_BAND = 0.35    # side band = last 35% of the width on each side
SWIPE3_DIST = 0.35  # third finger travels >= 35% of the height (from touch point)
SWIPE3_TIME = 2.5   # within 2.5 s
PENDING_DIST = 0.15  # halfway: gesture still undecided, other 3-finger uses pause


def swipe3_check(pts, ax, ay, now):
    """True when the toggle gesture fires right now."""
    if len(pts) != 3:
        return False
    xr = max(1, ax.max - ax.min)
    yr = max(1, ay.max - ay.min)
    lo = ax.min + SIDE_BAND * xr
    hi = ax.max - SIDE_BAND * xr
    for s_idx in range(3):
        others = [pts[i] for i in range(3) if i != s_idx]
        if all(p[0] < lo for p in others) or all(p[0] > hi for p in others):
            x, y, dy0, dt0 = pts[s_idx]
            base = dy0 if dy0 is not None else y
            if (dt0 is not None and (now - dt0) <= SWIPE3_TIME
                    and abs(y - base) >= SWIPE3_DIST * yr):
                return True
    return False


def swipe3_pending(pts, ax, ay, now):
    """True while the sweep is halfway (undecided): other 3-finger gestures
    must wait so a toggle attempt does not also drag the area."""
    if len(pts) != 3:
        return False
    xr = max(1, ax.max - ax.min)
    yr = max(1, ay.max - ay.min)
    lo = ax.min + SIDE_BAND * xr
    hi = ax.max - SIDE_BAND * xr
    for s_idx in range(3):
        others = [pts[i] for i in range(3) if i != s_idx]
        if all(p[0] < lo for p in others) or all(p[0] > hi for p in others):
            x, y, dy0, dt0 = pts[s_idx]
            base = dy0 if dy0 is not None else y
            if (dt0 is not None and (now - dt0) <= SWIPE3_TIME
                    and abs(y - base) >= PENDING_DIST * yr):
                return True
    return False
