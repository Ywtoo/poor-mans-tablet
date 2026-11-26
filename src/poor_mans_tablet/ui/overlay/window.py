#!/usr/bin/env python3
"""Drawing tablet overlay (GTK3 + X11: a native X11 window, so it runs on an X11
session and on Wayland through XWayland) — a visual guide only,
never an input target of its own in tablet mode.

State is read from $XDG_RUNTIME_DIR/poor-mans-tablet/calib.json.
Shows the mapped area, help text and a minimap with the live finger position.
Clicks and hover pass through to the application below the window.
Exits when the daemon deletes the state file.
"""
import json
import os

import cairo

from poor_mans_tablet.core.config import FULL_SCREEN_AREA
from poor_mans_tablet.core.desktop import refresh_display_env
from poor_mans_tablet.core.paths import CALIB_FILE
from poor_mans_tablet.ui.overlay.drawing import (draw_area_border,
                                                 draw_minimap,
                                                 draw_shortcut_wheel)

refresh_display_env()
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

POLL_INTERVAL_MS = 40
MISSING_TIMEOUT_MS = 600
MISSING_POLLS = MISSING_TIMEOUT_MS // POLL_INTERVAL_MS
RAISE_EVERY_POLLS = 50  # ~2 s: make sure the guide stays on top

state = {"data": None, "missing": 0}
screen_geometry = {"width": 1366.0, "height": 768.0}
x11_resources = {"display_connection": None, "overlay_window": None, "empty_input_mask": None}


def init_x11():
    if x11_resources["display_connection"] is not None:
        return True
    gdk_window = overlay_window.get_window()
    if gdk_window is None or not isinstance(gdk_window, GdkX11.X11Window):
        return False
    try:
        display_connection = Xlib.display.Display()
        x11_window = display_connection.create_resource_object(
            "window",
            GdkX11.X11Window.get_xid(gdk_window),
        )
        empty_input_mask = x11_window.create_pixmap(1, 1, 1)
        graphics_context = empty_input_mask.create_gc(foreground=0)
        empty_input_mask.fill_rectangle(graphics_context, 0, 0, 1, 1)
        graphics_context.free()
        x11_resources.update(
            display_connection=display_connection,
            overlay_window=x11_window,
            empty_input_mask=empty_input_mask,
        )
        print(f"overlay: x11 ok, xid={x11_window.id}", flush=True)
        return True
    except Exception as error:
        print("overlay: x11 shape unavailable:", error, flush=True)
        return False


def apply_input_shape():
    # GTK can replace a raw X11 shape while mapping/configuring the window.
    # Keep the empty region in GTK's state too, so it survives those updates.
    overlay_window.input_shape_combine_region(cairo.Region())
    if not init_x11():
        print("overlay: no x11 — INPUT SHAPE NOT EMPTY", flush=True)
        return
    x11_resources["overlay_window"].shape_mask(
        shape.SO.Set,
        shape.SK.Input,
        0,
        0,
        x11_resources["empty_input_mask"],
    )
    x11_resources["display_connection"].sync()
    print("overlay: input-shape applied: EMPTY (tablet)", flush=True)


_poll_count = 0


def poll():
    global _poll_count
    try:
        state["data"] = json.loads(CALIB_FILE.read_text())
        state["missing"] = 0
    except (OSError, json.JSONDecodeError):
        state["missing"] += 1
        if state["missing"] >= MISSING_POLLS:
            Gtk.main_quit()
            return False
    _poll_count += 1
    if _poll_count % RAISE_EVERY_POLLS == 0 and init_x11():
        x11_resources["overlay_window"].raise_window()
        x11_resources["display_connection"].flush()
    overlay_window.queue_draw()
    return True


def on_draw(_widget, drawing_context):
    overlay_state = state["data"] or {}
    screen_width = screen_geometry["width"]
    screen_height = screen_geometry["height"]
    screen_area = overlay_state.get("screen") or FULL_SCREEN_AREA
    live_positions = overlay_state.get("contacts") or overlay_state.get("live")

    drawing_context.set_operator(cairo.OPERATOR_SOURCE)
    drawing_context.set_source_rgba(0, 0, 0, 0)
    drawing_context.paint()
    drawing_context.set_operator(cairo.OPERATOR_OVER)
    draw_area_border(drawing_context, screen_area, screen_width, screen_height)
    draw_minimap(drawing_context, screen_area, live_positions, screen_width, screen_height)
    draw_shortcut_wheel(drawing_context, overlay_state.get("wheel"),
                        screen_width, screen_height)


def on_realize(_widget):
    gdk_display = Gdk.Display.get_default()
    monitor = gdk_display.get_monitor(0)
    monitor_geometry = monitor.get_geometry()
    screen_geometry["width"], screen_geometry["height"] = (
        float(monitor_geometry.width), float(monitor_geometry.height))
    overlay_window.fullscreen()
    overlay_window.move(0, 0)
    overlay_window.resize(monitor_geometry.width, monitor_geometry.height)
    apply_input_shape()


def on_map(_widget, _event):
    # Reapply after mapping, once GTK has finished its initial window setup.
    apply_input_shape()
    return False


screen = Gdk.Screen.get_default()
if screen is None:
    raise SystemExit(
        "overlay: no X connection (DISPLAY=%r XAUTHORITY=%r)"
        % (os.environ.get("DISPLAY"), os.environ.get("XAUTHORITY")))
visual = screen.get_rgba_visual()
overlay_window = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
if visual is not None:
    overlay_window.set_visual(visual)
overlay_window.set_app_paintable(True)
overlay_window.set_decorated(False)
overlay_window.set_skip_taskbar_hint(True)
overlay_window.set_skip_pager_hint(True)
overlay_window.set_keep_above(True)
overlay_window.set_type_hint(Gdk.WindowTypeHint.DOCK)
overlay_window.set_resizable(False)
# size BEFORE mapping: under XWayland a resize inside realize does not stick
primary_monitor = Gdk.Display.get_default().get_monitor(0)
if primary_monitor is not None:
    primary_monitor_geometry = primary_monitor.get_geometry()
    overlay_window.set_default_size(primary_monitor_geometry.width, primary_monitor_geometry.height)
overlay_window.connect("draw", on_draw)
overlay_window.connect("realize", on_realize)
overlay_window.connect("map-event", on_map)
overlay_window.connect("destroy", lambda *_: Gtk.main_quit())

overlay_window.show_all()
overlay_window.fullscreen()
GLib.timeout_add(POLL_INTERVAL_MS, poll)
Gtk.main()
