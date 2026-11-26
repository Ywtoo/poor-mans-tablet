"""Opt-in GTK/X11 regression test; briefly displays the guide without grabbing input.

Run on a graphical session: python3 tests/test_overlay_input.py --x11
The regular suite skips this test, since it needs GTK, Xlib and an X server.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Run the real overlay and inspect its X11 input region after GTK maps the
# window. This catches GTK resetting a shape that was applied during realize.
CHECK_OVERLAY = r'''
import os
import runpy
import sys

os.environ["GDK_BACKEND"] = "x11"
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import Gtk, GdkX11, GLib
from Xlib import display
from Xlib.ext import shape

original_main = Gtk.main
failures = []
checks = []

def inspect_input():
    connection = display.Display()
    try:
        windows = [w for w in Gtk.Window.list_toplevels() if w.get_mapped()]
        if len(windows) != 1:
            failures.append("expected one mapped overlay")
        for window in windows:
            xid = GdkX11.X11Window.get_xid(window.get_window())
            resource = connection.create_resource_object("window", xid)
            rectangles = resource.shape_get_rectangles(shape.SK.Input).rectangles
            region = [(r.x, r.y, r.width, r.height) for r in rectangles]
            checks.append(region)
            print("Mapped overlay input region:", region, flush=True)
            if region:
                failures.append("overlay captures input: " + repr(region))
    except Exception as error:
        failures.append(repr(error))
    finally:
        connection.close()
    return False

def main():
    for delay in (100, 500, 1200):
        GLib.timeout_add(delay, inspect_input)
    GLib.timeout_add(1400, lambda: (Gtk.main_quit(), False)[1])
    original_main()

Gtk.main = main
runpy.run_path(sys.argv[1], run_name="__main__")
assert len(checks) == 3, ("missing input-region checks", checks, failures)
assert not failures, failures
'''


@unittest.skipUnless(os.environ.get("TT_TEST_X11") == "1", "opt-in graphical test (--x11)")
class OverlayInputRegion(unittest.TestCase):
    def test_mapped_overlay_remains_click_through(self):
        with tempfile.TemporaryDirectory() as runtime:
            state_dir = Path(runtime) / "poor-mans-tablet"
            state_dir.mkdir()
            (state_dir / "calib.json").write_text(json.dumps({
                "mode": "tablet", "screen": {"x0": 0, "y0": 0, "x1": 1, "y1": 1},
                "live": None,
            }))
            env = dict(os.environ, XDG_RUNTIME_DIR=runtime, PYTHONPATH=str(ROOT / "src"))
            result = subprocess.run(
                [sys.executable, "-c", CHECK_OVERLAY, str(ROOT / "src/poor_mans_tablet/ui/overlay/window.py")],
                env=env, capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertNotIn("Traceback", result.stderr, result.stderr)
            self.assertEqual(result.stdout.count("Mapped overlay input region: []"), 3)


if __name__ == "__main__":
    if "--x11" in sys.argv:
        sys.argv.remove("--x11")
        os.environ["TT_TEST_X11"] = "1"
        OverlayInputRegion.__unittest_skip__ = False
    unittest.main(verbosity=2)
