"""Auxiliary synthetic devices: a wheel device for scrolling and a keyboard
device for the Ctrl+Z undo pulse."""
import os
from pathlib import Path

from evdev import AbsInfo, UInput, ecodes

WHEEL_UNITS_PER_DETENT = 1800
SCROLL_VERTICAL_SCALE = 5400     # hi-res units per full pad-height sweep
SCROLL_HORIZONTAL_SCALE = 3600   # hi-res units per full pad-width sweep


def _natural_scroll():
    """KWin stores per-device libinput options in kcminputrc sections like
    [Libinput][1267][228][Elan Touchpad] NaturalScroll=true. True = content
    follows the fingers (plasma default); fall back to True when unset."""
    cfg = Path(os.environ.get("XDG_CONFIG_HOME",
                              str(Path.home() / ".config"))) / "kcminputrc"
    try:
        text = cfg.read_text()
    except OSError:
        return True
    natural = True
    for line in text.splitlines():
        low = line.strip().lower()
        if low.startswith("naturalscroll="):
            natural = low.split("=", 1)[1].strip() in ("true", "1", "yes")
    return natural


class SyntheticInput:
    """Synthetic wheel (scroll) + keyboard pulse (Ctrl+Z)."""

    def __init__(self):
        self.natural = _natural_scroll()
        print(f"scroll: {'natural' if self.natural else 'invertido'} "
              "(configuração do sistema)", flush=True)
        scroll_caps = {ecodes.EV_REL: [
            (ecodes.REL_WHEEL, AbsInfo(0, -20, 20, 0, 0, 1)),
            (ecodes.REL_WHEEL_HI_RES, AbsInfo(0, -12000, 12000, 0, 0,
                                              WHEEL_UNITS_PER_DETENT)),
            (ecodes.REL_HWHEEL, AbsInfo(0, -20, 20, 0, 0, 1)),
            (ecodes.REL_HWHEEL_HI_RES, AbsInfo(0, -12000, 12000, 0, 0,
                                               WHEEL_UNITS_PER_DETENT)),
        ]}
        self.scroll_uinput = UInput(scroll_caps,
                                    name="Touchpad-Tablet-Scroll")
        self.keyboard_uinput = UInput(
            {ecodes.EV_KEY: [ecodes.KEY_LEFTCTRL, ecodes.KEY_Z]},
            name="Touchpad-Tablet-Keys")
        self.wheel_accumulator = {"vertical": 0.0, "horizontal": 0.0}

    def _emit_detents(self, axis, key, sign):
        while self.wheel_accumulator[axis] >= WHEEL_UNITS_PER_DETENT:
            self.scroll_uinput.write(ecodes.EV_REL, key, sign)
            self.wheel_accumulator[axis] -= WHEEL_UNITS_PER_DETENT
        while self.wheel_accumulator[axis] <= -WHEEL_UNITS_PER_DETENT:
            self.scroll_uinput.write(ecodes.EV_REL, key, -sign)
            self.wheel_accumulator[axis] += WHEEL_UNITS_PER_DETENT

    def scroll(self, dy_frac, dx_frac):
        """Finger moving down (dy>0): natural = page follows the finger
        (negative wheel), inverted = classic wheel feel. Both axes share the
        system orientation."""
        flip = 1 if self.natural else -1
        vertical = -flip * int(round(dy_frac * SCROLL_VERTICAL_SCALE))
        horizontal = -flip * int(round(dx_frac * SCROLL_HORIZONTAL_SCALE))
        if vertical:
            self.scroll_uinput.write(ecodes.EV_REL,
                                     ecodes.REL_WHEEL_HI_RES, vertical)
            self.wheel_accumulator["vertical"] += vertical
            self._emit_detents("vertical", ecodes.REL_WHEEL, 1)
        if horizontal:
            self.scroll_uinput.write(ecodes.EV_REL,
                                     ecodes.REL_HWHEEL_HI_RES, horizontal)
            self.wheel_accumulator["horizontal"] += horizontal
            self._emit_detents("horizontal", ecodes.REL_HWHEEL, 1)
        if vertical or horizontal:
            self.scroll_uinput.syn()

    def undo(self):
        print("3 fingers: quick tap -> Ctrl+Z", flush=True)
        self.keyboard_uinput.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 1)
        self.keyboard_uinput.write(ecodes.EV_KEY, ecodes.KEY_Z, 1)
        self.keyboard_uinput.syn()
        self.keyboard_uinput.write(ecodes.EV_KEY, ecodes.KEY_Z, 0)
        self.keyboard_uinput.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 0)
        self.keyboard_uinput.syn()

    def reset(self):
        self.wheel_accumulator["vertical"] = 0.0
        self.wheel_accumulator["horizontal"] = 0.0

    def close(self):
        self.scroll_uinput.close()
        self.keyboard_uinput.close()
