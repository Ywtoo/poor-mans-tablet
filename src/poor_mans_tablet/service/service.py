"""The resident service systemd runs: the D-Bus entry point and the two
watchers that keep working while the tablet is OFF."""
import select
import threading
import time

from ..cli import reselect, toggle
from ..core.desktop import import_display_env, notify
from ..devices import detect
from ..devices.events import drain
from ..devices.fingers import FingerTracker
from ..devices.keyboard import KeyboardMonitor
from ..devices.shortcuts import parse_shortcut, shortcut_matches
from ..gestures.power_toggle import power_toggle_fires
from ..core.state import running_pid
from ..core.config import APP_ID, DEFAULT_CFG, load_cfg


DBUS_SERVICE = APP_ID
DBUS_PATH = "/io/github/ywtoo/PoorMansTablet"
DBUS_IFACE = "io.github.ywtoo.PoorMansTablet"

NODE_XML = f"""
<node>
  <interface name="{DBUS_IFACE}">
    <method name="Toggle"/>
    <method name="Status"><arg name="running" type="s" direction="out"/></method>
  </interface>
</node>
"""

# Never set: systemd owns the process lifetime and ends both watcher threads
# with it. The Event only provides interruptible waits.
KEYBOARD_STOP = threading.Event()


def keyboard_watch_loop():
    """Passively watch physical keyboards for configured global shortcuts."""
    from evdev import ecodes

    config = load_cfg()
    bindings = {}
    for action, config_key in (("toggle", "toggleShortcut"),
                               ("reset", "resetShortcut")):
        default = DEFAULT_CFG[config_key]
        try:
            bindings[action] = parse_shortcut(config.get(config_key, default), True)
        except ValueError as error:
            print(f"service: invalid {config_key}: {error}; using default", flush=True)
            bindings[action] = parse_shortcut(default, True)
    required_keys = set().union(*map(set, bindings.values()))
    keyboards = KeyboardMonitor((), required_keys=required_keys)
    trigger_codes = {action: chord[-1] for action, chord in bindings.items()}
    armed = True
    last_fire = 0.0
    try:
        while not KEYBOARD_STOP.is_set():
            keyboards.scan()
            if not keyboards.file_descriptors:
                KEYBOARD_STOP.wait(5)
                continue
            ready_descriptors, _, _ = select.select(keyboards.file_descriptors, [], [], 5)
            for event in keyboards.events(ready_descriptors):
                if event.type != ecodes.EV_KEY or event.code not in trigger_codes.values():
                    continue
                held_keys = keyboards.held_keys
                matching_actions = [action for action, chord in bindings.items()
                                    if event.code == trigger_codes[action]
                                    and shortcut_matches(held_keys, chord)]
                if event.value == 1 and matching_actions and armed:
                    current_time = time.monotonic()
                    if current_time - last_fire > 0.5:
                        armed = False
                        last_fire = current_time
                        if "reset" in matching_actions:
                            reselect()
                        elif "toggle" in matching_actions:
                            toggle()
                elif event.value == 0 and event.code in trigger_codes.values():
                    armed = True
    finally:
        keyboards.close()


def pad_gesture_watch_loop():
    """Tablet OFF: 2 fingers anchored on one side + 3rd sweeping vertically
    turns it on. Does not grab; when the tablet is ON the serve loop grabs and
    this thread just sees silence (running_pid is checked too)."""
    config = load_cfg()
    touchpad = None
    finger_tracker = None
    x_axis = y_axis = None
    last_fire = 0.0
    while not KEYBOARD_STOP.is_set():
        if touchpad is None:
            touchpad = detect.find_pad(config["deviceName"])
            if touchpad is None:
                KEYBOARD_STOP.wait(3)
                continue
            x_axis, y_axis = detect.pad_ranges(touchpad)
            finger_tracker = FingerTracker(x_axis, y_axis)
            print(f"pad-gesture-watch: {touchpad.path} ({touchpad.name})", flush=True)
        ready_descriptors, _, _ = select.select([touchpad.fd], [], [], 2.0)
        if not ready_descriptors:
            continue
        try:
            events = list(drain(touchpad))
        except OSError:
            print("pad-gesture-watch: pad disconnected", flush=True)
            try:
                touchpad.close()
            except OSError:
                pass
            touchpad = None
            continue
        tablet_running = running_pid() is not None
        if tablet_running:
            finger_tracker.reset()
            continue
        for event in events:
            if finger_tracker.handle(event):
                current_time = time.monotonic()
                touch_frame = finger_tracker.touch_frame
                if power_toggle_fires(touch_frame.points, x_axis, y_axis, current_time):
                    if not tablet_running and current_time - last_fire > 1.5:
                        last_fire = current_time
                        print("pad-gesture-watch: 3-finger gesture fired",
                              flush=True)
                        toggle()
    if touchpad is not None:
        try:
            touchpad.close()
        except OSError:
            pass


def run_service():
    threading.Thread(target=keyboard_watch_loop, daemon=True, name="kbd-watch").start()
    threading.Thread(target=pad_gesture_watch_loop, daemon=True, name="pad-gesture-watch").start()
    # Input watchers do not need the graphical environment; let shortcuts work
    # while systemd exports DISPLAY/WAYLAND_DISPLAY in the background.
    import_display_env()
    try:
        import gi
        gi.require_version("GLib", "2.0")
        gi.require_version("Gio", "2.0")
        from gi.repository import GLib, Gio
    except Exception as error:
        notify(f"gi/GLib unavailable: {error}", timeout=5000)
        return

    application = Gio.Application(application_id=DBUS_SERVICE)

    def on_startup(application):
        conn = application.get_dbus_connection()
        node = Gio.DBusNodeInfo.new_for_xml(NODE_XML)

        def handle(_connection, _sender, _object_path, _interface, method, _parameters, invocation):
            if method == "Toggle":
                toggle()
                invocation.return_value(GLib.Variant("()", ()))
            elif method == "Status":
                tablet_pid = running_pid()
                invocation.return_value(
                    GLib.Variant("(s)", (str(tablet_pid) if tablet_pid else "",)))
            else:
                invocation.return_dbus_error(
                    "org.freedesktop.DBus.Error.UnknownMethod",
                    f"unknown method {method}")

        conn.register_object(DBUS_PATH, node.interfaces[0], handle, None, None)
        application.hold()
        toggle_shortcut = load_cfg()["toggleShortcut"]
        print(f"dbus Toggle ready; keyboard toggle: {toggle_shortcut}", flush=True)

    application.connect("startup", on_startup)
    application.connect("activate", lambda _application: None)
    application.run([])
