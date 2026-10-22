"""The resident service systemd runs: the D-Bus entry point and the two
watchers that keep working while the tablet is OFF."""
import select
import threading
import time

from .cli import reselect, toggle
from .desktop import import_display_env, notify
from .devices import detect
from .devices.events import drain
from .devices.fingers import FingerTracker
from .devices.keyboard import ALT_KEYS, CTRL_KEYS, SHIFT_KEYS, KeyboardMonitor
from .gestures.power_toggle import power_toggle_fires
from .runtime import running_pid
from .settings import APP_ID, load_cfg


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

KEYBOARD_STOP = threading.Event()


def keyboard_watch_loop():
    """Passively watch real keyboards for Ctrl+Alt+Shift+T / +R (no grab)."""
    from evdev import ecodes

    keyboards = KeyboardMonitor((CTRL_KEYS, ALT_KEYS, SHIFT_KEYS),
                                required_keys=(ecodes.KEY_T,))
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
                if (event.type != ecodes.EV_KEY
                        or event.code not in (ecodes.KEY_T, ecodes.KEY_R)):
                    continue
                held_keys = keyboards.held_keys
                modifiers_held = (held_keys & CTRL_KEYS
                                  and held_keys & ALT_KEYS
                                  and held_keys & SHIFT_KEYS)
                if event.value == 1 and modifiers_held and armed:
                    current_time = time.monotonic()
                    if current_time - last_fire > 0.5:
                        armed = False
                        last_fire = current_time
                        if event.code == ecodes.KEY_R:
                            reselect()
                        else:
                            toggle()
                elif event.value == 0:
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
            except Exception:
                pass
            touchpad = None
            continue
        if running_pid() is not None:
            finger_tracker.reset()
            continue
        for event in events:
            if finger_tracker.handle(event):
                current_time = time.monotonic()
                _finger_ids, finger_points = finger_tracker.snapshot()
                if power_toggle_fires(finger_points, x_axis, y_axis, current_time):
                    if running_pid() is None and current_time - last_fire > 1.5:
                        last_fire = current_time
                        print("pad-gesture-watch: 3-finger gesture fired",
                              flush=True)
                        toggle()
    if touchpad is not None:
        try:
            touchpad.close()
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
                invocation.return_dbus_error("org.freedesktop.DBus.Error.UnknownMethod", method)

        conn.register_object(DBUS_PATH, node.interfaces[0], handle, None, None)
        application.hold()
        print("dbus Toggle ready; hotkey Ctrl+Alt+Shift+T via keyboard-watch",
              flush=True)

    application.connect("startup", on_startup)
    application.connect("activate", lambda _application: None)
    application.run([])
