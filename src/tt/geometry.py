"""The mapped-area math, with no hardware and no state in it."""


def fit_to_pad_aspect(area, pad_aspect, screen_w, screen_h):
    """Rectangle (screen fractions) resized to the pad's physical aspect,
    centered on itself and kept inside the screen."""
    center_x = (area["x0"] + area["x1"]) / 2
    center_y = (area["y0"] + area["y1"]) / 2
    w_px = max(1.0, (area["x1"] - area["x0"]) * screen_w)
    h_px = max(1.0, (area["y1"] - area["y0"]) * screen_h)
    if w_px / h_px > pad_aspect:
        w_px = h_px * pad_aspect
    else:
        h_px = w_px / pad_aspect
    w_px = min(w_px, float(screen_w))
    h_px = min(h_px, float(screen_h))
    if w_px / h_px > pad_aspect:
        w_px = h_px * pad_aspect
    else:
        h_px = w_px / pad_aspect
    w, h = w_px / screen_w, h_px / screen_h
    center_x = min(max(center_x, w / 2), 1 - w / 2)
    center_y = min(max(center_y, h / 2), 1 - h / 2)
    return {"x0": round(center_x - w / 2, 4), "y0": round(center_y - h / 2, 4),
            "x1": round(center_x + w / 2, 4), "y1": round(center_y + h / 2, 4)}
