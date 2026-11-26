"""Synthetic wheel and keyboard devices for scroll, zoom and shortcut output."""
import os
import subprocess
import time
from pathlib import Path

from evdev import AbsInfo, UInput, ecodes

from .shortcuts import MODIFIER_KEYS, parse_shortcut
from ..core.config import PHOTOSHOP_NAVIGATION, normalize_scroll_sensitivity

WHEEL_UNITS_PER_DETENT = 120
# Full modifier latch → first wheel beat, so the client sees the modifier.
PINCH_MODIFIER_SETTLE = 0.035
# A pinch may keep its modifier latched at most this long without a new detent.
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
                             capture_output=True, text=True, timeout=0.75).stdout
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
    """The synthetic wheel and keyboard used by scroll, zoom and undo."""

    def __init__(self, pad_name=None, undo_shortcut="Ctrl+Z", zoom_modifier="Alt",
                 scroll_options=None, wheel_shortcuts=()):
        self.natural, source = _natural_scroll(pad_name)
        print(f"scroll: {'natural' if self.natural else 'inverted'} "
              f"(system setting from {source}; "
              f"pad={pad_name or '?'})", flush=True)
        self.scroll_uinput = UInput(self._scroll_capabilities(),
                                    name="PoorMans-Tablet-Scroll")
        self.undo_keys = self._safe_shortcut(
            undo_shortcut, (ecodes.KEY_LEFTCTRL, ecodes.KEY_Z), True)
        self.zoom_keys = self._zoom_keys(zoom_modifier)
        self._load_scroll_options(scroll_options)
        self.wheel_shortcuts = self._parse_wheel_shortcuts(wheel_shortcuts)
        self.keyboard_uinput = self._keyboard_device()
        self.wheel_accumulator = {"vertical": 0.0, "horizontal": 0.0}
        self.zoom_held = False
        self._last_pinch = 0.0

    @staticmethod
    def _scroll_capabilities():
        return {ecodes.EV_REL: [
            (ecodes.REL_WHEEL, AbsInfo(0, -20, 20, 0, 0, 1)),
            (ecodes.REL_WHEEL_HI_RES, AbsInfo(0, -12000, 12000, 0, 0,
                                              WHEEL_UNITS_PER_DETENT)),
            (ecodes.REL_HWHEEL, AbsInfo(0, -20, 20, 0, 0, 1)),
            (ecodes.REL_HWHEEL_HI_RES, AbsInfo(0, -12000, 12000, 0, 0,
                                               WHEEL_UNITS_PER_DETENT)),
        ]}

    def _zoom_keys(self, zoom_modifier):
        zoom_keys = self._safe_shortcut(zoom_modifier, (ecodes.KEY_LEFTALT,))
        if not zoom_keys or not all(key in MODIFIER_KEYS for key in zoom_keys):
            return (ecodes.KEY_LEFTALT,)
        return zoom_keys

    def _load_scroll_options(self, options):
        options = options or {}
        self.scroll_modifiers = {
            axis: self._safe_shortcut(
                options.get(f"scroll{axis.title()}Modifier",
                            PHOTOSHOP_NAVIGATION[f"scroll{axis.title()}Modifier"]), ())
            for axis in ("vertical", "horizontal")
        }
        self.scroll_sensitivity = {
            axis: normalize_scroll_sensitivity(
                options.get(f"scroll{axis.title()}Sensitivity", 1))
            for axis in ("vertical", "horizontal")
        }
        self.scroll_wheel_axes = {
            axis: options.get(f"scroll{axis.title()}Wheel",
                              PHOTOSHOP_NAVIGATION[f"scroll{axis.title()}Wheel"])
            for axis in ("vertical", "horizontal")
        }
        self.scroll_keys_held = ()

    @staticmethod
    def _parse_wheel_shortcuts(shortcuts):
        # The wheel can send any configured chord, so those keys have to be
        # declared on the virtual keyboard up front.
        parsed = {}
        for shortcut in shortcuts:
            if not shortcut:
                continue
            try:
                parsed[shortcut] = parse_shortcut(shortcut, require_action_key=True)
            except ValueError as error:
                print(f"wheel: ignoring shortcut {shortcut!r} ({error})", flush=True)
        return parsed

    def _keyboard_device(self):
        keyboard_keys = {
            *self.undo_keys, *self.zoom_keys,
            *self.scroll_modifiers["vertical"],
            *self.scroll_modifiers["horizontal"],
            *(code for keys in self.wheel_shortcuts.values() for code in keys),
        }
        return UInput({ecodes.EV_KEY: sorted(keyboard_keys)},
                      name="PoorMans-Tablet-Keys")

    @staticmethod
    def _safe_shortcut(shortcut, fallback, require_action_key=False):
        if not shortcut and not fallback:
            return ()
        try:
            return parse_shortcut(shortcut, require_action_key=require_action_key)
        except ValueError as error:
            if shortcut:
                print(f"invalid shortcut ({error}); using default", flush=True)
            return fallback

    def _send_shortcut(self, key_codes):
        self.release_scroll()
        self.release_pinch()
        for key_code in key_codes:
            self.keyboard_uinput.write(ecodes.EV_KEY, key_code, 1)
        self.keyboard_uinput.syn()
        for key_code in reversed(key_codes):
            self.keyboard_uinput.write(ecodes.EV_KEY, key_code, 0)
        self.keyboard_uinput.syn()

    def undo(self):
        print(f"3 fingers: quick tap -> {self.undo_keys}", flush=True)
        self._send_shortcut(self.undo_keys)

    def press(self, shortcut):
        """Send one wheel shortcut: keys only, never wheel events."""
        key_codes = self.wheel_shortcuts.get(shortcut)
        if not key_codes:
            print(f"wheel: {shortcut!r} is not a usable shortcut", flush=True)
            return False
        self._send_shortcut(key_codes)
        return True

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
        vertical = flip * int(round(vertical_fraction * SCROLL_VERTICAL_SCALE
                                    * self.scroll_sensitivity["vertical"]))
        horizontal = flip * int(round(horizontal_fraction * SCROLL_HORIZONTAL_SCALE
                                       * self.scroll_sensitivity["horizontal"]))
        if not vertical and not horizontal:
            return
        self.release_pinch()
        for axis, amount in (("vertical", vertical), ("horizontal", horizontal)):
            if not amount:
                continue
            if self.scroll_wheel_axes[axis] == "horizontal":
                # Native horizontal wheel events have the opposite sign.
                amount = -amount
                high_res, discrete = ecodes.REL_HWHEEL_HI_RES, ecodes.REL_HWHEEL
            else:
                high_res, discrete = ecodes.REL_WHEEL_HI_RES, ecodes.REL_WHEEL
            keys = self.scroll_modifiers[axis]
            if keys != self.scroll_keys_held:
                self.release_scroll()
                for code in keys:
                    self.keyboard_uinput.write(ecodes.EV_KEY, code, 1)
                if keys:
                    self.keyboard_uinput.syn()
                    time.sleep(PINCH_MODIFIER_SETTLE)
                self.scroll_keys_held = keys
            self.scroll_uinput.write(ecodes.EV_REL, high_res, amount)
            self.wheel_accumulator[axis] += amount
            self._emit_detents(axis, discrete, 1)
            self.scroll_uinput.syn()

    def release_scroll(self):
        if self.scroll_keys_held:
            for code in reversed(self.scroll_keys_held):
                self.keyboard_uinput.write(ecodes.EV_KEY, code, 0)
            self.keyboard_uinput.syn()
            self.scroll_keys_held = ()

    def pinch(self, direction):
        """Pinch in (-1) or out (+1): the configured modifier + one detent.

        The configured modifier chord stays latched for the pinch episode and
        we wait one beat
        after latching it: Wayland clients get modifier state through an
        asynchronous wl_keyboard.modifiers event, so a wheel emitted in the
        same microsecond as the keypress is still seen as a plain scroll and
        browser PDF viewers ignore it instead of zooming."""
        self.release_scroll()
        current_time = time.monotonic()
        if self.zoom_held and current_time - self._last_pinch > PINCH_HOLD_TIMEOUT:
            self.release_pinch()
        if not self.zoom_held:
            for key_code in self.zoom_keys:
                self.keyboard_uinput.write(ecodes.EV_KEY, key_code, 1)
            self.keyboard_uinput.syn()
            self.zoom_held = True
            time.sleep(PINCH_MODIFIER_SETTLE)
        self.scroll_uinput.write(ecodes.EV_REL, ecodes.REL_WHEEL, direction)
        self.scroll_uinput.write(ecodes.EV_REL, ecodes.REL_WHEEL_HI_RES,
                                 direction * WHEEL_UNITS_PER_DETENT)
        self.scroll_uinput.syn()
        self._last_pinch = current_time

    def release_pinch(self):
        if self.zoom_held:
            for key_code in reversed(self.zoom_keys):
                self.keyboard_uinput.write(ecodes.EV_KEY, key_code, 0)
            self.keyboard_uinput.syn()
            self.zoom_held = False

    def reset(self):
        self.release_scroll()
        self.release_pinch()
        self.wheel_accumulator["vertical"] = 0.0
        self.wheel_accumulator["horizontal"] = 0.0

    def close(self):
        self.release_scroll()
        self.release_pinch()
        self.scroll_uinput.close()
        self.keyboard_uinput.close()
