"""The uinput pointer device we present to the system: absolute pointer
(teleport/absolute positioning) with standard mouse buttons (BTN_LEFT, BTN_RIGHT).
Always stays as an absolute pointer so the system cursor NEVER disappears.
"""
from evdev import AbsInfo, UInput, ecodes

from ..core.config import DEBUG
from ..core.geometry import axis_range


class Pointer:
    """Absolute pointer device. Retains full absolute mapping (teleport)
    across the configured screen area, but presents purely as a pointer/mouse
    so Wayland/KWin never hides the system cursor."""

    def __init__(self, x_axis, y_axis, config, screen_area):
        self.x_axis, self.y_axis = x_axis, y_axis
        self.config, self.screen_area = config, screen_area
        capabilities = {
            ecodes.EV_KEY: [
                ecodes.BTN_LEFT,
                ecodes.BTN_RIGHT,
                ecodes.BTN_MIDDLE,
            ],
            ecodes.EV_ABS: [
                (ecodes.ABS_X, AbsInfo(value=0, min=0, max=32767,
                                       fuzz=0, flat=0, resolution=160)),
                (ecodes.ABS_Y, AbsInfo(value=0, min=0, max=32767,
                                       fuzz=0, flat=0, resolution=160)),
            ],
        }
        # INPUT_PROP_DIRECT (0x01) or INPUT_PROP_POINTER (0x00)
        # By providing BTN_LEFT + ABS_X + ABS_Y, libinput classifies this as absolute pointer.
        self.uinput = UInput(capabilities, name="PoorMans-Tablet-Virtual")
        self.key_events = {ecodes.BTN_LEFT, ecodes.BTN_RIGHT, ecodes.BTN_MIDDLE}
        self._left_down = False
        self._right_down = False

    def map_pos(self, pad_x, pad_y):
        """Pad coordinates -> (uinput X, uinput Y, screen fractions)."""
        pad_fraction_x = max(0.0, min(1.0, (pad_x - self.x_axis.min)
                          / axis_range(self.x_axis)))
        pad_fraction_y = max(0.0, min(1.0, (pad_y - self.y_axis.min)
                          / axis_range(self.y_axis)))
        if self.config["invertX"]:
            pad_fraction_x = 1.0 - pad_fraction_x
        if self.config["invertY"]:
            pad_fraction_y = 1.0 - pad_fraction_y
        area = self.screen_area
        screen_fraction_x = max(
            0.0,
            min(1.0, area["x0"] + pad_fraction_x * (area["x1"] - area["x0"])),
        )
        screen_fraction_y = max(
            0.0,
            min(1.0, area["y0"] + pad_fraction_y * (area["y1"] - area["y0"])),
        )
        return (int(screen_fraction_x * 32767), int(screen_fraction_y * 32767),
                (screen_fraction_x, screen_fraction_y))

    def _emit(self, code, value):
        if DEBUG:
            print("pointer:", hex(code), value, flush=True)
        self.uinput.write(ecodes.EV_KEY if code in self.key_events
                          else ecodes.EV_ABS, code, value)

    def _syn(self):
        self.uinput.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)
        self.uinput.syn()

    def _release_buttons(self):
        changed = False
        if self._left_down:
            self._emit(ecodes.BTN_LEFT, 0)
            self._left_down = False
            changed = True
        if self._right_down:
            self._emit(ecodes.BTN_RIGHT, 0)
            self._right_down = False
            changed = True
        return changed

    def cursor_frame(self, pad_x, pad_y, left=False, right=False):
        """Move the pointer to absolute (x, y) and update button states."""
        pointer_x, pointer_y, _ = self.map_pos(pad_x, pad_y)

        # Update button states on edges
        if left != self._left_down:
            self._emit(ecodes.BTN_LEFT, 1 if left else 0)
            self._left_down = left
        if right != self._right_down:
            self._emit(ecodes.BTN_RIGHT, 1 if right else 0)
            self._right_down = right

        self._emit(ecodes.ABS_X, pointer_x)
        self._emit(ecodes.ABS_Y, pointer_y)
        self._syn()

    def draw_frame(self, pad_x, pad_y, touch, eraser=False):
        """Drawing is simply moving with left button held (or right button if eraser)."""
        if eraser:
            self.cursor_frame(pad_x, pad_y, left=False, right=touch)
        else:
            self.cursor_frame(pad_x, pad_y, left=touch, right=False)

    def hide(self):
        """When fingers lift, release any pressed buttons. Pointer position remains."""
        if self._release_buttons():
            self._syn()

    def close(self):
        self.uinput.close()
