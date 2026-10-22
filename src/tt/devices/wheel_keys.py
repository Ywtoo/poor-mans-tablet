"""Auxiliary synthetic devices: a wheel device for scrolling and a keyboard
device for the Ctrl+Z undo pulse and pinch zoom (Ctrl+wheel)."""
import os
import subprocess
import time
from pathlib import Path

from evdev import AbsInfo, UInput, ecodes

WHEEL_UNITS_PER_DETENT = 120
# Full Ctrl latch → first wheel beat, so the client sees the modifier.
PINCH_MODIFIER_SETTLE = 0.035
# A pinch episode may keep Ctrl latched at most this long without a new detent.
PINCH_HOLD_TIMEOUT = 0.25
# High resolution wheel scales:
# 120 units = standard 1 discrete wheel notch on modern Wayland/libinput.
# Full sweep across pad height will produce smooth, continuous hi-res units.
SCROLL_VERTICAL_SCALE   = 2400   # hi-res units per full pad-height sweep at 1x
SCROLL_HORIZONTAL_SCALE = 1800   # hi-res units per full pad-width sweep at 1x


def _kde_natural_scroll(device_name=None):
    """KWin stores per-device libinput options in kcminputrc sections like
    [Libinput][1267][228][Elan Touchpad] NaturalScroll=true. Returns None when
    the file or a matching section is absent (i.e. not a KDE session)."""
    config_path = Path(os.environ.get("XDG_CONFIG_HOME",
                              str(Path.home() / ".config"))) / "kcminputrc"
    try:
        text = config_path.read_text()
    except OSError:
        return None
    wanted = (device_name or "").lower()
    section = ""
    match = fallback = None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            parts = [section_part.strip() for section_part in line.strip("[]").split("][")]
            section = parts[-1].lower() if parts else ""
            continue
        if not line.lower().startswith("naturalscroll="):
            continue
        value = line.split("=", 1)[1].strip().lower() in ("true", "1", "yes")
        if wanted and section == wanted:
            match = value
        elif "virtual" not in section:      # never trust our own uinput node
            fallback = value
    return match if match is not None else fallback


def _gsettings_natural_scroll():
    """GSettings-based desktops (GNOME, Cinnamon, ...). None if unavailable —
    which is also the case in a service without a session bus."""
    try:
        settings_output = subprocess.run(["gsettings", "get",
                              "org.gnome.desktop.peripherals.touchpad",
                              "natural-scroll"],
                             capture_output=True, text=True, timeout=2.0).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    value = settings_output.strip().strip("'")
    return True if value == "true" else False if value == "false" else None


def _natural_scroll(device_name=None):
    """Which way the system wants scrolling: True = content follows the
    fingers. Returns (value, source) so the log says where it came from; the
    default when nothing answers is natural, the plasma/gnome default."""
    for source, read in (("kcminputrc",
                          lambda: _kde_natural_scroll(device_name)),
                         ("gsettings", _gsettings_natural_scroll)):
        value = read()
        if value is not None:
            return value, source
    return True, "default"


class WheelKeys:
    """The synthetic wheel (scroll + pinch) and keyboard pulse (Ctrl+Z)."""

    def __init__(self, pad_name=None):
        self.natural, source = _natural_scroll(pad_name)
        print(f"scroll: {'natural' if self.natural else 'inverted'} "
              f"(system setting from {source}; "
              f"pad={pad_name or '?'})", flush=True)
        scroll_caps = {ecodes.EV_REL: [
            (ecodes.REL_WHEEL, AbsInfo(0, -20, 20, 0, 0, 1)),
            (ecodes.REL_WHEEL_HI_RES, AbsInfo(0, -12000, 12000, 0, 0,
                                              WHEEL_UNITS_PER_DETENT)),
            (ecodes.REL_HWHEEL, AbsInfo(0, -20, 20, 0, 0, 1)),
            (ecodes.REL_HWHEEL_HI_RES, AbsInfo(0, -12000, 12000, 0, 0,
                                               WHEEL_UNITS_PER_DETENT)),
        ]}
        self.scroll_uinput = UInput(scroll_caps,
                                    name="PoorMans-Tablet-Scroll")
        self.keyboard_uinput = UInput(
            {ecodes.EV_KEY: [ecodes.KEY_LEFTCTRL, ecodes.KEY_Z]},
            name="PoorMans-Tablet-Keys")
        self.wheel_accumulator = {"vertical": 0.0, "horizontal": 0.0}
        self.ctrl_held = False
        self._last_pinch = 0.0

    def _emit_detents(self, axis, key, sign):
        while self.wheel_accumulator[axis] >= WHEEL_UNITS_PER_DETENT:
            self.scroll_uinput.write(ecodes.EV_REL, key, sign)
            self.wheel_accumulator[axis] -= WHEEL_UNITS_PER_DETENT
        while self.wheel_accumulator[axis] <= -WHEEL_UNITS_PER_DETENT:
            self.scroll_uinput.write(ecodes.EV_REL, key, -sign)
            self.wheel_accumulator[axis] += WHEEL_UNITS_PER_DETENT

    def scroll(self, vertical_fraction, horizontal_fraction):
        """Finger moving down (dy>0): natural = page follows the finger
        (positive wheel), inverted = classic wheel feel."""
        flip = 1 if self.natural else -1
        vertical = flip * int(round(vertical_fraction * SCROLL_VERTICAL_SCALE))
        # REL_HWHEEL has the opposite sign convention from REL_WHEEL: positive
        # scrolls the viewport right (content left), so swipe-right needs a
        # negative value for content to follow the finger.
        horizontal = -flip * int(round(horizontal_fraction * SCROLL_HORIZONTAL_SCALE))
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

    def pinch(self, direction):
        """Pinch in (direction=-1) or out (+1): Ctrl + one scroll detent.

        Ctrl stays latched for the whole pinch episode and we wait one beat
        after latching it: Wayland clients get modifier state through an
        asynchronous wl_keyboard.modifiers event, so a wheel emitted in the
        same microsecond as the keypress is still seen as a plain scroll and
        browser PDF viewers ignore it instead of zooming."""
        current_time = time.monotonic()
        if self.ctrl_held and current_time - self._last_pinch > PINCH_HOLD_TIMEOUT:
            self.release_pinch()
        if not self.ctrl_held:
            self.keyboard_uinput.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 1)
            self.keyboard_uinput.syn()
            self.ctrl_held = True
            time.sleep(PINCH_MODIFIER_SETTLE)
        self.scroll_uinput.write(ecodes.EV_REL, ecodes.REL_WHEEL, direction)
        self.scroll_uinput.write(ecodes.EV_REL, ecodes.REL_WHEEL_HI_RES,
                                 direction * WHEEL_UNITS_PER_DETENT)
        self.scroll_uinput.syn()
        self._last_pinch = current_time

    def release_pinch(self):
        if self.ctrl_held:
            self.keyboard_uinput.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 0)
            self.keyboard_uinput.syn()
            self.ctrl_held = False

    def reset(self):
        self.release_pinch()
        self.wheel_accumulator["vertical"] = 0.0
        self.wheel_accumulator["horizontal"] = 0.0

    def close(self):
        self.release_pinch()
        self.scroll_uinput.close()
        self.keyboard_uinput.close()
