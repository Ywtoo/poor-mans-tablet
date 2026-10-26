"""Keyboard discovery and held modifiers, without opening physical devices."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from evdev import InputEvent, ecodes

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tt.devices import keyboard


class FakeKeyboard:
    def __init__(self, fd, keys, name="Physical keyboard"):
        self.fd = fd
        self.keys = keys
        self.name = name
        self.pending = []
        self.closed = False
        self.disconnected = False

    def capabilities(self):
        return {ecodes.EV_KEY: self.keys}

    def read_one(self):
        if self.disconnected:
            raise OSError("unplugged")
        return self.pending.pop(0) if self.pending else None

    def close(self):
        self.closed = True

    def key(self, code, value):
        self.pending.append(InputEvent(0, 0, ecodes.EV_KEY, code, value))


class KeyboardMonitoring(unittest.TestCase):
    def setUp(self):
        self.devices = {
            "first": FakeKeyboard(10, [ecodes.KEY_LEFTSHIFT]),
            "second": FakeKeyboard(11, [ecodes.KEY_LEFTSHIFT]),
            "virtual": FakeKeyboard(12, [ecodes.KEY_LEFTSHIFT], "Virtual keyboard"),
            "mouse": FakeKeyboard(13, [ecodes.BTN_LEFT]),
            "own-output": FakeKeyboard(14, [ecodes.KEY_LEFTSHIFT], "PoorMans-Tablet-Keys"),
        }
        self.monitor = keyboard.KeyboardMonitor((keyboard.SHIFT_KEYS,))
        self.addCleanup(self.monitor.close)
        for name, replacement in (
                ("list_devices", lambda: list(self.devices)),
                ("InputDevice", lambda path: self.devices[path])):
            patcher = patch.object(keyboard, name, replacement)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.monitor.scan()

    def test_only_matching_physical_devices_remain_open(self):
        self.assertEqual(self.monitor.file_descriptors, [10, 11])
        self.assertTrue(self.devices["virtual"].closed)
        self.assertTrue(self.devices["mouse"].closed)
        self.assertTrue(self.devices["own-output"].closed)

    def test_hotkeys_can_read_modifiers_before_the_trigger_is_released(self):
        device = self.devices["first"]
        device.key(ecodes.KEY_LEFTSHIFT, 1)
        device.key(ecodes.KEY_T, 1)
        device.key(ecodes.KEY_LEFTSHIFT, 0)
        states = [(event.code, self.monitor.held_keys)
                  for event in self.monitor.events([10])]
        self.assertIn(ecodes.KEY_LEFTSHIFT, states[1][1])
        self.assertEqual(states[-1][1], {ecodes.KEY_T})

    def test_releasing_shift_on_one_keyboard_keeps_the_other_held(self):
        for path in ("first", "second"):
            self.devices[path].key(ecodes.KEY_LEFTSHIFT, 1)
        list(self.monitor.events([10, 11]))
        self.devices["first"].key(ecodes.KEY_LEFTSHIFT, 0)
        list(self.monitor.events([10]))
        self.assertEqual(self.monitor.held_keys, {ecodes.KEY_LEFTSHIFT})

    def test_unplugging_a_keyboard_releases_its_modifiers_and_allows_reconnection(self):
        device = self.devices["first"]
        device.key(ecodes.KEY_LEFTSHIFT, 1)
        list(self.monitor.events([10]))
        device.disconnected = True
        list(self.monitor.events([10]))
        self.assertEqual(self.monitor.held_keys, set())
        self.assertTrue(device.closed)
        self.devices["first"] = FakeKeyboard(14, [ecodes.KEY_LEFTSHIFT])
        self.monitor.scan()
        self.assertIn(14, self.monitor.file_descriptors)

    def test_events_from_devices_that_are_not_ready_are_left_pending(self):
        self.devices["first"].key(ecodes.KEY_LEFTSHIFT, 1)
        self.assertEqual(list(self.monitor.events([11])), [])
        self.assertEqual(self.monitor.held_keys, set())
        self.assertEqual(len(self.devices["first"].pending), 1)

    def test_service_filter_requires_ctrl_alt_shift_and_the_toggle_key(self):
        monitor = keyboard.KeyboardMonitor(
            (keyboard.CTRL_KEYS, keyboard.ALT_KEYS, keyboard.SHIFT_KEYS),
            required_keys=(ecodes.KEY_T,))
        self.addCleanup(monitor.close)
        self.devices["hotkeys"] = FakeKeyboard(15, [
            ecodes.KEY_LEFTCTRL, ecodes.KEY_LEFTALT,
            ecodes.KEY_LEFTSHIFT, ecodes.KEY_T])
        monitor.scan()
        self.assertEqual(monitor.file_descriptors, [15])

    def test_close_releases_devices_and_clears_key_states(self):
        self.devices["first"].key(ecodes.KEY_LEFTSHIFT, 1)
        list(self.monitor.events([10]))
        self.monitor.close()
        self.assertTrue(self.devices["first"].closed)
        self.assertTrue(self.devices["second"].closed)
        self.assertEqual(self.monitor.file_descriptors, [])
        self.assertEqual(self.monitor.held_keys, set())
