"""Driving the installed tablet service: launcher and systemd restart.

The settings window used to orchestrate this itself (stop, wait, restart,
start). Keeping it here means the window only reports success or failure.
"""
import subprocess
import time
from pathlib import Path

from ..core.paths import APP_ROOT
from ..core.state import running_pid


def launcher_path():
    candidates = (APP_ROOT / "bin" / "poor-mans-tablet",
                  Path.home() / ".local/bin/poor-mans-tablet")
    return next((path for path in candidates if path.is_file()), None)


def run_launcher(action):
    executable = launcher_path()
    if executable is None:
        raise RuntimeError("Não encontrei o executável poor-mans-tablet.")
    return subprocess.run([str(executable), action], check=False, timeout=5,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def restart_service():
    """Restart the user unit, leaving the tablet in the state it was.

    A session that is ON is stopped first and started again afterwards; the
    restart alone would leave the old tablet process holding the pad.
    """
    was_active = running_pid() is not None
    if was_active:
        run_launcher("toggle")
        deadline = time.monotonic() + 4
        while running_pid() is not None and time.monotonic() < deadline:
            time.sleep(0.05)
    restarted = subprocess.run(
        ["systemctl", "--user", "restart", "poor-mans-tablet"],
        check=False, timeout=10, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE, text=True)
    if restarted.returncode:
        raise RuntimeError(restarted.stderr.strip()
                           or "Não foi possível reiniciar o serviço.")
    if was_active:
        run_launcher("toggle")

