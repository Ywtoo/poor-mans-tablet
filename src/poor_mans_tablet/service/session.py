"""Run one tablet session: prepare the devices, read events, then release them."""
import os
import select
import signal
import time

from evdev import ecodes

from ..core.desktop import notify
from ..devices import detect
from ..devices.events import drain
from ..devices.fingers import FingerTracker
from ..devices.keyboard import KeyboardMonitor
from ..devices.shortcuts import parse_shortcut, shortcut_matches
from ..devices.pointer import Pointer
from ..devices.wheel_keys import WheelKeys
from ..core.geometry import axis_range, fit_to_pad_aspect
from ..gestures.draw import Drawing
from ..gestures.resize_area import ResizeMoveArea
from ..gestures.router import GestureCoordinator
from ..gestures.scroll import Scroll
from ..gestures.undo import Undo
from ..gestures.wheel import (BASE_SLOTS, HOLE_FRACTION, MAX_RADIUS_FRACTION,
                              RADIUS_GROWTH_PER_SLOT, SCREEN_RADIUS,
                              ShortcutWheel)
from ..core.state import write_calib
from ..core.config import DEBUG, DEFAULT_CFG, load_cfg, normalize_wheel_slots, save_cfg
from ..core.paths import CALIB_FILE, PID_FILE, RUN_DIR
from ..ui.bindings import GESTURE_STARTUP_HELP
from ..ui.overlay.process import AreaOverlay


def rounded_area(screen_area):
    return {coordinate_name: round(coordinate_value, 4)
            for coordinate_name, coordinate_value in screen_area.items()}


class TabletSession:
    """Keep the devices and state of a single ON session together."""

    def __init__(self):
        self.touchpad = None
        self.pointer = None
        self.wheel_keys = None
        self.keyboards = None
        self.resize_move = None
        self.overlay = AreaOverlay()
        self.stopped = False
        self.pad_grabbed = False
        self.runtime_started = False
        self.last_overlay_push = 0.0
        self.last_keyboard_scan = 0.0
        self.last_wheel_push = 0.0
        self.wheel = None
        self.screen_width, self.screen_height = 0.0, 0.0
        self.contacts_cache = []

    def prepare(self):
        startup_started = time.monotonic()
        self.config = load_cfg()
        wayland, pad_aspect, x_axis, y_axis = self._prepare_devices()
        self._prepare_gestures(x_axis, y_axis, pad_aspect)
        self._activate()
        self._announce(startup_started, wayland)

    def _prepare_devices(self):
        """Find the pad, its ranges, the screen and the output devices."""
        self.touchpad = detect.find_pad(self.config["deviceName"])
        if self.touchpad is None:
            print("serve: no touchpad found; MT nodes seen:",
                  detect.mt_device_names(), flush=True)
            notify("Touchpad not found or no access (input group?) — "
                   "daemon.log lists the devices seen", timeout=5000)
            raise SystemExit(1)

        x_axis, y_axis = detect.pad_ranges(self.touchpad)
        pad_x_range = axis_range(x_axis)
        pad_y_range = axis_range(y_axis)
        pad_aspect = (x_axis.max - x_axis.min) / float(y_axis.max - y_axis.min)
        wayland = detect.is_wayland()
        screen_width, screen_height = detect.screen_size()
        self.screen_width, self.screen_height = screen_width, screen_height

        if self.config.get("fitAspect", DEFAULT_CFG["fitAspect"]):
            self.screen_area = fit_to_pad_aspect(
                dict(self.config["screen"]), pad_aspect, screen_width, screen_height)
        else:
            self.screen_area = dict(self.config["screen"])

        self.pointer = Pointer(x_axis, y_axis, self.config, self.screen_area)
        wheel_slots = normalize_wheel_slots(self.config.get("wheelSlots"))
        self.wheel_keys = WheelKeys(
            self.touchpad.name,
            undo_shortcut=self.config.get("undoShortcut", DEFAULT_CFG["undoShortcut"]),
            zoom_modifier=self.config.get("zoomModifier", DEFAULT_CFG["zoomModifier"]),
            scroll_options=self.config,
            wheel_shortcuts=[slot["shortcut"] for slot in wheel_slots])
        try:
            self.draw_keys = parse_shortcut(
                self.config.get("drawKey", DEFAULT_CFG["drawKey"]))
        except ValueError:
            self.draw_keys = parse_shortcut(DEFAULT_CFG["drawKey"])
        self.keyboards = KeyboardMonitor(
            (), required_keys=self.draw_keys, label="kbd-watch(serve)")
        self.finger_tracker = FingerTracker(x_axis, y_axis)
        return wayland, pad_aspect, x_axis, y_axis

    def _prepare_gestures(self, x_axis, y_axis, pad_aspect):
        """Build the recognizers around the devices already opened."""
        pad_x_range = axis_range(x_axis)
        pad_y_range = axis_range(y_axis)
        self.drawing = Drawing(self.pointer)
        scroll = Scroll(self.wheel_keys, pad_x_range, pad_y_range)
        self.resize_move = ResizeMoveArea(
            self.screen_area, fit_to_pad_aspect, pad_aspect,
            self.screen_width, self.screen_height, self.commit_area,
            x_axis, y_axis)
        undo = Undo(self.wheel_keys.undo, pad_x_range)
        self.wheel = ShortcutWheel(
            normalize_wheel_slots(self.config.get("wheelSlots")),
            self.wheel_keys.press, x_axis, y_axis)
        self.gestures = GestureCoordinator(
            self.drawing, scroll, self.resize_move, undo, x_axis, y_axis,
            wheel=self.wheel)

    def _activate(self):
        """Grab the pad, publish the session files and start the guide."""
        self.touchpad.grab()
        self.pad_grabbed = True
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        PID_FILE.write_text(str(os.getpid()))
        self.runtime_started = True
        signal.signal(signal.SIGTERM, self.request_stop)
        signal.signal(signal.SIGINT, self.request_stop)

        if not self.config.get("calibrated"):
            self.config["screen"] = rounded_area(self.screen_area)
            self.config["calibrated"] = True
            save_cfg(self.config)
        self.push_state()
        self.overlay.start()
        self.keyboards.scan()

    def _announce(self, startup_started, wayland):
        print(f"tablet ON ready in {time.monotonic() - startup_started:.3f}s "
              f"pid={os.getpid()} pad={self.touchpad.path} "
              f"({self.touchpad.name}, "
              f"{'deviceName' if self.config['deviceName'] else 'auto'}) "
              f"area={self.screen_area} wayland={wayland}", flush=True)
        print(GESTURE_STARTUP_HELP.format(
            draw_key=self.config.get("drawKey", DEFAULT_CFG["drawKey"])),
            flush=True)

    def run(self):
        while not self.stopped:
            file_descriptors = [self.touchpad.fd] + self.keyboards.file_descriptors
            ready_descriptors, _, _ = select.select(file_descriptors, [], [], 1.0)
            if not ready_descriptors:
                self.overlay.ensure()
                if time.monotonic() - self.last_keyboard_scan > 10:
                    self.last_keyboard_scan = time.monotonic()
                    self.keyboards.scan()
                continue

            for _event in self.keyboards.events(ready_descriptors):
                draw_key_held = shortcut_matches(
                    self.keyboards.held_keys, self.draw_keys)
                # The configured drawing key is momentary: the next touch
                # frame draws only while the key remains physically held.
                self.drawing.set_draw_key_held(draw_key_held)
            if self.touchpad.fd not in ready_descriptors:
                continue
            if self.read_touchpad():
                self.update_live_position()

    def read_touchpad(self):
        """Handle the pending pad events. Return whether any event was read."""
        try:
            pad_events = list(drain(self.touchpad))
        except OSError:
            print("pad gone; stopping tablet", flush=True)
            self.stopped = True
            return False

        for event in pad_events:
            if DEBUG:
                print("pad:", event, flush=True)
            if event.type == ecodes.EV_KEY and event.code in (
                    ecodes.BTN_LEFT, ecodes.BTN_RIGHT):
                self.drawing.handle_button(event.code, event.value, ecodes)
            elif self.finger_tracker.handle(event):
                if (len(self.finger_tracker.live_slots) >= 4
                        and self.gestures.write_lock_contact_id is None
                        and not self.gestures.write_lock_draining):
                    # Some pads announce new slots before their first X/Y pair,
                    # so the emergency count must use live slots, not the frame.
                    self.stopped = True
                    continue
                wheel_was_open = self.wheel.is_open
                if self.gestures.process(self.finger_tracker.touch_frame,
                                         time.monotonic()):
                    self.stopped = True
                self.push_wheel_state(wheel_was_open)
        return bool(pad_events)

    def update_live_position(self):
        if not self.finger_tracker.live_slots:
            return
        current_time = time.monotonic()
        if current_time - self.last_overlay_push <= 0.05:
            return
        self.last_overlay_push = current_time
        screen_positions = []
        for contact in self.finger_tracker.touch_frame.contacts:
            _, _, fractions = self.pointer.map_pos(contact.x, contact.y)
            screen_positions.append([round(fractions[0], 4), round(fractions[1], 4)])
        self.contacts_cache = screen_positions
        self.push_state(contacts=screen_positions)

    def wheel_state(self):
        """The ring the guide draws, in screen pixels; None when it is closed."""
        if self.wheel is None or not self.wheel.is_open:
            return None
        area = self.screen_area
        # The ring is relative to the screen and grows a little as items are
        # added, so many narrow sectors stay readable.
        extra = max(0, len(self.wheel.slots) - BASE_SLOTS)
        radius_fraction = min(MAX_RADIUS_FRACTION,
                              SCREEN_RADIUS * (1 + RADIUS_GROWTH_PER_SLOT * extra))
        return {
            "x": round((area["x0"] + area["x1"]) / 2 * self.screen_width, 1),
            "y": round((area["y0"] + area["y1"]) / 2 * self.screen_height, 1),
            "radius": round(radius_fraction * min(self.screen_width,
                                                  self.screen_height), 1),
            "hole": round(HOLE_FRACTION, 3),
            "selected": self.wheel.selected,
            "slots": [dict(slot) for slot in self.wheel.slots],
        }

    def push_wheel_state(self, wheel_was_open):
        """Keep the ring in the guide's state file without writing it per frame."""
        now = time.monotonic()
        if self.wheel.is_open:
            if not wheel_was_open or now - self.last_wheel_push >= 0.04:
                self.last_wheel_push = now
                self.push_state()
        elif wheel_was_open:
            self.push_state()

    def push_state(self, contacts=None):
        state = {
            "mode": "tablet",
            "screen": rounded_area(self.screen_area),
            "contacts": contacts if contacts is not None else self.contacts_cache,
        }
        wheel = self.wheel_state()
        if wheel is not None:
            state["wheel"] = wheel
        write_calib(state)

    def commit_area(self, new_area):
        updated_config = load_cfg()
        updated_config["screen"] = rounded_area(new_area)
        updated_config["fitAspect"] = True
        updated_config["calibrated"] = True
        save_cfg(updated_config)
        print(f"area adjusted: {updated_config['screen']}", flush=True)
        self.push_state()

    def request_stop(self, _signal, _frame):
        self.stopped = True

    def close(self):
        try:
            if self.resize_move is not None:
                self.resize_move.reset()
        finally:
            self.release_devices()
        if self.runtime_started:
            print("tablet OFF", flush=True)

    def release_devices(self):
        if self.runtime_started:
            CALIB_FILE.unlink(missing_ok=True)
            PID_FILE.unlink(missing_ok=True)
        self.overlay.stop()
        if self.pointer is not None:
            try:
                self.pointer.hide()
            except OSError:
                pass
        if self.pad_grabbed:
            try:
                self.touchpad.ungrab()
            except OSError:
                pass
        for device in (self.touchpad, self.keyboards, self.pointer, self.wheel_keys):
            if device is not None:
                try:
                    device.close()
                except OSError as error:
                    print("device close failed:", error, flush=True)


def serve():
    session = TabletSession()
    try:
        session.prepare()
        session.run()
    finally:
        session.close()
