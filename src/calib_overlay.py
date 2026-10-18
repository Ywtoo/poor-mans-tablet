#!/usr/bin/env python3
"""Drawing tablet overlay (GTK3 + X11: a native X11 window, so it runs on an X11
session and on Wayland through XWayland) — a visual guide only,
never an input target of its own in tablet mode.

Modes (state read from $XDG_RUNTIME_DIR/poor-mans-tablet/calib.json):
  select — translucent background; drag a rectangle on the SCREEN with the
           mouse to define the area; on release the rectangle is written "done".
  tablet — cyan border + help text + a minimap in the corner with the live
           finger. EMPTY input-shaping: clicks/hover pass through the window to
           the application below it (crosshair, I-beam, etc.).

Exits when the daemon deletes the state file.
"""
import glob
import json
import math
import os
from pathlib import Path

RUN_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "poor-mans-tablet"
CALIB_FILE = RUN_DIR / "calib.json"

xa = os.environ.get("XAUTHORITY")
if not xa or not os.path.exists(xa):
    cands = sorted(glob.glob(f"/run/user/{os.getuid()}/xauth_*"),
                   key=os.path.getmtime, reverse=True)
    if cands:
        os.environ["XAUTHORITY"] = cands[0]
    elif xa:
        del os.environ["XAUTHORITY"]
if not os.environ.get("DISPLAY"):
    cands = sorted(glob.glob("/tmp/.X11-unix/X*"))
    if cands:
        os.environ["DISPLAY"] = ":" + os.path.basename(cands[-1])[1:]
# GDK picks the backend when the lib is dlopen'd — must be set before `import gi`
os.environ["GDK_BACKEND"] = "x11"

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import Gdk, GdkX11, GLib, Gtk  # noqa: E402
import Xlib.display  # noqa: E402
from Xlib.ext import shape  # noqa: E402

Gdk.set_allowed_backends("x11")

state = {"data": None, "missing": 0}
geo = {"W": 1366.0, "H": 768.0}
drag = {"active": False, "x0": 0.0, "y0": 0.0, "x1": 0.0, "y1": 0.0,
        "interactive": True}
x11 = {"d": None, "win": None, "empty": None, "solid": None}


def is_interactive():
    d = state["data"] or {}
    return d.get("mode") == "select" and not d.get("done")


def write_done(rect):
    try:
        d = json.loads(CALIB_FILE.read_text())
    except (OSError, json.JSONDecodeError):
        d = {}
    d["done"] = rect
    tmp = CALIB_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d))
    tmp.replace(CALIB_FILE)


def init_x11():
    if x11["d"] is not None:
        return True
    gw = win.get_window()
    if gw is None or not isinstance(gw, GdkX11.X11Window):
        return False
    try:
        d = Xlib.display.Display()
        xw = d.create_resource_object("window", GdkX11.X11Window.get_xid(gw))
        W, H = int(geo["W"]), int(geo["H"])
        empty = xw.create_pixmap(1, 1, 1)
        solid = xw.create_pixmap(max(W, 2), max(H, 2), 1)
        gc = solid.create_gc(foreground=1, background=0)
        solid.fill_rectangle(gc, 0, 0, max(W, 2), max(H, 2))
        x11.update(d=d, win=xw, empty=empty, solid=solid)
        print(f"overlay: x11 ok, xid={xw.id}", flush=True)
        return True
    except Exception as e:
        print("overlay: x11 shape unavailable:", e, flush=True)
        return False


def apply_input_shape():
    if not init_x11():
        print("overlay: no x11 — INPUT SHAPE NOT EMPTY", flush=True)
        return
    mask = x11["solid"] if drag["interactive"] else x11["empty"]
    x11["win"].shape_mask(shape.SO.Set, shape.SK.Input, 0, 0, mask)
    x11["d"].sync()
    print("overlay: input-shape applied:",
          "solid (select)" if drag["interactive"] else "EMPTY (tablet)",
          flush=True)


_ticks = [0]


def poll():
    try:
        state["data"] = json.loads(CALIB_FILE.read_text())
        state["missing"] = 0
    except (OSError, json.JSONDecodeError):
        state["missing"] += 1
        if state["missing"] >= 15:
            Gtk.main_quit()
            return False
    new_inter = is_interactive()
    if new_inter != drag["interactive"]:
        drag["interactive"] = new_inter
        apply_input_shape()
    _ticks[0] += 1
    if _ticks[0] % 50 == 0 and init_x11():  # ~2s: make sure it stays on top
        x11["win"].raise_window()
        x11["d"].flush()
    win.queue_draw()
    return True


def rounded_rect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def draw_text(cr, x, y, text, size, rgba, align="left", max_width=None):
    cr.select_font_face("sans-serif", 0, 0)
    cr.set_font_size(size)
    if max_width:
        # a long line drawn centered runs off both edges; shrink it to fit instead
        width = cr.text_extents(text).width
        if width > max_width:
            cr.set_font_size(size * max_width / width)
    ext = cr.text_extents(text)
    ox = x - (ext.width / 2 if align == "center" else 0)
    oy = y - (ext.height / 2 if align == "center" else 0)
    cr.set_source_rgba(*rgba)
    cr.move_to(ox, oy)
    cr.show_text(text)


def norm_rect():
    W, H = geo["W"], geo["H"]
    x0, x1 = sorted((drag["x0"], drag["x1"]))
    y0, y1 = sorted((drag["y0"], drag["y1"]))
    return {"x0": x0 / W, "y0": y0 / H, "x1": x1 / W, "y1": y1 / H}


def on_draw(_w, cr):
    d = state["data"] or {}
    W, H = geo["W"], geo["H"]
    mode = d.get("mode", "select")
    live = d.get("live")

    # transparent background
    cr.set_source_rgba(0, 0, 0, 0)
    cr.paint()

    if mode == "tablet":
        s = d.get("screen") or {"x0": 0, "y0": 0, "x1": 1, "y1": 1}
        # discreet outline of the mapped area (a guide, not a distraction)
        ax0, ay0, ax1, ay1 = s["x0"] * W, s["y0"] * H, s["x1"] * W, s["y1"] * H
        cr.set_source_rgba(0, 0.9, 0.9, 0.025)
        cr.rectangle(ax0, ay0, ax1 - ax0, ay1 - ay0)
        cr.fill()
        cr.set_line_width(2)
        cr.set_source_rgba(0, 0.9, 0.9, 0.45)
        cr.rectangle(ax0 + 1, ay0 + 1, ax1 - ax0 - 2, ay1 - ay0 - 2)
        cr.stroke()
        for i, line in enumerate((
            "tablet on · 1 finger moves the pointer, the pad buttons click-drag",
            "draw: 2 quick taps (hold the finger down) or SHIFT · CapsLock too",
            "eraser: drag with the right button · 1 still + 2 taps = eraser mode",
            "2 fingers: scroll · spread/pinch: zoom · 3 quick taps: undo",
            "3 fingers, 1 parked in a corner: resize/move the area",
            "2 on one side + the 3rd sweeping: off · 4 fingers: emergency off",
        )):
            draw_text(cr, W / 2, 16 + i * 14, line, 11, (0, 0.9, 0.9, 0.4),
                      align="center", max_width=W * 0.94)
        s_w = min(280.0, W * 0.22)
        s_h = s_w * (H / W if W else 0.6)
        px, py = W - s_w - 24, H - s_h - 24
        cr.set_source_rgba(0.05, 0.05, 0.08, 0.35)
        rounded_rect(cr, px, py, s_w, s_h, 12)
        cr.fill()
        cr.set_line_width(1.5)
        cr.set_source_rgba(1, 1, 1, 0.35)
        rounded_rect(cr, px, py, s_w, s_h, 12)
        cr.stroke()
        cr.set_source_rgba(0, 0.9, 0.9, 0.18)
        cr.rectangle(px + s["x0"] * s_w, py + s["y0"] * s_h,
                     (s["x1"] - s["x0"]) * s_w, (s["y1"] - s["y0"]) * s_h)
        cr.fill()
        cr.set_line_width(2)
        cr.set_source_rgba(1, 0.8, 0, 0.9)
        cr.rectangle(px + s["x0"] * s_w, py + s["y0"] * s_h,
                     (s["x1"] - s["x0"]) * s_w, (s["y1"] - s["y0"]) * s_h)
        cr.stroke()
        if live:
            cr.set_source_rgba(1, 1, 1, 0.95)
            cr.arc(px + live[0] * s_w, py + live[1] * s_h, 6, 0, 2 * math.pi)
            cr.fill()
        return

    # ---- select mode
    cr.set_source_rgba(0.03, 0.03, 0.06, 0.45)
    cr.paint()
    done = d.get("done")
    if done:
        draw_text(cr, W / 2, H * 0.1, "AREA SET — starting…", 22,
                  (0, 1, 0.4, 0.95), align="center")
        x0, y0, x1, y1 = (done["x0"] * W, done["y0"] * H,
                          done["x1"] * W, done["y1"] * H)
    elif drag["active"]:
        draw_text(cr, W / 2, H * 0.1, "release to confirm the area", 22,
                  (1, 1, 1, 0.95), align="center")
        r = norm_rect()
        x0, y0, x1, y1 = r["x0"] * W, r["y0"] * H, r["x1"] * W, r["y1"] * H
    else:
        draw_text(cr, W / 2, H * 0.1,
                  "SELECT THE AREA — drag a rectangle on the screen with the "
                  "mouse or the touchpad",
                  22, (1, 1, 1, 0.95), align="center")
        draw_text(cr, W / 2, H * 0.1 + 34,
                  "this part of the screen will be driven by the whole "
                  "touchpad (absolute position)",
                  15, (1, 1, 1, 0.7), align="center")
        x0 = y0 = x1 = y1 = -1
    if x1 > x0 and y1 > y0:
        cr.set_source_rgba(0, 0.9, 0.9, 0.15)
        cr.rectangle(x0, y0, x1 - x0, y1 - y0)
        cr.fill()
        cr.set_line_width(3)
        cr.set_source_rgba(0, 1, 1, 0.95)
        cr.rectangle(x0, y0, x1 - x0, y1 - y0)
        cr.stroke()


def on_button(_w, ev):
    if not drag["interactive"]:
        return False
    if ev.button == 1:
        drag.update(active=True, x0=ev.x, y0=ev.y, x1=ev.x, y1=ev.y)
        win.queue_draw()
    return True


def on_motion(_w, ev):
    if not drag["interactive"] or not drag["active"]:
        return False
    drag["x1"], drag["y1"] = ev.x, ev.y
    win.queue_draw()
    return True


def on_release(_w, ev):
    if not drag["interactive"] or not drag["active"]:
        return False
    drag["active"] = False
    drag["x1"], drag["y1"] = ev.x, ev.y
    r = norm_rect()
    if abs(r["x1"] - r["x0"]) >= 0.02 and abs(r["y1"] - r["y0"]) >= 0.02:
        write_done({k: round(max(0.0, min(1.0, v)), 4) for k, v in r.items()})
    win.queue_draw()
    return True


def on_realize(_w):
    disp = Gdk.Display.get_default()
    mon = disp.get_monitor(0)
    g = mon.get_geometry()
    geo["W"], geo["H"] = float(g.width), float(g.height)
    win.fullscreen()
    win.move(0, 0)
    win.resize(g.width, g.height)
    gw = win.get_window()
    gw.set_events(
        gw.get_events()
        | Gdk.EventMask.BUTTON_PRESS_MASK
        | Gdk.EventMask.BUTTON_RELEASE_MASK
        | Gdk.EventMask.POINTER_MOTION_MASK
        | Gdk.EventMask.BUTTON_MOTION_MASK
    )
    apply_input_shape()


screen = Gdk.Screen.get_default()
if screen is None:
    raise SystemExit(
        "overlay: no X connection (DISPLAY=%r XAUTHORITY=%r)"
        % (os.environ.get("DISPLAY"), os.environ.get("XAUTHORITY")))
visual = screen.get_rgba_visual()
win = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
if visual is not None:
    win.set_visual(visual)
win.set_app_paintable(True)
win.set_decorated(False)
win.set_skip_taskbar_hint(True)
win.set_skip_pager_hint(True)
win.set_keep_above(True)
win.set_type_hint(Gdk.WindowTypeHint.DOCK)
win.set_resizable(False)
# size BEFORE mapping: under XWayland a resize inside realize does not stick
_mon = Gdk.Display.get_default().get_monitor(0)
if _mon is not None:
    _g = _mon.get_geometry()
    win.set_default_size(_g.width, _g.height)
win.connect("draw", on_draw)
win.connect("button-press-event", on_button)
win.connect("motion-notify-event", on_motion)
win.connect("button-release-event", on_release)
win.connect("realize", on_realize)
win.connect("destroy", lambda *_: Gtk.main_quit())

win.show_all()
win.fullscreen()
GLib.timeout_add(40, poll)
Gtk.main()
