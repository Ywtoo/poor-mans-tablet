"""The daemon proper: power on/off (hotkey, dbus, gesture, systemd), the
tablet serve loop that dispatches finger frames to the independent gesture
modules, and the CLI. Public functions are in English on purpose."""
import os
import select
import shlex
import signal
import subprocess
import sys
import threading
import time

from . import device_detection
from .config import (APP_ID, CALIB_FILE, DEBUG, LOG_FILE, PID_FILE, RUN_DIR,
                     drain, load_cfg, notify, running_pid, save_cfg,
                     write_calib)
from .gesture_draw import Drawing
from .gesture_power_toggle import power_toggle_fires, power_toggle_pending
from .gesture_resize_move_area import ResizeMoveArea
from .gesture_scroll import Scroll
from .gesture_undo import Undo
from .multitouch import FingerTracker
from .synthetic_input import SyntheticInput
from .virtual_tablet import VirtualTablet

# ---------------------------------------------------------------- on/off
def spawn_serve():
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    log = open(LOG_FILE, "ab")
    me = f"{sys.executable} {os.path.abspath(sys.argv[0])} serve"
    try:
        import grp
        if grp.getgrnam("input").gr_gid in os.getgroups():
            subprocess.Popen(shlex.split(me), stdout=log, stderr=log,
                             start_new_session=True)
        else:
            subprocess.Popen(["sg", "input", "-c", me], stdout=log, stderr=log,
                             start_new_session=True)
    except Exception as e:
        notify(f"failed to start: {e}")
        return False
    return True


ON_TEXT = ("ON — 1 finger moves the pointer; the pad buttons click-drag with it. "
          "Draw: two quick taps (keep finger down) or SHIFT held (CapsLock works "
          "too). Eraser MODE: one finger stays still + the other taps twice "
          "quickly; momentary: hold right pad button while dragging. "
          "2 fingers: scroll the page · spread/pinch: zoom (Ctrl+wheel) · "
          "3 fingers: one parked in a pad corner (anchor) + the other two "
          "move apart/together to resize and slide the mapped area · quick "
          "3-finger tap: undo (Ctrl+Z) · 2 fingers on one side + 3rd sweeping "
          "vertically: turn off · 4 fingers: emergency exit.")


def toggle():
    pid = running_pid()
    if pid:
        os.kill(pid, signal.SIGTERM)
        notify("OFF — normal touchpad. Two fingers parked on one side + the "
               "3rd sweeping vertically turns it back on.")
        return
    cfg = load_cfg()
    if spawn_serve():
        notify(ON_TEXT, timeout=5000)


def recalibrate():
    cfg = load_cfg()
    pid = running_pid()
    if pid:
        os.kill(pid, signal.SIGTERM)
        time.sleep(0.5)
    cfg["screen"] = {"x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0}
    cfg["calibrated"] = False
    save_cfg(cfg)
    notify("Area restarts at max size; adjust with the 3-finger "
           "corner-anchor gesture.")


def reselect():
    """Ctrl+Alt+Shift+R: stop (if running) and restart with a reset area."""
    pid = running_pid()
    if pid:
        os.kill(pid, signal.SIGTERM)
        time.sleep(0.5)
    cfg = load_cfg()
    cfg["screen"] = {"x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0}
    cfg["calibrated"] = False
    save_cfg(cfg)
    if spawn_serve():
        notify("AREA RESET — resize/move with 3 fingers: one in a pad corner, two moving.")


# ---------------------------------------------------------------- serve loop
def serve():
    cfg = load_cfg()
    pad = device_detection.find_pad(cfg["deviceName"])
    if pad is None:
        print("serve: no touchpad found; MT nodes seen:",
              device_detection.mt_device_names(), flush=True)
        notify("Touchpad not found or no access (input group?) — "
               "daemon.log lists the devices seen", timeout=5000)
        sys.exit(1)

    x_axis, y_axis = device_detection.pad_ranges(pad)
    pad_x_range = max(1, x_axis.max - x_axis.min)
    pad_y_range = max(1, y_axis.max - y_axis.min)
    pad_aspect = (x_axis.max - x_axis.min) / float(y_axis.max - y_axis.min)
    screen_width, screen_height = device_detection.screen_size()
    wayland = device_detection.is_wayland()

    screen_area = dict(cfg["screen"])
    screen_area = device_detection.fit_to_pad_aspect(
        screen_area, pad_aspect, screen_width, screen_height)
    tablet = VirtualTablet(x_axis, y_axis, cfg, screen_area,
                           (screen_width, screen_height))
    synthetic_input = SyntheticInput(pad.name)

    def commit_area(new_area):
        fresh = load_cfg()
        fresh["screen"] = {k: round(v, 4) for k, v in new_area.items()}
        fresh["calibrated"] = True
        save_cfg(fresh)
        print(f"area adjusted: {fresh['screen']}", flush=True)
        push_state()

    drawing = Drawing(tablet)
    scroll = Scroll(synthetic_input, pad_x_range, pad_y_range)
    resize_move = ResizeMoveArea(screen_area,
                                 device_detection.fit_to_pad_aspect,
                                 pad_aspect, screen_width, screen_height,
                                 commit_area, x_axis, y_axis)
    undo = Undo(synthetic_input.undo, pad_x_range)
    overlay = device_detection.AreaOverlay(wayland)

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
        tablet.close()
        synthetic_input.close()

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
                            notify("OFF — 2 fingers on one side + vertical sweep")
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
                _, _, screen_fracs = tablet.map_pos(x, y)
                push_state({"live": [round(screen_fracs[0], 4),
                                     round(screen_fracs[1], 4)]})
    finally:
        try:
            resize_move.reset()
            tablet.hide()
        finally:
            try:
                pad.ungrab()
            except Exception:
                pass
            cleanup()
        print("tablet OFF", flush=True)


# ---------------------------------------------------------------- watcher loops
DBUS_SERVICE = APP_ID
DBUS_PATH = "/dev/gabriel/touchpadtablet"
DBUS_IFACE = "dev.gabriel.TouchpadTablet"

NODE_XML = f"""
<node>
  <interface name="{DBUS_IFACE}">
    <method name="Toggle"/>
    <method name="Status"><arg name="running" type="s" direction="out"/></method>
  </interface>
</node>
"""

KEYBOARD_STOP = threading.Event()


def keyboard_watch_loop():
    """Passively watch real keyboards for Ctrl+Alt+Shift+T / +R (no grab)."""
    from evdev import InputDevice, ecodes, list_devices

    MOD_KEYS = {
        ecodes.KEY_LEFTCTRL, ecodes.KEY_RIGHTCTRL,
        ecodes.KEY_LEFTALT, ecodes.KEY_RIGHTALT,
        ecodes.KEY_LEFTSHIFT, ecodes.KEY_RIGHTSHIFT,
    }
    CTRL = {ecodes.KEY_LEFTCTRL, ecodes.KEY_RIGHTCTRL}
    ALT = {ecodes.KEY_LEFTALT, ecodes.KEY_RIGHTALT}
    SHIFT = {ecodes.KEY_LEFTSHIFT, ecodes.KEY_RIGHTSHIFT}
    TRIGGER = ecodes.KEY_T
    TRIGGER_R = ecodes.KEY_R
    held = set()
    keyboards = {}
    armed = True
    last_fire = [0.0]
    stop = KEYBOARD_STOP

    while not stop.is_set():
        for path in list_devices():
            if path in keyboards:
                continue
            try:
                keyboard = InputDevice(path)
            except OSError:
                keyboards[path] = None
                continue
            keys = set(keyboard.capabilities().get(ecodes.EV_KEY, []))
            if (TRIGGER in keys and keys & CTRL and keys & ALT and keys & SHIFT
                    and "virtual" not in keyboard.name.lower()):
                keyboards[path] = keyboard
                print(f"keyboard-watch: {path} ({keyboard.name})", flush=True)
            else:
                keyboard.close()
                keyboards[path] = None
        fds = [k.fd for k in keyboards.values() if k is not None]
        if not fds:
            stop.wait(5)
            continue
        ready, _, _ = select.select(fds, [], [], 5)
        for path, keyboard in list(keyboards.items()):
            if keyboard is None or keyboard.fd not in ready:
                continue
            try:
                events = list(drain(keyboard))
            except OSError:
                print(f"keyboard-watch: {path} disconnected", flush=True)
                keyboards.pop(path, None)
                continue
            for ev in events:
                if ev.type != ecodes.EV_KEY:
                    continue
                if ev.code in MOD_KEYS:
                    if ev.value == 1:
                        held.add(ev.code)
                    elif ev.value == 0:
                        held.discard(ev.code)
                if ev.code in (TRIGGER, TRIGGER_R):
                    if (ev.value == 1 and (held & CTRL) and (held & ALT)
                            and (held & SHIFT) and armed):
                        now = time.monotonic()
                        if now - last_fire[0] > 0.5:
                            armed = False
                            last_fire[0] = now
                            reselect() if ev.code == TRIGGER_R else toggle()
                    elif ev.value == 0:
                        armed = True


def pad_gesture_watch_loop():
    """Tablet OFF: 2 fingers anchored on one side + 3rd sweeping vertically
    turns it on. Does not grab; when the tablet is ON the serve loop grabs and
    this thread just sees silence (running_pid is checked too)."""
    cfg = load_cfg()
    pad = None
    tracker = None
    x_axis = y_axis = None
    last_fire = 0.0
    while not KEYBOARD_STOP.is_set():
        if pad is None:
            pad = device_detection.find_pad(cfg["deviceName"])
            if pad is None:
                KEYBOARD_STOP.wait(3)
                continue
            x_axis, y_axis = device_detection.pad_ranges(pad)
            tracker = FingerTracker(x_axis, y_axis)
            print(f"pad-gesture-watch: {pad.path} ({pad.name})", flush=True)
        ready, _, _ = select.select([pad.fd], [], [], 2.0)
        if not ready:
            continue
        try:
            events = list(drain(pad))
        except OSError:
            print("pad-gesture-watch: pad disconnected", flush=True)
            try:
                pad.close()
            except Exception:
                pass
            pad = None
            continue
        if running_pid() is not None:
            tracker.reset()
            continue
        for ev in events:
            if tracker.handle(ev):
                now = time.monotonic()
                _ids, pts = tracker.snapshot()
                if power_toggle_fires(pts, x_axis, y_axis, now):
                    if running_pid() is None and now - last_fire > 1.5:
                        last_fire = now
                        print("pad-gesture-watch: 3-finger gesture fired",
                              flush=True)
                        toggle()
    if pad is not None:
        try:
            pad.close()
        except Exception:
            pass


def import_display_env():
    try:
        subprocess.run(
            ["systemctl", "--user", "import-environment",
             "WAYLAND_DISPLAY", "DISPLAY", "XAUTHORITY", "XDG_SESSION_TYPE",
             "XDG_CURRENT_DESKTOP"],
            check=False, capture_output=True, timeout=5,
        )
    except Exception:
        pass


def run_service():
    import_display_env()
    threading.Thread(target=keyboard_watch_loop, daemon=True, name="kbd-watch").start()
    threading.Thread(target=pad_gesture_watch_loop, daemon=True, name="pad-gesture-watch").start()
    try:
        import gi
        gi.require_version("GLib", "2.0")
        gi.require_version("Gio", "2.0")
        from gi.repository import GLib, Gio
    except Exception as e:
        notify(f"gi/GLib unavailable: {e}", timeout=5000)
        return

    app = Gio.Application(application_id=DBUS_SERVICE)

    def on_startup(application):
        conn = application.get_dbus_connection()
        node = Gio.DBusNodeInfo.new_for_xml(NODE_XML)

        def handle(_c, _s, _p, _i, method, _params, invocation):
            if method == "Toggle":
                toggle()
                invocation.return_value(GLib.Variant("()", ()))
            elif method == "Status":
                pid = running_pid()
                invocation.return_value(GLib.Variant("(s)", (str(pid) if pid else "",)))
            else:
                invocation.return_dbus_error("org.freedesktop.DBus.Error.UnknownMethod", method)

        conn.register_object(DBUS_PATH, node.interfaces[0], handle, None, None)
        application.hold()
        print("dbus Toggle ready; hotkey Ctrl+Alt+Shift+T via keyboard-watch",
              flush=True)

    app.connect("startup", on_startup)
    app.connect("activate", lambda a: None)
    app.run([])


def main(argv=None):
    argv = sys.argv if argv is None else argv
    action = argv[1] if len(argv) > 1 else "toggle"
    if action == "run":
        run_service()
    elif action == "serve":
        serve()
    elif action == "toggle":
        toggle()
    elif action == "calibrate":
        recalibrate()
    elif action == "reselect":
        reselect()
    elif action == "status":
        pid = running_pid()
        print(f"tablet running pid={pid}" if pid else "tablet stopped")
        sys.exit(0 if pid else 1)
    else:
        print(f"unknown action: {action}", file=sys.stderr)
        sys.exit(2)
