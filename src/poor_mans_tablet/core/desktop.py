"""Desktop integration: session environment and user notifications."""
import glob
import os
import subprocess
from shutil import which

from .config import APP_ID, load_cfg


def import_display_env():
    try:
        subprocess.run(
            ["systemctl", "--user", "import-environment",
             "WAYLAND_DISPLAY", "DISPLAY", "XAUTHORITY", "XDG_SESSION_TYPE",
             "XDG_CURRENT_DESKTOP"],
            check=False, capture_output=True, timeout=1,
        )
    except (OSError, subprocess.SubprocessError):
        pass


def refresh_display_env():
    """Re-read DISPLAY/XAUTHORITY/WAYLAND_DISPLAY from the systemd-user manager;
    the service may have started before KDE exported them."""
    try:
        environment_output = subprocess.run(["systemctl", "--user", "show-environment"],
                             capture_output=True, text=True, timeout=1).stdout
        for line in environment_output.splitlines():
            variable_name, separator, variable_value = line.partition("=")
            if (separator and variable_value
                    and variable_name in ("DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY")):
                if variable_name == "XAUTHORITY" and not os.path.exists(variable_value):
                    continue
                os.environ[variable_name] = variable_value
    except (OSError, subprocess.SubprocessError):
        pass
    if not os.environ.get("DISPLAY"):
        candidate_paths = sorted(glob.glob("/tmp/.X11-unix/X*"))
        if candidate_paths:
            os.environ["DISPLAY"] = ":" + os.path.basename(candidate_paths[-1])[1:]
    xauthority_path = os.environ.get("XAUTHORITY")
    if not xauthority_path or not os.path.exists(xauthority_path):
        candidate_paths = sorted(glob.glob(f"/run/user/{os.getuid()}/xauth_*"),
                       key=os.path.getmtime, reverse=True)
        if candidate_paths:
            os.environ["XAUTHORITY"] = candidate_paths[0]
        else:
            os.environ.pop("XAUTHORITY", None)


def notify(message, title="Drawing tablet", timeout=2000):
    if not which("notify-send"):
        return
    subprocess.run(
        ["notify-send", "-a", APP_ID, "-t", str(timeout), title, message],
        check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def notify_on():
    """The tablet is on: how to draw and how to leave."""
    notify(f"ON — draw with two quick taps · off: {load_cfg()['toggleShortcut']} "
           "or 4 fingers", timeout=3000)


def notify_off():
    """The tablet is off, wherever the request came from."""
    notify(f"OFF — normal touchpad. Back on: {load_cfg()['toggleShortcut']} "
           "or the 3-finger sweep.")
