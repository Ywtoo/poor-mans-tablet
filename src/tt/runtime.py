"""Runtime files, process status and the installed version marker."""
import json
import os
import subprocess
from pathlib import Path

from .settings import CALIB_FILE, PID_FILE, RUN_DIR, VERSION_FILE


def write_calib(state):
    try:
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        temporary_path = CALIB_FILE.with_suffix(".tmp")
        temporary_path.write_text(json.dumps(state))
        temporary_path.replace(CALIB_FILE)
    except OSError:
        pass


def running_pid():
    if not PID_FILE.exists():
        return None
    try:
        tablet_pid = int(PID_FILE.read_text().strip())
        os.kill(tablet_pid, 0)
        return tablet_pid
    except (ValueError, ProcessLookupError, PermissionError, OSError):
        PID_FILE.unlink(missing_ok=True)
        return None


def installed_version():
    """Version of the code actually running: the marker install.sh wrote next
    to the package, or `git describe` when running from a checkout."""
    if VERSION_FILE.exists():
        return VERSION_FILE.read_text().strip()
    project_root = Path(__file__).resolve().parents[2]
    try:
        git_version = subprocess.run(
            ["git", "-C", str(project_root), "describe", "--tags", "--always"],
            capture_output=True, text=True, timeout=2).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        git_version = ""
    return git_version or "unknown"
