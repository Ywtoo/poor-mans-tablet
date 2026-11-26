"""The mapped-area math, with no hardware and no state in it."""


def fit_to_pad_aspect(area, pad_aspect, screen_width, screen_height):
    """Rectangle (screen fractions) resized to the pad's physical aspect,
    centered on itself and kept inside the screen."""
    center_x = (area["x0"] + area["x1"]) / 2
    center_y = (area["y0"] + area["y1"]) / 2
    width = max(1.0, (area["x1"] - area["x0"]) * screen_width)
    height = max(1.0, (area["y1"] - area["y0"]) * screen_height)
    if width / height > pad_aspect:
        width = height * pad_aspect
    else:
        height = width / pad_aspect
    # A single scale fits both screen dimensions while keeping the aspect;
    # clamping the two sides separately would need a second aspect pass.
    scale = min(1.0, screen_width / width, screen_height / height)
    width_fraction = width * scale / screen_width
    height_fraction = height * scale / screen_height
    center_x = min(max(center_x, width_fraction / 2), 1 - width_fraction / 2)
    center_y = min(max(center_y, height_fraction / 2), 1 - height_fraction / 2)
    return {
        "x0": round(center_x - width_fraction / 2, 4),
        "y0": round(center_y - height_fraction / 2, 4),
        "x1": round(center_x + width_fraction / 2, 4),
        "y1": round(center_y + height_fraction / 2, 4),
    }


def axis_range(axis):
    """Usable size of an evdev axis. Never zero, so callers can divide by it."""
    return max(1, axis.max - axis.min)
