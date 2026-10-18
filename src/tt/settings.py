"""Config, paths and small shared helpers (no hardware imports here)."""
import glob
import json
import os
import subprocess
import sys
import time
from pathlib import Path

CFG_PATH = Path.home() / ".config" / "poor-mans-tablet.json"
RUN_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", f"/tmp/ts-{os.getuid()}")) / "poor-mans-tablet"
PID_FILE = RUN_DIR / "tablet.pid"
CALIB_FILE = RUN_DIR / "calib.json"
LOG_FILE = RUN_DIR / "daemon.log"
OVERLAY = Path(__file__).resolve().parent.parent / "calib_overlay.py"
# install.sh writes this marker next to the package, from `git describe --tags`,
# so `poor-mans-tablet version` reports the code that is installed rather than
# whatever the checkout happens to say.
VERSION_FILE = Path(__file__).resolve().parent / "VERSION"

APP_ID = "io.github.ywtoo.PoorMansTablet"
DEBUG = bool(os.environ.get("TT_DEBUG"))

DEFAULT_CFG = {
    # Empty = detect the touchpad from its capabilities. Set a substring of
    # the device name only if detection picks the wrong node.
    "deviceName": "",
    "screen": {"x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0},
    "invertX": False,
    "invertY": False,
    "calibrated": False,
}
LEGACY_KEYS = ("region",)


def load_cfg():
    cfg = json.loads(json.dumps(DEFAULT_CFG))
    if CFG_PATH.exists():
        try:
            user = json.loads(CFG_PATH.read_text())
            for k in cfg:
                if k == "screen":
                    cfg["screen"].update(user.get("screen", {}))
                elif k in user:
                    cfg[k] = user[k]
        except Exception as e:
            print(f"invalid config: {e}", file=sys.stderr)
    else:
        save_cfg(cfg)
    s = cfg["screen"]
    s["x0"], s["x1"] = min(s["x0"], s["x1"]), max(s["x0"], s["x1"])
    s["y0"], s["y1"] = min(s["y0"], s["y1"]), max(s["y0"], s["y1"])
    return cfg


def save_cfg(cfg):
    cfg = {k: v for k, v in cfg.items() if k not in LEGACY_KEYS}
    CFG_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CFG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2) + "\n")
    tmp.replace(CFG_PATH)


def write_calib(state):
    try:
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        tmp = CALIB_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(state))
        tmp.replace(CALIB_FILE)
    except OSError:
        pass


def refresh_display_env():
    """Re-read DISPLAY/XAUTHORITY/WAYLAND_DISPLAY from the systemd-user manager;
    the service may have started before KDE exported them."""
    try:
        out = subprocess.run(["systemctl", "--user", "show-environment"],
                             capture_output=True, text=True, timeout=3).stdout
        for line in out.splitlines():
            k, sep, v = line.partition("=")
            if sep and k in ("DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY") and v:
                if k == "XAUTHORITY" and not os.path.exists(v):
                    continue
                os.environ[k] = v
    except Exception:
        pass
    if not os.environ.get("DISPLAY"):
        cands = sorted(glob.glob("/tmp/.X11-unix/X*"))
        if cands:
            os.environ["DISPLAY"] = ":" + os.path.basename(cands[-1])[1:]
    xa = os.environ.get("XAUTHORITY")
    if xa and not os.path.exists(xa):
        cands = sorted(glob.glob(f"/run/user/{os.getuid()}/xauth_*"),
                       key=os.path.getmtime, reverse=True)
        if cands:
            os.environ["XAUTHORITY"] = cands[0]
        else:
            del os.environ["XAUTHORITY"]


def notify(msg, title="Drawing tablet", timeout=2000):
    from shutil import which
    if not which("notify-send"):
        return
    subprocess.run(
        ["notify-send", "-a", APP_ID, "-t", str(timeout), title, msg],
        check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def drain(dev):
    while True:
        ev = dev.read_one()
        if ev is None:
            return
        yield ev


def running_pid():
    if not PID_FILE.exists():
        return None
    try:
        pid = int(PID_FILE.read_text().strip())
        os.kill(pid, 0)
        return pid
    except (ValueError, ProcessLookupError, PermissionError, OSError):
        PID_FILE.unlink(missing_ok=True)
        return None


def installed_version():
    """Version of the code actually running: the marker install.sh wrote next
    to the package, or `git describe` when running from a checkout."""
    if VERSION_FILE.exists():
        return VERSION_FILE.read_text().strip()
    root = Path(__file__).resolve().parents[2]
    try:
        described = subprocess.run(
            ["git", "-C", str(root), "describe", "--tags", "--always"],
            capture_output=True, text=True, timeout=2).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        described = ""
    return described or "unknown"


def caps_on():
    """System CapsLock LED (/sys/class/leds/input*::capslock), 0.2s cache."""
    cache = caps_on.__dict__
    now = time.monotonic()
    if now - cache.get("t", -1.0) < 0.2:
        return cache.get("v", False)
    v = False
    for p in glob.glob("/sys/class/leds/input*::capslock/brightness"):
        try:
            if open(p).read().strip() == "1":
                v = True
                break
        except OSError:
            pass
    cache["t"] = now
    cache["v"] = v
    return v
