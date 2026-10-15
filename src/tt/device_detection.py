"""Hardware identification and detection: which touchpad (name + axis ranges),
screen size, Wayland check (the blue area overlay only makes sense there) and
the mapped-area math that keeps the pad's physical aspect ratio."""
import os
import subprocess
import sys

from .config import OVERLAY, RUN_DIR, refresh_display_env


def find_pad(name_hint):
    """First real multitouch pad whose name contains `name_hint` (lowercase)."""
    from evdev import InputDevice, ecodes, list_devices
    for path in list_devices():
        try:
            device = InputDevice(path)
            has_mt = device.absinfo(ecodes.ABS_MT_POSITION_X) is not None
        except (OSError, KeyError):
            has_mt = False
            device = None
        if device is None:
            continue
        name = device.name.lower()
        if "virtual" not in name and name_hint in name and has_mt:
            return device
        device.close()
    return None


def pad_ranges(device):
    """(x_axis, y_axis) ABS_MT range info of the pad."""
    from evdev import ecodes
    return (device.absinfo(ecodes.ABS_MT_POSITION_X),
            device.absinfo(ecodes.ABS_MT_POSITION_Y))


def screen_size():
    """Screen size in pixels (X11/XWayland); conservative fallback."""
    try:
        import Xlib.display
        display = Xlib.display.Display()
        screen = display.screen()
        return screen.width_in_pixels, screen.height_in_pixels
    except Exception:
        return 1920, 1080


def is_wayland():
    refresh_display_env()
    session = os.environ.get("XDG_SESSION_TYPE", "").lower()
    if session == "wayland":
        return True
    if session == "x11":
        return False
    return bool(os.environ.get("WAYLAND_DISPLAY"))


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


class AreaOverlay:
    """Spawns/kills the blue mapped-area overlay process. Only meaningful on
    Wayland (X11 has no click-through full-screen overlay here: skipped)."""

    def __init__(self, wayland):
        self.wayland = wayland
        self.proc = None

    def _spawn(self):
        if not self.wayland or not OVERLAY.exists() or self.proc is not None:
            return
        try:
            refresh_display_env()
            self.proc = subprocess.Popen(
                [sys.executable, str(OVERLAY)],
                stdout=open(RUN_DIR / "overlay.log", "ab"),
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        except Exception as e:
            print("overlay failed:", e, flush=True)

    def ensure(self):
        if self.proc is not None and self.proc.poll() is not None:
            print("overlay died; respawning", flush=True)
            self.proc = None
        self._spawn()

    def start(self):
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        self._spawn()

    def stop(self):
        if self.proc is not None:
            try:
                self.proc.terminate()
            except Exception:
                pass
