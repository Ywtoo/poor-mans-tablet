"""Discover physical keyboards, read key states and inspect the CapsLock LED."""
import glob
import time
from pathlib import Path

from evdev import InputDevice, ecodes, list_devices

from .events import drain

CTRL_KEYS = {ecodes.KEY_LEFTCTRL, ecodes.KEY_RIGHTCTRL}
ALT_KEYS = {ecodes.KEY_LEFTALT, ecodes.KEY_RIGHTALT}
SHIFT_KEYS = {ecodes.KEY_LEFTSHIFT, ecodes.KEY_RIGHTSHIFT}

_CAPS_CACHE = {"checked_at": -1.0, "enabled": False}


class KeyboardMonitor:
    """Own the keyboard handles used by a single event loop.

    A keyboard must contain all required keys and at least one key from each
    required group. Virtual devices are excluded. No device is grabbed.
    """

    def __init__(self, required_groups, required_keys=(), label="keyboard-watch"):
        self.required_groups = required_groups
        self.required_keys = set(required_keys)
        self.label = label
        self.devices = {}
        self._held_by_device = {}
        self._seen = set()

    @property
    def file_descriptors(self):
        return [device.fd for device in self.devices.values() if device is not None]

    @property
    def held_keys(self):
        return set().union(*self._held_by_device.values())

    def scan(self):
        for path in list_devices():
            if path in self._seen:
                continue
            self._seen.add(path)
            try:
                device = InputDevice(path)
            except OSError:
                continue
            try:
                keys = set(device.capabilities().get(ecodes.EV_KEY, []))
                name = device.name.lower()
                accepted = ("virtual" not in name
                            and not name.startswith("poormans-tablet-")
                            and self.required_keys <= keys
                            and all(keys & group for group in self.required_groups))
            except OSError:
                device.close()
                continue
            if accepted:
                self.devices[path] = device
                self._held_by_device[path] = set()
            else:
                device.close()

    def events(self, ready_descriptors):
        """Yield pending events; held keys reflect each event as it is yielded."""
        for path, device in list(self.devices.items()):
            if device is None or device.fd not in ready_descriptors:
                continue
            try:
                events = list(drain(device))
            except OSError:
                print(f"{self.label}: {path} disconnected", flush=True)
                self.devices.pop(path)
                self._held_by_device.pop(path, None)
                self._seen.discard(path)
                device.close()
                continue
            held_keys = self._held_by_device[path]
            for event in events:
                if event.type == ecodes.EV_KEY:
                    if event.value:
                        held_keys.add(event.code)
                    else:
                        held_keys.discard(event.code)
                yield event

    def close(self):
        for device in self.devices.values():
            if device is not None:
                device.close()
        self.devices.clear()
        self._held_by_device.clear()
        self._seen.clear()


def caps_on():
    """System CapsLock LED (/sys/class/leds/input*::capslock), 0.2s cache."""
    current_time = time.monotonic()
    if current_time - _CAPS_CACHE["checked_at"] < 0.2:
        return _CAPS_CACHE["enabled"]
    caps_enabled = False
    for brightness_path in glob.glob("/sys/class/leds/input*::capslock/brightness"):
        try:
            if Path(brightness_path).read_text().strip() == "1":
                caps_enabled = True
                break
        except OSError:
            pass
    _CAPS_CACHE["checked_at"] = current_time
    _CAPS_CACHE["enabled"] = caps_enabled
    return caps_enabled
