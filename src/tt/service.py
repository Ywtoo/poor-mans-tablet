"""The resident service systemd runs: the D-Bus entry point and the two
watchers that keep working while the tablet is OFF."""
import select
import subprocess
import threading
import time

from .cli import reselect, toggle
from .devices import detect
from .devices.fingers import FingerTracker
from .gestures.power_toggle import power_toggle_fires
from .settings import APP_ID, drain, load_cfg, notify, running_pid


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
            pad = detect.find_pad(cfg["deviceName"])
            if pad is None:
                KEYBOARD_STOP.wait(3)
                continue
            x_axis, y_axis = detect.pad_ranges(pad)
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
