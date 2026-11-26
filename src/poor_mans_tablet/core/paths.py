"""Filesystem locations: the one place that knows where things live.

`APP_ROOT` is `src/` in a checkout and `~/.local/lib/poor-mans-tablet/` when
installed (install.sh copies the package and the bundled art there), so every
other module derives its paths from it instead of walking `__file__` on its own.
"""
import os
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_DIR = APP_ROOT / "poor_mans_tablet"

CFG_PATH = Path.home() / ".config" / "poor-mans-tablet.json"
RUN_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", f"/tmp/ts-{os.getuid()}")) / "poor-mans-tablet"
PID_FILE = RUN_DIR / "tablet.pid"
CALIB_FILE = RUN_DIR / "calib.json"
LOG_FILE = RUN_DIR / "daemon.log"
OVERLAY = PACKAGE_DIR / "ui" / "overlay" / "window.py"
# install.sh writes this marker from `git describe --tags`, so `version` reports
# the code that is installed rather than whatever the checkout happens to say.
VERSION_FILE = PACKAGE_DIR / "VERSION"


def find_asset(name):
    """Bundled art: next to the code when installed, `docs/assets` in a checkout."""
    for candidate in (APP_ROOT / name, APP_ROOT.parent / "docs" / "assets" / name):
        if candidate.exists():
            return candidate
    return None
