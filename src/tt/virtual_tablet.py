"""The uinput pointer device we present to the system: absolute pointer
(teleport/absolute positioning) with standard mouse buttons (BTN_LEFT, BTN_RIGHT).
Always stays as an absolute pointer so the system cursor NEVER disappears.
"""
from evdev import AbsInfo, UInput, ecodes

from .config import DEBUG


class VirtualTablet:
    """Absolute pointer device. Retains full absolute mapping (teleport)
    across the configured screen area, but presents purely as a pointer/mouse
    so Wayland/KWin never hides the system cursor."""

    def __init__(self, x_axis, y_axis, cfg, screen_area, screen_size=(1366, 768)):
        self.x_axis, self.y_axis = x_axis, y_axis
        self.cfg, self.screen_area = cfg, screen_area
        self.screen_w, self.screen_h = screen_size
        caps = {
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
        self.uinput = UInput(caps, name="Touchpad-Tablet-Virtual")
        self.key_events = {ecodes.BTN_LEFT, ecodes.BTN_RIGHT, ecodes.BTN_MIDDLE}
        self.last_px = 0
        self.last_py = 0
        self._left_down = False
        self._right_down = False

    def map_pos(self, x, y):
        """Pad coordinates -> (uinput X, uinput Y, screen fractions)."""
        fx = max(0.0, min(1.0, (x - self.x_axis.min)
                          / max(1, self.x_axis.max - self.x_axis.min)))
        fy = max(0.0, min(1.0, (y - self.y_axis.min)
                          / max(1, self.y_axis.max - self.y_axis.min)))
        if self.cfg["invertX"]:
            fx = 1.0 - fx
        if self.cfg["invertY"]:
            fy = 1.0 - fy
        area = self.screen_area
        sx = max(0.0, min(1.0, area["x0"] + fx * (area["x1"] - area["x0"])))
        sy = max(0.0, min(1.0, area["y0"] + fy * (area["y1"] - area["y0"])))
        return int(sx * 32767), int(sy * 32767), (sx, sy)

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

    def cursor_frame(self, x, y, left=False, right=False):
        """Move the pointer to absolute (x, y) and update button states."""
        px, py, _ = self.map_pos(x, y)
        self.last_px, self.last_py = px, py

        # Update button states on edges
        if left != self._left_down:
            self._emit(ecodes.BTN_LEFT, 1 if left else 0)
            self._left_down = left
        if right != self._right_down:
            self._emit(ecodes.BTN_RIGHT, 1 if right else 0)
            self._right_down = right

        self._emit(ecodes.ABS_X, px)
        self._emit(ecodes.ABS_Y, py)
        self._syn()

    def draw_frame(self, x, y, touch, eraser=False):
        """Drawing is simply moving with left button held (or right button if eraser)."""
        if eraser:
            self.cursor_frame(x, y, left=False, right=touch)
        else:
            self.cursor_frame(x, y, left=touch, right=False)

    def hide(self):
        """When fingers lift, release any pressed buttons. Pointer position remains."""
        if self._release_buttons():
            self._syn()

    def close(self):
        self.uinput.close()
