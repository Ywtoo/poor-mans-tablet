"""Spawning and supervising the blue area-guide process."""
import os
import subprocess
import sys

from ...core.paths import APP_ROOT, OVERLAY, RUN_DIR


class AreaOverlay:
    """The overlay is a plain X11 window (click-through through the SHAPE
    extension), so it appears on an X11 session and on Wayland through
    XWayland. Where there is no X connection at all it gives up after a few
    tries instead of respawning forever."""

    MAX_CRASHES = 3

    def __init__(self):
        self.proc = None
        self.crashes = 0

    def _spawn(self):
        if (self.proc is not None or self.crashes >= self.MAX_CRASHES
                or not OVERLAY.exists()):
            return
        environment = dict(os.environ)
        # `python -m` needs the directory that holds the package; the daemon may
        # have been started by systemd, whose PYTHONPATH is not the checkout's.
        environment["PYTHONPATH"] = os.pathsep.join(
            [str(APP_ROOT), *filter(None, [os.environ.get("PYTHONPATH")])])
        try:
            with open(RUN_DIR / "overlay.log", "ab") as log:
                self.proc = subprocess.Popen(
                    [sys.executable, "-m", "poor_mans_tablet.ui.overlay.window"],
                    env=environment,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
        except OSError as error:
            # Count it like a crash: a spawn that can never succeed must not be
            # retried every second for the whole session.
            self.crashes += 1
            print(f"overlay failed ({self.crashes}/{self.MAX_CRASHES}):",
                  error, flush=True)

    def ensure(self):
        if self.proc is not None and self.proc.poll() is not None:
            self.proc = None
            self.crashes += 1
            if self.crashes >= self.MAX_CRASHES:
                print(f"overlay: {self.crashes} exits in a row; giving up "
                      "(the tablet works fine without the guide)", flush=True)
            else:
                print("overlay died; respawning", flush=True)
        self._spawn()

    def start(self):
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        self._spawn()

    def stop(self):
        if self.proc is not None:
            try:
                self.proc.terminate()
            except OSError:
                pass
