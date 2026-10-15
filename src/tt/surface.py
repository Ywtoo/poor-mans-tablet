"""What draws on the screen: the virtual tablet (pen / eraser tip / cursor
"mouse" mode) plus auxiliary synthetic devices (wheel for scrolling/zoom,
keyboard pulse for Ctrl+Z)."""
from evdev import AbsInfo, UInput, ecodes

from .config import DEBUG

TOOL_CODES = {
    "pen": ecodes.BTN_TOOL_PEN,
    "rubber": ecodes.BTN_TOOL_RUBBER,
    "mouse": ecodes.BTN_TOOL_MOUSE,
}


class Tablet:
    """Absolute pen device. Tool 'mouse' = the system pointer moves (cursor
    mode of a tablet); 'pen'/'rubber' = drawing / erasing tip."""

    def __init__(self, ax, ay, cfg, scr):
        self.ax, self.ay, self.cfg, self.scr = ax, ay, cfg, scr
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
        self.ui = UInput(caps, name="Touchpad-Tablet-Virtual")
        self.keys = {ecodes.BTN_TOOL_PEN, ecodes.BTN_TOOL_RUBBER,
                     ecodes.BTN_TOOL_MOUSE, ecodes.BTN_STYLUS,
                     ecodes.BTN_TOUCH}
        self.tool = None
        self.touch = False

    def map_pos(self, x, y):
        fx = max(0.0, min(1.0, (x - self.ax.min) / max(1, self.ax.max - self.ax.min)))
        fy = max(0.0, min(1.0, (y - self.ay.min) / max(1, self.ay.max - self.ay.min)))
        if self.cfg["invertX"]:
            fx = 1.0 - fx
        if self.cfg["invertY"]:
            fy = 1.0 - fy
        s = self.scr
        sx = max(0.0, min(1.0, s["x0"] + fx * (s["x1"] - s["x0"])))
        sy = max(0.0, min(1.0, s["y0"] + fy * (s["y1"] - s["y0"])))
        return int(sx * 32767), int(sy * 32767), (sx, sy)

    def _emit(self, code, value):
        if DEBUG:
            print("pen:", hex(code), value, flush=True)
        self.ui.write(ecodes.EV_KEY if code in self.keys else ecodes.EV_ABS,
                      code, value)

    def _syn(self):
        self.ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)
        self.ui.syn()

    def _tool_to(self, name):
        if self.tool == name:
            return
        if self.tool in ("pen", "rubber") and self.touch:
            self._emit(ecodes.BTN_TOUCH, 0)
            self._emit(ecodes.ABS_PRESSURE, 0)
            self.touch = False
        if self.tool is not None:
            self._emit(TOOL_CODES[self.tool], 0)
        if name is not None:
            self._emit(TOOL_CODES[name], 1)
            self._emit(ecodes.ABS_DISTANCE, 0)
        self.tool = name

    def pen_frame(self, x, y, touch, rubber=False):
        px, py, _ = self.map_pos(x, y)
        self._tool_to("rubber" if rubber else "pen")
        if touch != self.touch:
            self._emit(ecodes.BTN_TOUCH, 1 if touch else 0)
            self.touch = touch
        self._emit(ecodes.ABS_X, px)
        self._emit(ecodes.ABS_Y, py)
        self._emit(ecodes.ABS_PRESSURE, 1024 if touch else 0)
        self._syn()

    def hover_frame(self, x, y):
        """One finger not writing: move the real system pointer."""
        px, py, _ = self.map_pos(x, y)
        self._tool_to("mouse")
        self._emit(ecodes.ABS_X, px)
        self._emit(ecodes.ABS_Y, py)
        self._syn()

    def hide(self):
        if self.tool is None:
            return
        if self.tool in ("pen", "rubber") and self.touch:
            self._emit(ecodes.BTN_TOUCH, 0)
            self._emit(ecodes.ABS_PRESSURE, 0)
            self.touch = False
        self._emit(ecodes.ABS_DISTANCE, 1)
        self._emit(TOOL_CODES[self.tool], 0)
        self.tool = None
        self._syn()

    def close(self):
        self.ui.close()


class Synth:
    """Synthetic wheel (scroll/zoom) + keyboard pulse (Ctrl+Z)."""

    def __init__(self):
        scroll_caps = {ecodes.EV_REL: [
            (ecodes.REL_WHEEL, AbsInfo(0, -20, 20, 0, 0, 1)),
            (ecodes.REL_WHEEL_HI_RES, AbsInfo(0, -12000, 12000, 0, 0, 1800)),
            (ecodes.REL_HWHEEL, AbsInfo(0, -20, 20, 0, 0, 1)),
            (ecodes.REL_HWHEEL_HI_RES, AbsInfo(0, -12000, 12000, 0, 0, 1800)),
        ]}
        self.ui_sc = UInput(scroll_caps, name="Touchpad-Tablet-Scroll")
        self.ui_kb = UInput({ecodes.EV_KEY: [ecodes.KEY_LEFTCTRL, ecodes.KEY_Z]},
                           name="Touchpad-Tablet-Keys")
        self.wacc = {"y": 0.0, "x": 0.0}

    def wheel(self, dy_frac, dx_frac):
        """Finger moving down (dy>0) = page goes down (negative wheel)."""
        nh = -int(round(dy_frac * 5400))
        nx = int(round(dx_frac * 3600))
        if nh:
            self.ui_sc.write(ecodes.EV_REL, ecodes.REL_WHEEL_HI_RES, nh)
            self.wacc["y"] += nh
            while self.wacc["y"] >= 1800:
                self.ui_sc.write(ecodes.EV_REL, ecodes.REL_WHEEL, 1)
                self.wacc["y"] -= 1800
            while self.wacc["y"] <= -1800:
                self.ui_sc.write(ecodes.EV_REL, ecodes.REL_WHEEL, -1)
                self.wacc["y"] += 1800
        if nx:
            self.ui_sc.write(ecodes.EV_REL, ecodes.REL_HWHEEL_HI_RES, nx)
            self.wacc["x"] += nx
            while self.wacc["x"] >= 1800:
                self.ui_sc.write(ecodes.EV_REL, ecodes.REL_HWHEEL, 1)
                self.wacc["x"] -= 1800
            while self.wacc["x"] <= -1800:
                self.ui_sc.write(ecodes.EV_REL, ecodes.REL_HWHEEL, -1)
                self.wacc["x"] += 1800
        if nh or nx:
            self.ui_sc.syn()

    def zoom(self, steps):
        if not steps:
            return
        self.ui_kb.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 1)
        self.ui_kb.syn()
        for _ in range(abs(steps)):
            s = 1 if steps > 0 else -1
            self.ui_sc.write(ecodes.EV_REL, ecodes.REL_WHEEL_HI_RES, 1800 * s)
            self.ui_sc.write(ecodes.EV_REL, ecodes.REL_WHEEL, s)
            self.ui_sc.syn()
        self.ui_kb.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 0)
        self.ui_kb.syn()

    def undo(self):
        print("3 fingers: quick tap -> Ctrl+Z", flush=True)
        self.ui_kb.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 1)
        self.ui_kb.write(ecodes.EV_KEY, ecodes.KEY_Z, 1)
        self.ui_kb.syn()
        self.ui_kb.write(ecodes.EV_KEY, ecodes.KEY_Z, 0)
        self.ui_kb.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 0)
        self.ui_kb.syn()

    def reset(self):
        self.wacc["y"] = 0.0
        self.wacc["x"] = 0.0

    def close(self):
        self.ui_sc.close()
        self.ui_kb.close()
