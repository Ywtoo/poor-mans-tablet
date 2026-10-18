"""The tablet while it is ON: grab the pad, read the raw multitouch events and
hand every frame to the gesture modules."""
import os
import select
import signal
import sys
import time

from .devices import detect
from .devices.fingers import FingerTracker
from .devices.pointer import Pointer
from .devices.wheel_keys import WheelKeys
from .geometry import fit_to_pad_aspect
from .gestures.draw import Drawing
from .gestures.power_toggle import power_toggle_fires, power_toggle_pending
from .gestures.resize_area import ResizeMoveArea
from .gestures.scroll import Scroll
from .gestures.undo import Undo
from .settings import (CALIB_FILE, DEBUG, PID_FILE, RUN_DIR, drain, load_cfg,
                       notify, save_cfg, write_calib)
from .ui.overlay import AreaOverlay


def serve():
    cfg = load_cfg()
    pad = detect.find_pad(cfg["deviceName"])
    if pad is None:
        print("serve: no touchpad found; MT nodes seen:",
              detect.mt_device_names(), flush=True)
        notify("Touchpad not found or no access (input group?) — "
               "daemon.log lists the devices seen", timeout=5000)
        sys.exit(1)

    x_axis, y_axis = detect.pad_ranges(pad)
    pad_x_range = max(1, x_axis.max - x_axis.min)
    pad_y_range = max(1, y_axis.max - y_axis.min)
    pad_aspect = (x_axis.max - x_axis.min) / float(y_axis.max - y_axis.min)
    screen_width, screen_height = detect.screen_size()
    wayland = detect.is_wayland()

    screen_area = dict(cfg["screen"])
    screen_area = fit_to_pad_aspect(
        screen_area, pad_aspect, screen_width, screen_height)
    pointer = Pointer(x_axis, y_axis, cfg, screen_area,
                           (screen_width, screen_height))
    wheel_keys = WheelKeys(pad.name)

    def commit_area(new_area):
        fresh = load_cfg()
        fresh["screen"] = {k: round(v, 4) for k, v in new_area.items()}
        fresh["calibrated"] = True
        save_cfg(fresh)
        print(f"area adjusted: {fresh['screen']}", flush=True)
        push_state()

    drawing = Drawing(pointer)
    scroll = Scroll(wheel_keys, pad_x_range, pad_y_range)
    resize_move = ResizeMoveArea(screen_area,
                                 fit_to_pad_aspect,
                                 pad_aspect, screen_width, screen_height,
                                 commit_area, x_axis, y_axis)
    undo = Undo(wheel_keys.undo, pad_x_range)
    overlay = AreaOverlay()

    RUN_DIR.mkdir(parents=True, exist_ok=True)
    PID_FILE.write_text(str(os.getpid()))
    stop = {"flag": False}

    def on_term(_sig, _frm):
        stop["flag"] = True

    signal.signal(signal.SIGTERM, on_term)
    signal.signal(signal.SIGINT, on_term)

    def push_state(extra=None):
        state = {"mode": "tablet",
                 "screen": {k: round(v, 4) for k, v in screen_area.items()},
                 "live": None}
        if extra:
            state.update(extra)
        write_calib(state)

    tracker = FingerTracker(x_axis, y_axis)
    keyboards = {}
    shift_held_keys = set()

    def open_keyboards():
        from evdev import InputDevice, ecodes, list_devices
        for path in list_devices():
            if path in keyboards:
                continue
            try:
                keyboard = InputDevice(path)
            except OSError:
                keyboards[path] = None
                continue
            try:
                keys = set(keyboard.capabilities().get(ecodes.EV_KEY, []))
            except OSError:
                keyboard.close()
                keyboards[path] = None
                continue
            if (keys & {ecodes.KEY_LEFTSHIFT, ecodes.KEY_RIGHTSHIFT}
                    and "virtual" not in keyboard.name.lower()):
                keyboards[path] = keyboard
            else:
                keyboard.close()
                keyboards[path] = None

    def cleanup(close_pad=True):
        CALIB_FILE.unlink(missing_ok=True)
        PID_FILE.unlink(missing_ok=True)
        overlay.stop()
        if close_pad:
            pad.close()
        for keyboard in keyboards.values():
            if keyboard is not None:
                try:
                    keyboard.close()
                except Exception:
                    pass
        pointer.close()
        wheel_keys.close()

    from evdev import ecodes
    pad.grab()
    if not cfg.get("calibrated"):
        cfg["screen"] = {k: round(v, 4) for k, v in screen_area.items()}
        cfg["calibrated"] = True
        save_cfg(cfg)
    push_state()
    overlay.start()

    print(f"tablet ON pid={os.getpid()} pad={pad.path} ({pad.name}, "
          f"{'deviceName' if cfg['deviceName'] else 'auto'}) "
          f"area={screen_area} "
          f"wayland={wayland}", flush=True)
    print("1 finger: pointer (pad buttons = click-drag) · draw: double-tap hold / "
          "Shift / CapsLock · "
          "eraser mode: still finger + 2 quick taps (right button = momentary) · "
          "2 fingers: scroll page, spread/pinch = zoom · 3 fingers: corner anchor + "
          "two movers = resize/move area · 3-finger tap: Ctrl+Z · "
          "2 side + 3rd vertical sweep: off · 4 fingers: exit", flush=True)

    last_overlay_push = [0.0]
    last_keyboard_scan = [0.0]
    open_keyboards()
    try:
        while not stop["flag"]:
            fds = [pad.fd] + [k.fd for k in keyboards.values() if k]
            ready, _, _ = select.select(fds, [], [], 1.0)
            if not ready:
                overlay.ensure()
                if time.monotonic() - last_keyboard_scan[0] > 10:
                    last_keyboard_scan[0] = time.monotonic()
                    open_keyboards()
                continue
            for path, keyboard in list(keyboards.items()):
                if keyboard is None or keyboard.fd not in ready:
                    continue
                try:
                    key_events = list(drain(keyboard))
                except OSError:
                    print(f"kbd-watch(serve): {path} disconnected", flush=True)
                    keyboards.pop(path, None)
                    continue
                for ev in key_events:
                    if ev.type == ecodes.EV_KEY and ev.code in (
                            ecodes.KEY_LEFTSHIFT, ecodes.KEY_RIGHTSHIFT):
                        if ev.value:
                            shift_held_keys.add(ev.code)
                        else:
                            shift_held_keys.discard(ev.code)
            if pad.fd not in ready:
                continue
            try:
                pad_events = list(drain(pad))
            except OSError:
                print("pad gone; stopping tablet", flush=True)
                stop["flag"] = True
                continue
            pad_touched = False
            for ev in pad_events:
                if DEBUG:
                    print("pad:", ev, flush=True)
                pad_touched = True
                if ev.type == ecodes.EV_KEY and ev.code in (
                        ecodes.BTN_LEFT, ecodes.BTN_RIGHT):
                    drawing.handle_button(ev.code, ev.value, ecodes)
                elif tracker.handle(ev):
                    if len(tracker.live_slots) >= 4:
                        stop["flag"] = True
                        continue
                    now = time.monotonic()
                    ids, pts = tracker.snapshot()
                    n = len(pts)
                    if n == 3:
                        drawing.on_three_fingers()
                        scroll.reset()
                        undo.on_three_fingers(ids, pts, now)
                        if power_toggle_fires(pts, x_axis, y_axis, now):
                            print("3 fingers: side+swipe -> toggle fired",
                                  flush=True)
                            notify("OFF — normal touchpad")
                            stop["flag"] = True
                        elif (power_toggle_pending(pts, x_axis, y_axis, now)
                              or undo.is_pending()):
                            resize_move.hold()
                        else:
                            resize_move.frame(ids, pts, now)
                        continue
                    undo.on_finger_count(n, now)
                    resize_move.frame(ids, pts, now)
                    in_erase_episode = drawing.frame(
                        ids, pts, now, pad_x_range, bool(shift_held_keys))
                    if n == 2 and not in_erase_episode:
                        scroll.frame(pts, now)
                    else:
                        scroll.reset()
            if (pad_touched and tracker.live_slots
                    and time.monotonic() - last_overlay_push[0] > 0.05):
                last_overlay_push[0] = time.monotonic()
                x, y = tracker.last_reported_point()
                _, _, screen_fracs = pointer.map_pos(x, y)
                push_state({"live": [round(screen_fracs[0], 4),
                                     round(screen_fracs[1], 4)]})
    finally:
        try:
            resize_move.reset()
            pointer.hide()
        finally:
            try:
                pad.ungrab()
            except Exception:
                pass
            cleanup()
        print("tablet OFF", flush=True)
