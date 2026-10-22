"""The mapped-area math, with no hardware and no state in it."""


def fit_to_pad_aspect(area, pad_aspect, screen_width, screen_height):
    """Rectangle (screen fractions) resized to the pad's physical aspect,
    centered on itself and kept inside the screen."""
    center_x = (area["x0"] + area["x1"]) / 2
    center_y = (area["y0"] + area["y1"]) / 2
    area_width_pixels = max(1.0, (area["x1"] - area["x0"]) * screen_width)
    area_height_pixels = max(1.0, (area["y1"] - area["y0"]) * screen_height)
    if area_width_pixels / area_height_pixels > pad_aspect:
        area_width_pixels = area_height_pixels * pad_aspect
    else:
        area_height_pixels = area_width_pixels / pad_aspect
    area_width_pixels = min(area_width_pixels, float(screen_width))
    area_height_pixels = min(area_height_pixels, float(screen_height))
    if area_width_pixels / area_height_pixels > pad_aspect:
        area_width_pixels = area_height_pixels * pad_aspect
    else:
        area_height_pixels = area_width_pixels / pad_aspect
    area_width_fraction, area_height_fraction = (
        area_width_pixels / screen_width, area_height_pixels / screen_height)
    center_x = min(max(center_x, area_width_fraction / 2), 1 - area_width_fraction / 2)
    center_y = min(max(center_y, area_height_fraction / 2), 1 - area_height_fraction / 2)
    return {
        "x0": round(center_x - area_width_fraction / 2, 4),
        "y0": round(center_y - area_height_fraction / 2, 4),
        "x1": round(center_x + area_width_fraction / 2, 4),
        "y1": round(center_y + area_height_fraction / 2, 4),
    }
