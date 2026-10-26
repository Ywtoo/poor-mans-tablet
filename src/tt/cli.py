"""The user-facing side: what `poor-mans-tablet <action>` does, and every path
that turns the tablet on or off (hotkey, D-Bus, gesture, CLI)."""
import os
import shlex
import signal
import subprocess
import sys
import time

from .desktop import notify
from .runtime import installed_version, running_pid
from .settings import LOG_FILE, RUN_DIR, load_cfg, save_cfg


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
    serve_command = f"{sys.executable} {os.path.abspath(sys.argv[0])} serve"
    command = ["sg", "input", "-c", serve_command] if _needs_sg() else shlex.split(serve_command)
    try:
        with open(LOG_FILE, "ab") as log_file:
            subprocess.Popen(command, stdout=log_file, stderr=log_file, start_new_session=True)
    except Exception as error:
        notify(f"failed to start: {error}")
        return False
    return True


def toggle():
    toggle_shortcut = load_cfg().get("toggleShortcut", "Ctrl+Alt+Shift+T")
    tablet_pid = running_pid()
    if tablet_pid:
        os.kill(tablet_pid, signal.SIGTERM)
        notify(f"OFF — normal touchpad. Back on: {toggle_shortcut} "
               "or the 3-finger sweep.")
        return
    if spawn_serve():
        notify(f"ON — draw with two quick taps · off: {toggle_shortcut} "
               "or 4 fingers", timeout=3000)


def _reset_area():
    """Stop the active tablet and persist the initial area."""
    tablet_pid = running_pid()
    if tablet_pid:
        os.kill(tablet_pid, signal.SIGTERM)
        time.sleep(0.5)
    config = load_cfg()
    config["screen"] = {"x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0}
    config["fitAspect"] = False
    config["calibrated"] = False
    save_cfg(config)


def reselect():
    """Ctrl+Alt+Shift+R: stop (if running) and restart with a reset area."""
    _reset_area()
    if spawn_serve():
        notify("AREA RESET — resize/move with 3 fingers: one in a pad "
               "corner, two moving.")


def main(arguments=None):
    arguments = sys.argv if arguments is None else arguments
    action = arguments[1] if len(arguments) > 1 else "toggle"
    if action == "run":
        from .service import run_service
        run_service()
    elif action == "serve":
        from .tablet import serve
        serve()
    elif action == "toggle":
        toggle()
    elif action == "reselect":
        reselect()
    elif action == "version":
        print(installed_version())
    else:
        print(f"unknown action: {action}", file=sys.stderr)
        sys.exit(2)
