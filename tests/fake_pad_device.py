"""Capabilities shared by the two manual fake pads."""
from evdev import AbsInfo, ecodes

BASE_KEYS = [ecodes.BTN_TOOL_FINGER, ecodes.BTN_TOOL_DOUBLETAP,
             ecodes.BTN_TOOL_TRIPLETAP]
BASE_AXES = [
    (ecodes.ABS_MT_SLOT, AbsInfo(0, 0, 4, 0, 0, 0)),
    (ecodes.ABS_MT_TRACKING_ID, AbsInfo(0, 0, 255, 0, 0, 0)),
    (ecodes.ABS_MT_POSITION_X, AbsInfo(0, 0, 3209, 0, 0, 31)),
    (ecodes.ABS_MT_POSITION_Y, AbsInfo(0, 0, 2097, 0, 0, 31)),
]


def capabilities(extra_keys=(), pressure=False):
    axes = list(BASE_AXES)
    if pressure:
        axes.append((ecodes.ABS_MT_PRESSURE, AbsInfo(0, 0, 255, 0, 0, 0)))
    return {ecodes.EV_KEY: [*extra_keys, *BASE_KEYS], ecodes.EV_ABS: axes}
