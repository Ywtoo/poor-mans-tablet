"""The user-facing side: what `poor-mans-tablet <action>` does, and every path
that turns the tablet on or off (hotkey, D-Bus, gesture, CLI)."""
import os
import shlex
import signal
import subprocess
import sys
import time

from .core.desktop import notify, notify_off, notify_on
from .core.state import installed_version, running_pid
from .core.config import load_cfg, reset_area, save_cfg
from .core.paths import LOG_FILE, RUN_DIR


def _needs_sg():
    """True when the pad needs the `input` group and this process is not in it
    yet (nobody logged out after root_setup.sh). No such group = no bridge."""
    import grp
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
    tablet_pid = running_pid()
    if tablet_pid:
        os.kill(tablet_pid, signal.SIGTERM)
        notify_off()
        return
    if spawn_serve():
        notify_on()


def _reset_area():
    """Stop the active tablet and persist the initial area."""
    tablet_pid = running_pid()
    if tablet_pid:
        os.kill(tablet_pid, signal.SIGTERM)
        time.sleep(0.5)
    config = load_cfg()
    reset_area(config)
    save_cfg(config)


def reselect():
    """Ctrl+Alt+Shift+R: stop (if running) and restart with a reset area."""
    _reset_area()
    if spawn_serve():
        notify("AREA RESET — resize/move with 3 fingers: one in a pad "
               "corner, two moving.")


def update_releases(check_only):
    """Compare with the newest release; install it unless --check was given."""
    from .core.update import (RELEASES_URL, UpdateError, check_releases,
                              download_and_install)
    try:
        info = check_releases()
        if not info["available"]:
            print(f"up to date ({info['current']})")
            return 0
        if check_only or not info["installable"]:
            print(f"{info['latest']} available (current {info['current']})")
            if not info["installable"]:
                print(f"release page: {info['url'] or RELEASES_URL}")
            return 0
        latest = download_and_install(info)
    except (UpdateError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"updated to {latest}")
    return 0


def main(arguments=None):
    arguments = sys.argv if arguments is None else arguments
    action = arguments[1] if len(arguments) > 1 else "toggle"
    if action == "run":
        from .service.service import run_service
        run_service()
    elif action == "serve":
        from .service.session import serve
        serve()
    elif action == "toggle":
        toggle()
    elif action == "reselect":
        reselect()
    elif action == "version":
        print(installed_version())
    elif action == "update":
        raise SystemExit(update_releases("--check" in arguments[2:]))
    else:
        print(f"unknown action: {action}", file=sys.stderr)
        sys.exit(2)
