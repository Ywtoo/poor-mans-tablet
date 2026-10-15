"""Base: power on/off (hotkey, dbus, gesture, systemd), the tablet serve loop
that dispatches finger frames to the independent gesture modules, and the CLI.
Public functions are in English on purpose."""
import os
import select
import shlex
import signal
import subprocess
import sys
import threading
import time

from . import backend, gesture_toggle
from .config import (APP_ID, CALIB_FILE, DEBUG, LOG_FILE, PID_FILE, RUN_DIR,
                     drain, load_cfg, notify, running_pid, save_cfg,
                     write_calib)
from .gesture_area import Area
from .gesture_scroll import Scroll
from .gesture_tap import Tap
from .gesture_undo import Undo
from .surface import Synth, Tablet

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


ON_TEXT = ("ON — 1 finger moves the pointer. Draw: left pad button, two quick "
          "taps (keep finger down) or SHIFT held (CapsLock works too). Eraser "
          "MODE: one finger stays still + the other taps twice quickly; "
          "momentary: hold right pad button. 2 fingers: scroll the page · "
          "3 fingers: pinch/move the mapped area · quick 3-finger tap: undo "
          "(Ctrl+Z) · 2 fingers on one side + 3rd sweeping vertically: turn "
          "off · 4 fingers: emergency exit.")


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
    notify("Area restarts at max size; adjust with the 3-finger pinch.")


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
        notify("AREA RESET — resize/move with the 3-finger pinch.")


# ---------------------------------------------------------------- serve loop
def serve():
    cfg = load_cfg()
    dev = backend.find_pad(cfg["deviceName"].lower())
    if dev is None:
        notify("Touchpad not found or no access (input group?)", timeout=5000)
        sys.exit(1)

    ax, ay = backend.pad_ranges(dev)
    pad_ar = (ax.max - ax.min) / float(ay.max - ay.min)
    SW, SH = backend.screen_size()
    wayland = backend.is_wayland()

    tablet = Tablet(ax, ay, cfg, None)
    scr = dict(cfg["screen"])
    scr = backend.fix_ar(scr, pad_ar, SW, SH)
    tablet.scr = scr
    synth = Synth()

    def commit_area(s):
        cfg2 = load_cfg()
        cfg2["screen"] = {k: round(v, 4) for k, v in s.items()}
        cfg2["calibrated"] = True
        save_cfg(cfg2)
        print(f"area adjusted: {cfg2['screen']}", flush=True)
        push_state()

    tap = Tap(tablet)
    scroll = Scroll(synth, max(1, ax.max - ax.min), max(1, ay.max - ay.min))
    area = Area(scr, backend.fix_ar, pad_ar, SW, SH, commit_area,
                max(1, ax.max - ax.min), max(1, ay.max - ay.min))
    undo = Undo(synth.undo, max(1, ax.max - ax.min))
    overlay = backend.Overlay(wayland)

    RUN_DIR.mkdir(parents=True, exist_ok=True)
    PID_FILE.write_text(str(os.getpid()))
    stop = {"flag": False}

    def on_term(_sig, _frm):
        stop["flag"] = True

    signal.signal(signal.SIGTERM, on_term)
    signal.signal(signal.SIGINT, on_term)

    def push_state(extra=None):
        st = {"mode": "tablet", "screen": {k: round(v, 4) for k, v in scr.items()},
              "live": None}
        if extra:
            st.update(extra)
        write_calib(st)

    slots, live, down_t, down_y = {}, set(), {}, {}
    cur = 0
    kbs = {}
    kbd_shift = set()

    def open_keyboards():
        from evdev import InputDevice as IDev, ecodes, list_devices
        for path in list_devices():
            if path in kbs:
                continue
            try:
                kd = IDev(path)
            except OSError:
                kbs[path] = None
                continue
            try:
                keys = set(kd.capabilities().get(ecodes.EV_KEY, []))
            except OSError:
                kd.close()
                kbs[path] = None
                continue
            if (keys & {ecodes.KEY_LEFTSHIFT, ecodes.KEY_RIGHTSHIFT}
                    and "virtual" not in kd.name.lower()):
                kbs[path] = kd
            else:
                kd.close()
                kbs[path] = None

    def cleanup(close_pad=True):
        CALIB_FILE.unlink(missing_ok=True)
        PID_FILE.unlink(missing_ok=True)
        overlay.stop()
        if close_pad:
            dev.close()
        for k in kbs.values():
            if k is not None:
                try:
                    k.close()
                except Exception:
                    pass
        tablet.close()
        synth.close()

    from evdev import ecodes
    dev.grab()
    if not cfg.get("calibrated"):
        cfg["screen"] = {k: round(v, 4) for k, v in scr.items()}
        cfg["calibrated"] = True
        save_cfg(cfg)
    push_state()
    overlay.start()

    print(f"tablet ON pid={os.getpid()} pad={dev.path} area={scr} "
          f"wayland={wayland}", flush=True)
    print("1 finger: pointer · draw: left button / double-tap / Shift / CapsLock · "
          "eraser mode: still finger + 2 quick taps (right button = momentary) · "
          "2 fingers: scroll page · 3 fingers: pinch/move area · "
          "3-finger tap: Ctrl+Z · 2 side + 3rd vertical sweep: off · "
          "4 fingers: exit", flush=True)

    last_live = [0.0]
    last_kbd_scan = [0.0]
    open_keyboards()
    try:
        while not stop["flag"]:
            fds = [dev.fd] + [kd.fd for kd in kbs.values() if kd]
            rs, _, _ = select.select(fds, [], [], 1.0)
            if not rs:
                overlay.ensure()
                if time.monotonic() - last_kbd_scan[0] > 10:
                    last_kbd_scan[0] = time.monotonic()
                    open_keyboards()
                continue
            for path, kd in list(kbs.items()):
                if kd is None or kd.fd not in rs:
                    continue
                try:
                    kev = list(drain(kd))
                except OSError:
                    print(f"kbd-watch(serve): {path} disconnected", flush=True)
                    kbs.pop(path, None)
                    continue
                for ev in kev:
                    if ev.type == ecodes.EV_KEY and ev.code in (
                            ecodes.KEY_LEFTSHIFT, ecodes.KEY_RIGHTSHIFT):
                        if ev.value:
                            kbd_shift.add(ev.code)
                        else:
                            kbd_shift.discard(ev.code)
            touched = False
            if dev.fd not in rs:
                continue
            try:
                pad_events = list(drain(dev))
            except OSError:
                print("pad gone; stopping tablet", flush=True)
                stop["flag"] = True
                continue
            for ev in pad_events:
                if DEBUG:
                    print("pad:", ev, flush=True)
                touched = True
                if ev.type == ecodes.EV_ABS:
                    if ev.code == ecodes.ABS_MT_SLOT:
                        cur = ev.value
                    elif ev.code == ecodes.ABS_MT_TRACKING_ID:
                        if ev.value >= 0:
                            live.add(cur)
                            down_t[cur] = time.monotonic()
                            down_y[cur] = None
                        else:
                            live.discard(cur)
                            slots.pop(cur, None)
                            down_t.pop(cur, None)
                            down_y.pop(cur, None)
                    elif ev.code == ecodes.ABS_MT_POSITION_X:
                        slots.setdefault(cur, [ax.min, ay.min])[0] = ev.value
                    elif ev.code == ecodes.ABS_MT_POSITION_Y:
                        slots.setdefault(cur, [ax.min, ay.min])[1] = ev.value
                        if cur in down_y and down_y[cur] is None:
                            down_y[cur] = ev.value
                elif ev.type == ecodes.EV_KEY and ev.code in (
                        ecodes.BTN_LEFT, ecodes.BTN_RIGHT):
                    tap.button(ev.code, ev.value, ecodes)
                elif ev.type == ecodes.EV_SYN and ev.code == ecodes.SYN_REPORT:
                    if len(live) >= 4:
                        stop["flag"] = True
                        continue
                    now = time.monotonic()
                    ids = [s for s in sorted(live) if s in slots]
                    pts = [(slots[s][0], slots[s][1], down_y.get(s),
                            down_t.get(s)) for s in ids]
                    n = len(pts)
                    if n == 3:
                        tap.three()
                        scroll.reset()
                        undo.frame3(ids, pts, now)
                        if gesture_toggle.swipe3_check(pts, ax, ay, now):
                            print("3 fingers: side+swipe -> toggle fired",
                                  flush=True)
                            notify("OFF — 2 fingers on one side + vertical sweep")
                            stop["flag"] = True
                        elif (gesture_toggle.swipe3_pending(pts, ax, ay, now)
                              or undo.pending()):
                            area.hold()
                        else:
                            area.frame(pts, now)
                        continue
                    undo.released(n, now)
                    area.frame(pts, now)
                    ep = tap.frame(ids, pts, now,
                                   max(1, ax.max - ax.min), bool(kbd_shift))
                    if n == 2 and not ep:
                        scroll.frame(pts, now)
                    else:
                        scroll.reset()
            if touched and live and time.monotonic() - last_live[0] > 0.05:
                last_live[0] = time.monotonic()
                x, y = slots.get(cur, (ax.min, ay.min))
                _, _, frac = tablet.map_pos(x, y)
                push_state({"live": [round(frac[0], 4), round(frac[1], 4)]})
    finally:
        try:
            area.reset()
            tap.t.hide()
        finally:
            try:
                dev.ungrab()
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
                d = InputDevice(path)
            except OSError:
                keyboards[path] = None
                continue
            keys = set(d.capabilities().get(ecodes.EV_KEY, []))
            if (TRIGGER in keys and keys & CTRL and keys & ALT and keys & SHIFT
                    and "virtual" not in d.name.lower()):
                keyboards[path] = d
                print(f"keyboard-watch: {path} ({d.name})", flush=True)
            else:
                d.close()
                keyboards[path] = None
        fds = [d.fd for d in keyboards.values() if d is not None]
        if not fds:
            stop.wait(5)
            continue
        rs, _, _ = select.select(fds, [], [], 5)
        for path, dev in list(keyboards.items()):
            if dev is None or dev.fd not in rs:
                continue
            try:
                events = list(drain(dev))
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
    from evdev import ecodes

    cfg = load_cfg()
    dev = None
    ax = ay = None
    slots, live, down_t, down_y, cur = {}, set(), {}, {}, 0
    last_fire = 0.0
    while not KEYBOARD_STOP.is_set():
        if dev is None:
            dev = backend.find_pad(cfg["deviceName"].lower())
            if dev is None:
                KEYBOARD_STOP.wait(3)
                continue
            ax, ay = backend.pad_ranges(dev)
            slots, live, down_t, down_y, cur = {}, set(), {}, {}, 0
            print(f"pad-gesture-watch: {dev.path} ({dev.name})", flush=True)
        rs, _, _ = select.select([dev.fd], [], [], 2.0)
        if not rs:
            continue
        try:
            events = list(drain(dev))
        except OSError:
            print("pad-gesture-watch: pad disconnected", flush=True)
            try:
                dev.close()
            except Exception:
                pass
            dev = None
            continue
        if running_pid() is not None:
            slots.clear()
            live.clear()
            down_t.clear()
            down_y.clear()
            continue
        for ev in events:
            if ev.type == ecodes.EV_ABS:
                if ev.code == ecodes.ABS_MT_SLOT:
                    cur = ev.value
                elif ev.code == ecodes.ABS_MT_TRACKING_ID:
                    if ev.value >= 0:
                        live.add(cur)
                        down_t[cur] = time.monotonic()
                        down_y[cur] = None
                    else:
                        live.discard(cur)
                        slots.pop(cur, None)
                        down_t.pop(cur, None)
                        down_y.pop(cur, None)
                elif ev.code == ecodes.ABS_MT_POSITION_X:
                    slots.setdefault(cur, [ax.min, ay.min])[0] = ev.value
                elif ev.code == ecodes.ABS_MT_POSITION_Y:
                    slots.setdefault(cur, [ax.min, ay.min])[1] = ev.value
                    if cur in down_y and down_y[cur] is None:
                        down_y[cur] = ev.value
            elif ev.type == ecodes.EV_SYN and ev.code == ecodes.SYN_REPORT:
                now = time.monotonic()
                pts = [(slots[s][0], slots[s][1], down_y.get(s), down_t.get(s))
                       for s in sorted(live) if s in slots]
                if gesture_toggle.swipe3_check(pts, ax, ay, now):
                    if running_pid() is None and now - last_fire > 1.5:
                        last_fire = now
                        print("pad-gesture-watch: 3-finger gesture fired",
                              flush=True)
                        toggle()
    if dev is not None:
        try:
            dev.close()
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
