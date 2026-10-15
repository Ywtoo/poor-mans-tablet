"""Entry/backend detection: which touchpad (name, ranges), screen size and
limits, Wayland check, mapped-area math, and the blue-area overlay (Wayland
only — without a compositor that supports overlays we just skip it)."""
import os
import subprocess
import sys
from pathlib import Path

from .config import (DEBUG, LOG_FILE, OVERLAY, RUN_DIR, notify,
                     refresh_display_env)

PACKAGE_PARENT = Path(__file__).resolve().parent.parent


def find_pad(hint):
    """First real multitouch pad whose name contains `hint` (lowercase)."""
    from evdev import InputDevice, ecodes, list_devices
    for path in list_devices():
        try:
            d = InputDevice(path)
            ok = d.absinfo(ecodes.ABS_MT_POSITION_X) is not None
        except (OSError, KeyError):
            ok = False
            d = None
        if d is None:
            continue
        name = d.name.lower()
        if "virtual" not in name and hint in name and ok:
            return d
        d.close()
    return None


def pad_ranges(dev):
    from evdev import ecodes
    ax = dev.absinfo(ecodes.ABS_MT_POSITION_X)
    ay = dev.absinfo(ecodes.ABS_MT_POSITION_Y)
    return ax, ay


def screen_size():
    try:
        import Xlib.display
        d = Xlib.display.Display()
        s = d.screen()
        return s.width_in_pixels, s.height_in_pixels
    except Exception:
        return 1920, 1080


def is_wayland():
    refresh_display_env()
    sess = os.environ.get("XDG_SESSION_TYPE", "").lower()
    if sess == "wayland":
        return True
    if sess == "x11":
        return False
    return bool(os.environ.get("WAYLAND_DISPLAY"))


def fix_ar(s, pad_ar, sw, sh):
    """Rectangle (screen fractions) with the pad's physical aspect, centered
    and kept inside the screen."""
    ccx = (s["x0"] + s["x1"]) / 2
    ccy = (s["y0"] + s["y1"]) / 2
    w_px = max(1.0, (s["x1"] - s["x0"]) * sw)
    h_px = max(1.0, (s["y1"] - s["y0"]) * sh)
    if w_px / h_px > pad_ar:
        w_px = h_px * pad_ar
    else:
        h_px = w_px / pad_ar
    w_px = min(w_px, float(sw))
    h_px = min(h_px, float(sh))
    if w_px / h_px > pad_ar:
        w_px = h_px * pad_ar
    else:
        h_px = w_px / pad_ar
    w, h = w_px / sw, h_px / sh
    ccx = min(max(ccx, w / 2), 1 - w / 2)
    ccy = min(max(ccy, h / 2), 1 - h / 2)
    return {"x0": round(ccx - w / 2, 4), "y0": round(ccy - h / 2, 4),
            "x1": round(ccx + w / 2, 4), "y1": round(ccy + h / 2, 4)}


class Overlay:
    """Blue mapped-area overlay; only meaningful on Wayland (X11 has no
    click-through full-screen overlay here, so we skip it)."""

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
