"""Run one tablet session: prepare the devices, read events, then release them."""
import os
import select
import signal
import time

from evdev import ecodes

from .desktop import notify
from .devices import detect
from .devices.events import drain
from .devices.fingers import FingerTracker
from .devices.keyboard import KeyboardMonitor
from .devices.shortcuts import parse_shortcut, shortcut_matches
from .devices.pointer import Pointer
from .devices.wheel_keys import WheelKeys
from .geometry import fit_to_pad_aspect
from .gestures.draw import Drawing
from .gestures.resize_area import ResizeMoveArea
from .gestures.router import GestureCoordinator
from .gestures.scroll import Scroll
from .gestures.undo import Undo
from .runtime import write_calib
from .settings import CALIB_FILE, DEBUG, PID_FILE, RUN_DIR, load_cfg, save_cfg
from .ui.overlay import AreaOverlay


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

    def prepare(self):
        startup_started = time.monotonic()
        self.config = load_cfg()
        self.touchpad = detect.find_pad(self.config["deviceName"])
        if self.touchpad is None:
            print("serve: no touchpad found; MT nodes seen:",
                  detect.mt_device_names(), flush=True)
            notify("Touchpad not found or no access (input group?) — "
                   "daemon.log lists the devices seen", timeout=5000)
            raise SystemExit(1)

        x_axis, y_axis = detect.pad_ranges(self.touchpad)
        pad_x_range = max(1, x_axis.max - x_axis.min)
        pad_y_range = max(1, y_axis.max - y_axis.min)
        pad_aspect = (x_axis.max - x_axis.min) / float(y_axis.max - y_axis.min)
        wayland = detect.is_wayland()
        screen_width, screen_height = detect.screen_size()

        if self.config.get("fitAspect", True):
            self.screen_area = fit_to_pad_aspect(
                dict(self.config["screen"]), pad_aspect, screen_width, screen_height)
        else:
            self.screen_area = dict(self.config["screen"])
        self.pointer = Pointer(x_axis, y_axis, self.config, self.screen_area)
        self.wheel_keys = WheelKeys(
            self.touchpad.name, self.config.get("eraserShortcut", ""),
            self.config.get("undoShortcut", "Ctrl+Z"),
            self.config.get("zoomModifier", "Alt"), scroll_options=self.config)
        try:
            self.draw_keys = parse_shortcut(self.config.get("drawKey", "Shift"))
        except ValueError:
            self.draw_keys = parse_shortcut("Shift")
        self.keyboards = KeyboardMonitor(
            (), required_keys=self.draw_keys, label="kbd-watch(serve)")
        self.draw_key_was_held = False
        self.finger_tracker = FingerTracker(x_axis, y_axis)
        self.drawing = Drawing(
            self.pointer,
            self.wheel_keys.eraser_toggle if self.wheel_keys.eraser_keys else None)
        scroll = Scroll(self.wheel_keys, pad_x_range, pad_y_range)
        self.resize_move = ResizeMoveArea(
            self.screen_area, fit_to_pad_aspect, pad_aspect,
            screen_width, screen_height, self.commit_area, x_axis, y_axis)
        undo = Undo(self.wheel_keys.undo, pad_x_range)
        self.gestures = GestureCoordinator(
            self.drawing, scroll, self.resize_move, undo, x_axis, y_axis)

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

        print(f"tablet ON ready in {time.monotonic() - startup_started:.3f}s "
              f"pid={os.getpid()} pad={self.touchpad.path} "
              f"({self.touchpad.name}, "
              f"{'deviceName' if self.config['deviceName'] else 'auto'}) "
              f"area={self.screen_area} wayland={wayland}", flush=True)
        print("1 finger: pointer (pad buttons = click-drag) · "
              f"draw: double-tap hold / {self.config.get('drawKey', 'Shift')} / CapsLock · "
              "eraser mode: still finger + 2 quick taps (right button = momentary) · "
              "2 fingers: scroll page, spread/pinch = zoom · "
              "3 fingers: corner anchor + two movers = resize/move area · "
              "3-finger tap: Ctrl+Z · 2 side + 3rd vertical sweep: off · "
              "4 fingers: exit", flush=True)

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
                if draw_key_held and not self.draw_key_was_held:
                    # The configured drawing key only arms writing when its
                    # press edge arrives while exactly one finger is already down.
                    contact_ids = self.finger_tracker.touch_frame.contact_ids
                    if len(self.finger_tracker.live_slots) == 1 and len(contact_ids) == 1:
                        self.gestures.arm_key_write(contact_ids)
                self.draw_key_was_held = draw_key_held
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
                if self.gestures.process(self.finger_tracker.touch_frame,
                                         time.monotonic()):
                    self.stopped = True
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
        self.push_state(contacts=screen_positions)

    def push_state(self, contacts=None):
        write_calib({
            "mode": "tablet",
            "screen": rounded_area(self.screen_area),
            "contacts": contacts or [],
        })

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
