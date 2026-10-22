"""Behaviour tests for the pieces below the gestures: the protocol B frame
parser (tt.devices.fingers), the screen mapping and button sequence of the virtual
pointer (tt.devices.pointer), the pad-aspect fitting, the spawning of the
area overlay (tt.ui.overlay) and the `sg input` permission bridge (tt.cli).

    python3 -m unittest discover -s tests -t tests -v

Nothing here opens /dev/uinput or a real device: the uinput node is a recorder
and the events are the ones evdev would have handed over. The overlay process is
a stub too, so the retry policy is asserted without needing an X server.
"""
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from evdev import AbsInfo, InputEvent, ecodes

from tt import cli
from tt.devices.fingers import FingerTracker
from tt.devices.pointer import Pointer
from tt.geometry import fit_to_pad_aspect
from tt.ui import overlay

PAD_X, PAD_Y = 3209, 2097
X_AXIS = AbsInfo(0, 0, PAD_X, 0, 0, 0)
Y_AXIS = AbsInfo(0, 0, PAD_Y, 0, 0, 0)
FULL = {"x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0}
CFG = {"invertX": False, "invertY": False}


def tablet(area=FULL, config=None):
    """Pointer without a uinput node: the writes go to a list."""
    obj = object.__new__(Pointer)
    obj.x_axis, obj.y_axis = X_AXIS, Y_AXIS
    obj.config = config or dict(CFG)
    obj.screen_area = area
    obj.writes = []
    obj.uinput = RecordingDevice(obj.writes)
    obj.key_events = {ecodes.BTN_LEFT, ecodes.BTN_RIGHT, ecodes.BTN_MIDDLE}
    obj._left_down = obj._right_down = False
    return obj


class RecordingDevice:
    def __init__(self, sink):
        self.sink = sink

    def write(self, type_, code, value):
        self.sink.append((type_, code, value))

    def syn(self):
        self.sink.append(("syn",))

    def close(self):
        pass


class ScreenMapping(unittest.TestCase):
    """The pad is a rectangle of the screen: one coordinate system in, another
    out. Everything the pointer does starts here."""

    def test_the_pad_corners_land_on_the_area_corners(self):
        dev = tablet()
        self.assertEqual(dev.map_pos(0, 0)[:2], (0, 0))
        self.assertEqual(dev.map_pos(PAD_X, PAD_Y)[:2], (32767, 32767))

    def test_a_smaller_area_maps_inside_itself(self):
        area = {"x0": 0.25, "y0": 0.5, "x1": 0.75, "y1": 1.0}
        dev = tablet(area)
        px, py, fracs = dev.map_pos(PAD_X / 2, PAD_Y / 2)
        self.assertEqual(fracs, (0.5, 0.75))
        self.assertEqual((px, py), (int(0.5 * 32767), int(0.75 * 32767)))

    def test_a_finger_off_the_reported_range_clamps_instead_of_leaving_screen(self):
        dev = tablet()
        self.assertEqual(dev.map_pos(-500, 99999)[2], (0.0, 1.0))

    def test_the_invert_options_flip_the_axis_before_mapping(self):
        dev = tablet(config={"invertX": True, "invertY": False})
        self.assertEqual(dev.map_pos(0, 0)[2][0], 1.0)
        self.assertEqual(dev.map_pos(PAD_X, 0)[2][0], 0.0)

    def test_the_screen_fraction_is_what_the_overlay_and_daemon_share(self):
        dev = tablet({"x0": 0.0, "y0": 0.0, "x1": 0.5, "y1": 0.5})
        _px, _py, fracs = dev.map_pos(PAD_X, PAD_Y)
        self.assertEqual(fracs, (0.5, 0.5))


class ButtonSequence(unittest.TestCase):
    """What the compositor must see: buttons only on edges, a position event on
    every frame, and nothing left pressed when the fingers lift."""

    def test_a_stroke_is_a_press_then_movement_then_release(self):
        dev = tablet()
        dev.draw_frame(1000, 1000, True)
        dev.draw_frame(1100, 1050, True)
        dev.draw_frame(1200, 1100, True)
        presses = [w for w in dev.writes
                   if w[:1] == (ecodes.EV_KEY,) and w[2] == 1]
        self.assertEqual(len(presses), 1, "the button was pressed per frame")
        dev.hide()
        self.assertEqual([w for w in dev.writes
                          if w == (ecodes.EV_KEY, ecodes.BTN_LEFT, 0)],
                         [(ecodes.EV_KEY, ecodes.BTN_LEFT, 0)])

    def test_the_eraser_moves_with_the_right_button_never_the_left(self):
        dev = tablet()
        dev.draw_frame(1000, 1000, True, eraser=True)
        dev.draw_frame(1100, 1000, True, eraser=True)
        codes = {w[1] for w in dev.writes if w[0] == ecodes.EV_KEY}
        self.assertEqual(codes, {ecodes.BTN_RIGHT})

    def test_every_frame_reports_a_position_so_the_cursor_stays_visible(self):
        dev = tablet()
        for step in range(5):
            dev.cursor_frame(500 + 100 * step, 500)
        positions = [w for w in dev.writes if w[0] == ecodes.EV_ABS]
        self.assertEqual(len(positions), 10)          # X and Y per frame
        self.assertEqual(len([w for w in dev.writes if w == ("syn",)]), 5)

    def test_hide_with_nothing_pressed_emits_nothing(self):
        dev = tablet()
        dev.cursor_frame(500, 500)
        dev.writes.clear()
        dev.hide()
        self.assertEqual(dev.writes, [])

    def test_a_pointer_frame_without_buttons_lifts_one_still_held(self):
        """Drawing stopped but the finger is still down: the button must not
        stay pressed under the cursor."""
        dev = tablet()
        dev.draw_frame(1000, 1000, True)
        dev.cursor_frame(1000, 1000)
        self.assertEqual(dev._left_down, False)
        self.assertIn((ecodes.EV_KEY, ecodes.BTN_LEFT, 0), dev.writes)


class FingerFrames(unittest.TestCase):
    def events(self, *pairs):
        tracker = FingerTracker(X_AXIS, Y_AXIS)
        for code, value in pairs:
            event_type = ecodes.EV_SYN if code == ecodes.SYN_REPORT else ecodes.EV_ABS
            tracker.handle(InputEvent(0, 0, event_type, code, value))
        return tracker

    def test_each_finger_is_read_from_its_own_slot(self):
        tracker = self.events(
            (ecodes.ABS_MT_SLOT, 0),
            (ecodes.ABS_MT_TRACKING_ID, 7),
            (ecodes.ABS_MT_POSITION_X, 300), (ecodes.ABS_MT_POSITION_Y, 400),
            (ecodes.ABS_MT_SLOT, 1),
            (ecodes.ABS_MT_TRACKING_ID, 8),
            (ecodes.ABS_MT_POSITION_X, 900), (ecodes.ABS_MT_POSITION_Y, 1000),
            (ecodes.SYN_REPORT, 0))
        finger_ids, finger_points = tracker.snapshot()
        self.assertEqual(finger_ids, [0, 1])
        self.assertEqual([(p[0], p[1]) for p in finger_points], [(300, 400), (900, 1000)])

    def test_a_finger_leaving_does_not_move_the_others(self):
        tracker = self.events(
            (ecodes.ABS_MT_SLOT, 0), (ecodes.ABS_MT_TRACKING_ID, 7),
            (ecodes.ABS_MT_POSITION_X, 300), (ecodes.ABS_MT_POSITION_Y, 400),
            (ecodes.ABS_MT_SLOT, 1), (ecodes.ABS_MT_TRACKING_ID, 8),
            (ecodes.ABS_MT_POSITION_X, 900), (ecodes.ABS_MT_POSITION_Y, 1000),
            (ecodes.SYN_REPORT, 0),
            (ecodes.ABS_MT_SLOT, 1), (ecodes.ABS_MT_TRACKING_ID, -1),
            (ecodes.SYN_REPORT, 0))
        finger_ids, finger_points = tracker.snapshot()
        self.assertEqual(finger_ids, [0])
        self.assertEqual([(p[0], p[1]) for p in finger_points], [(300, 400)])

    def test_the_touch_start_is_the_first_y_reported_for_that_finger(self):
        """The on/off gesture measures the sweep from where the finger landed."""
        tracker = self.events(
            (ecodes.ABS_MT_SLOT, 0), (ecodes.ABS_MT_TRACKING_ID, 5),
            (ecodes.ABS_MT_POSITION_X, 200), (ecodes.ABS_MT_POSITION_Y, 100),
            (ecodes.SYN_REPORT, 0),
            (ecodes.ABS_MT_POSITION_Y, 1800), (ecodes.SYN_REPORT, 0))
        _finger_ids, finger_points = tracker.snapshot()
        self.assertEqual(finger_points[0][2], 100)
        self.assertEqual(finger_points[0][1], 1800)
        self.assertIsNotNone(finger_points[0][3])

    def test_a_frame_is_only_reported_at_syn_report(self):
        tracker = FingerTracker(X_AXIS, Y_AXIS)
        self.assertFalse(tracker.handle(
            InputEvent(0, 0, ecodes.EV_ABS, ecodes.ABS_MT_POSITION_X, 10)))
        self.assertTrue(tracker.handle(
            InputEvent(0, 0, ecodes.EV_SYN, ecodes.SYN_REPORT, 0)))


class AreaFitting(unittest.TestCase):
    """The mapped area keeps the pad's physical aspect, or a circle drawn on
    the pad lands on screen as an ellipse."""

    def test_the_pad_aspect_is_restored_in_screen_pixels(self):
        area = fit_to_pad_aspect({"x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0},
                                 PAD_X / PAD_Y, 2560, 1600)
        w = (area["x1"] - area["x0"]) * 2560
        h = (area["y1"] - area["y0"]) * 1600
        self.assertAlmostEqual(w / h, PAD_X / PAD_Y, places=3)

    def test_the_center_does_not_move(self):
        start = {"x0": 0.2, "y0": 0.1, "x1": 0.6, "y1": 0.5}
        area = fit_to_pad_aspect(start, PAD_X / PAD_Y, 2560, 1600)
        self.assertAlmostEqual((area["x0"] + area["x1"]) / 2,
                               (start["x0"] + start["x1"]) / 2, places=3)
        self.assertAlmostEqual((area["y0"] + area["y1"]) / 2,
                               (start["y0"] + start["y1"]) / 2, places=3)

    def test_the_area_never_leaves_the_screen(self):
        for pad_aspect in (0.4, 1.0, 1.53, 3.0):
            with self.subTest(pad_aspect=pad_aspect):
                area = fit_to_pad_aspect({"x0": 0.0, "y0": 0.0,
                                          "x1": 2.0, "y1": 2.0},
                                         pad_aspect, 2560, 1600)
                self.assertGreaterEqual(round(area["x0"], 4), 0.0)
                self.assertGreaterEqual(round(area["y0"], 4), 0.0)
                self.assertLessEqual(round(area["x1"], 4), 1.0)
                self.assertLessEqual(round(area["y1"], 4), 1.0)


class FakePopen:
    def __init__(self):
        self.exit_code = None
        self.terminated = False

    def poll(self):
        return self.exit_code

    def terminate(self):
        self.terminated = True


class OverlaySpawning(unittest.TestCase):
    """The blue area guide is a plain X11 window: it belongs on an X11 session
    as much as on Wayland through XWayland. What has to be bounded is a child
    that cannot connect at all (a headless service), which must not be respawned
    once per second forever."""

    def setUp(self):
        self.spawned = []
        self.saved = {name: getattr(overlay, name)
                      for name in ("subprocess", "OVERLAY", "RUN_DIR",
                                   "refresh_display_env")}
        self.saved_session = os.environ.get("XDG_SESSION_TYPE")
        self.addCleanup(self._restore_session)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

        def fake_popen(cmd, **_kwargs):
            proc = FakePopen()
            self.spawned.append(proc)
            return proc

        overlay.subprocess = types.SimpleNamespace(
            Popen=fake_popen, STDOUT=-1, DEVNULL=-2)
        overlay.OVERLAY = Path(__file__)
        overlay.RUN_DIR = Path(self.tmp.name)
        overlay.refresh_display_env = lambda: None

    def tearDown(self):
        for name, value in self.saved.items():
            setattr(overlay, name, value)

    def _restore_session(self):
        if self.saved_session is None:
            os.environ.pop("XDG_SESSION_TYPE", None)
        else:
            os.environ["XDG_SESSION_TYPE"] = self.saved_session

    def test_it_starts_on_an_x11_session_as_well_as_on_wayland(self):
        for session in ("wayland", "x11", ""):
            with self.subTest(session=session):
                self.spawned.clear()
                os.environ["XDG_SESSION_TYPE"] = session
                overlay.AreaOverlay().start()
                self.assertEqual(len(self.spawned), 1)

    def test_a_healthy_child_is_never_spawned_twice(self):
        guide = overlay.AreaOverlay()
        guide.start()
        for _ in range(5):
            guide.ensure()
        self.assertEqual(len(self.spawned), 1)

    def test_a_child_that_cannot_connect_is_given_up_on(self):
        guide = overlay.AreaOverlay()
        guide.start()
        for _ in range(10):
            self.spawned[-1].exit_code = 1
            guide.ensure()
        self.assertEqual(len(self.spawned),
                         overlay.AreaOverlay.MAX_CRASHES)

    def test_giving_up_does_not_stop_the_tablet(self):
        guide = overlay.AreaOverlay()
        guide.start()
        for _ in range(6):
            self.spawned[-1].exit_code = 1
            guide.ensure()
        self.spawned.clear()
        guide.ensure()
        self.assertEqual(self.spawned, [])
        guide.stop()                       # must not raise on a dead child

    def test_stop_terminates_the_running_child(self):
        guide = overlay.AreaOverlay()
        guide.start()
        guide.stop()
        self.assertTrue(self.spawned[0].terminated)


class PermissionBridge(unittest.TestCase):
    """`sg input` is only the bridge until the input group is active in this
    login. A system with no such group must still start the daemon rather than
    die on a KeyError inside the toggle."""

    def setUp(self):
        import grp
        self.saved = {"getgrnam": grp.getgrnam, "getgroups": os.getgroups,
                      "subprocess": cli.subprocess, "needs_sg": cli._needs_sg,
                      "run_dir": cli.RUN_DIR, "log": cli.LOG_FILE}
        self.addCleanup(self._restore)
        self.groups = []
        os.getgroups = lambda: list(self.groups)

    def _restore(self):
        import grp
        grp.getgrnam = self.saved["getgrnam"]
        os.getgroups = self.saved["getgroups"]
        cli.subprocess = self.saved["subprocess"]
        cli._needs_sg = self.saved["needs_sg"]
        cli.RUN_DIR = self.saved["run_dir"]
        cli.LOG_FILE = self.saved["log"]

    def _stub_group(self, gid, exists=True):
        import grp

        def getgrnam(name):
            if not exists or name != "input":
                raise KeyError(name)
            return types.SimpleNamespace(gr_gid=gid)
        grp.getgrnam = getgrnam

    def test_already_in_the_group_starts_directly(self):
        self._stub_group(999)
        self.groups = [1000, 999]
        self.assertFalse(cli._needs_sg())

    def test_outside_the_group_needs_the_bridge(self):
        self._stub_group(999)
        self.groups = [1000]
        self.assertTrue(cli._needs_sg())

    def test_no_input_group_at_all_is_not_a_failure(self):
        self._stub_group(0, exists=False)
        self.assertFalse(cli._needs_sg())

    def test_spawn_serve_builds_the_command_from_the_answer(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cli.RUN_DIR = Path(tmp.name)
        cli.LOG_FILE = Path(tmp.name, "daemon.log")
        started = []
        logs = []

        def fake_popen(cmd, **kwargs):
            started.append(cmd)
            logs.append(kwargs["stdout"])
            self.assertFalse(logs[-1].closed)

        cli.subprocess = types.SimpleNamespace(
            Popen=fake_popen)
        cli._needs_sg = lambda: True
        self.assertTrue(cli.spawn_serve())
        self.assertEqual(started[-1][:2], ["sg", "input"])
        cli._needs_sg = lambda: False
        self.assertTrue(cli.spawn_serve())
        self.assertEqual(started[-1][-1], "serve")
        self.assertTrue(all(log.closed for log in logs))


class AreaResetCommands(unittest.TestCase):
    def test_reset_preserves_preferences_and_only_reselect_restarts(self):
        for command in (cli.recalibrate, cli.reselect):
            for pid in (None, 1234):
                with self.subTest(command=command.__name__, pid=pid):
                    config = {"screen": {"x0": 0.2, "y0": 0.2,
                                      "x1": 0.8, "y1": 0.8},
                           "calibrated": True, "invertX": True,
                           "deviceName": "My Touchpad"}
                    with (patch.object(cli, "load_cfg", return_value=config),
                          patch.object(cli, "save_cfg") as save,
                          patch.object(cli, "running_pid", return_value=pid),
                          patch.object(cli.os, "kill") as kill,
                          patch.object(cli.time, "sleep") as sleep,
                          patch.object(cli, "notify"),
                          patch.object(cli, "spawn_serve", return_value=True) as spawn):
                        command()
                        save.assert_called_once_with({
                            "screen": FULL, "calibrated": False,
                            "invertX": True, "deviceName": "My Touchpad"})
                        if pid:
                            kill.assert_called_once_with(pid, cli.signal.SIGTERM)
                            sleep.assert_called_once_with(0.5)
                        else:
                            kill.assert_not_called()
                            sleep.assert_not_called()
                        if command is cli.reselect:
                            spawn.assert_called_once_with()
                        else:
                            spawn.assert_not_called()

if __name__ == "__main__":
    unittest.main(verbosity=2)
