"""Run tablet sessions with recorded pad events and simulated output devices."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from evdev import AbsInfo, InputEvent, ecodes

from helpers import SRC  # noqa: F401
from poor_mans_tablet.service import session as tablet


def pad_event(event_type, code, value):
    return InputEvent(0, 0, event_type, code, value)


class TabletSessionLifecycle(unittest.TestCase):
    def setUp(self):
        self.runtime = TemporaryDirectory()
        self.addCleanup(self.runtime.cleanup)
        self.touchpad = Mock(fd=10, path="fake-pad")
        self.touchpad.name = "Test touchpad"
        self.pointer = Mock()
        self.pointer.map_pos.return_value = (100, 200, (0.4, 0.5))
        self.keyboards = Mock(file_descriptors=[], held_keys=set())
        self.keyboards.events.return_value = iter(())
        self.wheel_keys = Mock()
        self.overlay = Mock()
        self.config = {
            "deviceName": "", "calibrated": True,
            "screen": {"x0": 0, "y0": 0, "x1": 1, "y1": 1},
        }
        replacements = {
            "load_cfg": Mock(return_value=self.config),
            "save_cfg": Mock(), "write_calib": Mock(), "notify": Mock(),
            "Pointer": Mock(return_value=self.pointer),
            "WheelKeys": Mock(return_value=self.wheel_keys),
            "KeyboardMonitor": Mock(return_value=self.keyboards),
            "AreaOverlay": Mock(return_value=self.overlay),
            "RUN_DIR": Path(self.runtime.name),
            "PID_FILE": Path(self.runtime.name, "tablet.pid"),
            "CALIB_FILE": Path(self.runtime.name, "calib.json"),
        }
        for name, value in replacements.items():
            self.replace(tablet, name, value)
        self.replace(tablet.detect, "find_pad", Mock(return_value=self.touchpad))
        axis = AbsInfo(0, 0, 1000, 0, 0, 0)
        self.replace(tablet.detect, "pad_ranges", Mock(return_value=(axis, axis)))
        self.replace(tablet.detect, "screen_size", Mock(return_value=(1366, 768)))
        self.replace(tablet.detect, "is_wayland", Mock(return_value=False))
        self.replace(tablet.detect, "mt_device_names", Mock(return_value=[]))
        self.replace(tablet.signal, "signal", Mock())

    def replace(self, target, name, value):
        patcher = patch.object(target, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_clicks_are_forwarded_and_four_fingers_release_the_session(self):
        events = [
            pad_event(ecodes.EV_KEY, ecodes.BTN_LEFT, 1),
            pad_event(ecodes.EV_ABS, ecodes.ABS_MT_TRACKING_ID, 1),
            pad_event(ecodes.EV_ABS, ecodes.ABS_MT_POSITION_X, 400),
            pad_event(ecodes.EV_ABS, ecodes.ABS_MT_POSITION_Y, 500),
            pad_event(ecodes.EV_SYN, ecodes.SYN_REPORT, 0),
            pad_event(ecodes.EV_KEY, ecodes.BTN_LEFT, 0),
            pad_event(ecodes.EV_SYN, ecodes.SYN_REPORT, 0),
        ]
        for slot in (1, 2, 3):
            events.extend([
                pad_event(ecodes.EV_ABS, ecodes.ABS_MT_SLOT, slot),
                pad_event(ecodes.EV_ABS, ecodes.ABS_MT_TRACKING_ID, slot + 1),
            ])
        events.append(pad_event(ecodes.EV_SYN, ecodes.SYN_REPORT, 0))
        with (patch.object(tablet, "drain", return_value=iter(events)),
              patch.object(tablet.select, "select", return_value=([10], [], [])),
              patch("poor_mans_tablet.gestures.draw.caps_on", return_value=False)):
            tablet.serve()
        self.pointer.cursor_frame.assert_any_call(400, 500, left=True, right=False)
        self.pointer.cursor_frame.assert_any_call(400, 500, left=False, right=False)
        self.pointer.draw_frame.assert_not_called()
        self.touchpad.grab.assert_called_once_with()
        self.touchpad.ungrab.assert_called_once_with()
        self.touchpad.close.assert_called_once_with()
        self.pointer.close.assert_called_once_with()
        self.keyboards.close.assert_called_once_with()
        self.wheel_keys.close.assert_called_once_with()
        self.overlay.stop.assert_called_once_with()
        self.assertFalse(tablet.PID_FILE.exists())

    def test_pad_disconnection_stops_and_releases_the_session(self):
        with (patch.object(tablet, "drain", side_effect=OSError("unplugged")),
              patch.object(tablet.select, "select", return_value=([10], [], []))):
            tablet.serve()
        self.touchpad.ungrab.assert_called_once_with()
        self.pointer.close.assert_called_once_with()
        self.wheel_keys.close.assert_called_once_with()

    def test_failed_preparation_closes_the_devices_already_opened(self):
        tablet.WheelKeys.side_effect = OSError("uinput unavailable")
        with self.assertRaises(OSError):
            tablet.serve()
        self.touchpad.close.assert_called_once_with()
        self.pointer.close.assert_called_once_with()
        self.touchpad.grab.assert_not_called()
        self.assertFalse(tablet.PID_FILE.exists())

    def test_missing_pad_exits_without_starting_the_guide(self):
        tablet.detect.find_pad.return_value = None
        with self.assertRaises(SystemExit) as stopped:
            tablet.serve()
        self.assertEqual(stopped.exception.code, 1)
        self.overlay.start.assert_not_called()
        tablet.Pointer.assert_not_called()
