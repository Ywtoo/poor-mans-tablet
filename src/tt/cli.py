"""The user-facing side: what `poor-mans-tablet <action>` does, and every path
that turns the tablet on or off (hotkey, D-Bus, gesture, CLI)."""
import os
import shlex
import signal
import subprocess
import sys
import time

from .settings import (LOG_FILE, RUN_DIR, installed_version, load_cfg,
                       notify, running_pid, save_cfg)


def _needs_sg():
    """True when the pad needs the `input` group and this process is not in it
    yet (nobody logged out after root_setup.sh). No such group = no bridge."""
    try:
        import grp
    except ImportError:
        return False
    try:
        return grp.getgrnam("input").gr_gid not in os.getgroups()
    except KeyError:
        return False


def spawn_serve():
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    log = open(LOG_FILE, "ab")
    me = f"{sys.executable} {os.path.abspath(sys.argv[0])} serve"
    cmd = ["sg", "input", "-c", me] if _needs_sg() else shlex.split(me)
    try:
        subprocess.Popen(cmd, stdout=log, stderr=log, start_new_session=True)
    except Exception as e:
        notify(f"failed to start: {e}")
        return False
    return True


ON_TEXT = ("ON — draw with two quick taps (keep the finger down) "
           "· off: Ctrl+Alt+Shift+T, or 4 fingers")


def toggle():
    pid = running_pid()
    if pid:
        os.kill(pid, signal.SIGTERM)
        notify("OFF — normal touchpad. Back on: Ctrl+Alt+Shift+T or the "
               "3-finger sweep.")
        return
    if spawn_serve():
        notify(ON_TEXT, timeout=3000)


def recalibrate():
    cfg = load_cfg()
    pid = running_pid()
    if pid:
        os.kill(pid, signal.SIGTERM)
        time.sleep(0.5)
    cfg["screen"] = {"x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0}
    cfg["calibrated"] = False
    save_cfg(cfg)
    notify("Area restarts at max size; adjust with the 3-finger "
           "corner-anchor gesture.")


def reselect():
    """Ctrl+Alt+Shift+R: stop (if running) and restart with a reset area."""
    pid = running_pid()
    if pid:
        os.kill(pid, signal.SIGTERM)
        time.sleep(0.5)
    cfg = load_cfg()
    cfg["screen"] = {"x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0}
    cfg["calibrated"] = False
    save_cfg(cfg)
    if spawn_serve():
        notify("AREA RESET — resize/move with 3 fingers: one in a pad "
               "corner, two moving.")


def main(argv=None):
    argv = sys.argv if argv is None else argv
    action = argv[1] if len(argv) > 1 else "toggle"
    if action == "run":
        from .service import run_service
        run_service()
    elif action == "serve":
        from .tablet import serve
        serve()
    elif action == "toggle":
        toggle()
    elif action == "calibrate":
        recalibrate()
    elif action == "reselect":
        reselect()
    elif action == "version":
        print(installed_version())
    elif action == "status":
        pid = running_pid()
        print(f"tablet running pid={pid}" if pid else "tablet stopped")
        sys.exit(0 if pid else 1)
    else:
        print(f"unknown action: {action}", file=sys.stderr)
        sys.exit(2)
