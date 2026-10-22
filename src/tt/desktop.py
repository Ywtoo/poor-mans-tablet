"""Desktop integration: session environment and user notifications."""
import glob
import os
import subprocess

from .settings import APP_ID


def import_display_env():
    try:
        subprocess.run(
            ["systemctl", "--user", "import-environment",
             "WAYLAND_DISPLAY", "DISPLAY", "XAUTHORITY", "XDG_SESSION_TYPE",
             "XDG_CURRENT_DESKTOP"],
            check=False, capture_output=True, timeout=5,
        )
    except Exception:
        pass


def refresh_display_env():
    """Re-read DISPLAY/XAUTHORITY/WAYLAND_DISPLAY from the systemd-user manager;
    the service may have started before KDE exported them."""
    try:
        environment_output = subprocess.run(["systemctl", "--user", "show-environment"],
                             capture_output=True, text=True, timeout=3).stdout
        for line in environment_output.splitlines():
            variable_name, separator, variable_value = line.partition("=")
            if (separator and variable_value
                    and variable_name in ("DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY")):
                if variable_name == "XAUTHORITY" and not os.path.exists(variable_value):
                    continue
                os.environ[variable_name] = variable_value
    except Exception:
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
    from shutil import which
    if not which("notify-send"):
        return
    subprocess.run(
        ["notify-send", "-a", APP_ID, "-t", str(timeout), title, message],
        check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
