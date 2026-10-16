"""The uinput pen device we present to the system: absolute tool
'pen' (draw), 'rubber' (erase) and 'mouse' (move the real cursor)."""
from evdev import AbsInfo, UInput, ecodes

from .config import DEBUG

TOOL_CODES = {
    "pen": ecodes.BTN_TOOL_PEN,
    "rubber": ecodes.BTN_TOOL_RUBBER,
    "mouse": ecodes.BTN_TOOL_MOUSE,
}


class VirtualTablet:
    """Absolute pen device. Tool 'mouse' = the system pointer moves (cursor
    mode of a tablet); 'pen'/'rubber' = drawing / erasing tip."""

    def __init__(self, x_axis, y_axis, cfg, screen_area):
        self.x_axis, self.y_axis = x_axis, y_axis
        self.cfg, self.screen_area = cfg, screen_area
        caps = {
            ecodes.EV_KEY: [ecodes.BTN_TOOL_PEN, ecodes.BTN_TOOL_RUBBER,
                            ecodes.BTN_TOOL_MOUSE,
                            ecodes.BTN_STYLUS, ecodes.BTN_TOUCH],
            ecodes.EV_ABS: [
                (ecodes.ABS_X, AbsInfo(value=0, min=0, max=32767,
                                       fuzz=0, flat=0, resolution=160)),
                (ecodes.ABS_Y, AbsInfo(value=0, min=0, max=32767,
                                       fuzz=0, flat=0, resolution=160)),
                (ecodes.ABS_PRESSURE, AbsInfo(value=0, min=0, max=2047,
                                              fuzz=0, flat=0, resolution=8)),
                (ecodes.ABS_DISTANCE, AbsInfo(value=0, min=0, max=1,
                                              fuzz=0, flat=0, resolution=1)),
            ],
        }
        self.uinput = UInput(caps, name="Touchpad-Tablet-Virtual")
        self.key_events = {ecodes.BTN_TOOL_PEN, ecodes.BTN_TOOL_RUBBER,
                           ecodes.BTN_TOOL_MOUSE, ecodes.BTN_STYLUS,
                           ecodes.BTN_TOUCH}
        self.active_tool = None
        self.tip_down = False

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
            print("pen:", hex(code), value, flush=True)
        self.uinput.write(ecodes.EV_KEY if code in self.key_events
                          else ecodes.EV_ABS, code, value)

    def _syn(self):
        self.uinput.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)
        self.uinput.syn()

    def _switch_tool(self, name):
        if self.active_tool == name:
            return
        if self.active_tool in ("pen", "rubber") and self.tip_down:
            self._emit(ecodes.BTN_TOUCH, 0)
            self._emit(ecodes.ABS_PRESSURE, 0)
            self.tip_down = False
        if self.active_tool is not None:
            self._emit(TOOL_CODES[self.active_tool], 0)
        if name is not None:
            self._emit(TOOL_CODES[name], 1)
            self._emit(ecodes.ABS_DISTANCE, 0)
        self.active_tool = name

    def draw_frame(self, x, y, touch, eraser=False):
        """One pen/rubber frame at pad position (x, y)."""
        px, py, _ = self.map_pos(x, y)
        self._switch_tool("rubber" if eraser else "pen")
        if touch != self.tip_down:
            self._emit(ecodes.BTN_TOUCH, 1 if touch else 0)
            self.tip_down = touch
        self._emit(ecodes.ABS_X, px)
        self._emit(ecodes.ABS_Y, py)
        self._emit(ecodes.ABS_PRESSURE, 1024 if touch else 0)
        self._syn()

    def cursor_frame(self, x, y):
        """One finger not writing: move the real system pointer."""
        px, py, _ = self.map_pos(x, y)
        self._switch_tool("mouse")
        self._emit(ecodes.ABS_X, px)
        self._emit(ecodes.ABS_Y, py)
        self._syn()

    def hide(self):
        """Lift the tip / park the pen after all fingers left the pad. The
        mouse tool deliberately NEVER leaves proximity: once it has owned the
        pointer, releasing it makes KWin blank the visible cursor until the
        next touch, and the pointer must stay on screen all the time."""
        if self.active_tool in ("pen", "rubber"):
            if self.tip_down:
                self._emit(ecodes.BTN_TOUCH, 0)
                self._emit(ecodes.ABS_PRESSURE, 0)
                self.tip_down = False
            self._emit(ecodes.ABS_DISTANCE, 1)
            self._emit(TOOL_CODES[self.active_tool], 0)
            self.active_tool = None
            self._switch_tool("mouse")
            self._syn()

    def close(self):
        self.uinput.close()
