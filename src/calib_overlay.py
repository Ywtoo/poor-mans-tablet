#!/usr/bin/env python3
"""Sobreposição da mesa digitalizadora (GTK3/X11 via XWayland).

Desenha só a área ativa (estado lido de $XDG_RUNTIME_DIR/touchpad-tablet/calib.json):
fora da área um véu levemente escuro, o meio 100% transparente e as bordas em
ciano. Input-shaping vazio: cliques atravessam a janela.

Sai quando o daemon apaga o arquivo de estado.
"""
import glob
import json
import os
from pathlib import Path

RUN_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "touchpad-tablet"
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
# GDK lê o backend no dlopen da lib — tem que ser antes de importar gi
os.environ["GDK_BACKEND"] = "x11"

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import Gdk, GdkX11, GLib, Gtk  # noqa: E402
import cairo  # noqa: E402
import Xlib.display  # noqa: E402
from Xlib.ext import shape  # noqa: E402

Gdk.set_allowed_backends("x11")

state = {"data": None, "missing": 0}
geo = {"W": 1366.0, "H": 768.0}
x11 = {"d": None, "inited": False}


def init_x11():
    """Input shape vazio uma vez: a janela nunca rouba cliques."""
    if x11["inited"]:
        return True
    gw = win.get_window()
    if gw is None or not isinstance(gw, GdkX11.X11Window):
        return False
    try:
        d = Xlib.display.Display()
        xw = d.create_resource_object("window", GdkX11.X11Window.get_xid(gw))
        empty = xw.create_pixmap(1, 1, 1)
        xw.shape_mask(shape.SO.Set, shape.SK.Input, 0, 0, empty)
        d.sync()
        x11["d"] = d
        x11["inited"] = True
        return True
    except Exception as e:
        print("x11 shape indisponível:", e, flush=True)
        return False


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
    _ticks[0] += 1
    if _ticks[0] % 50 == 0 and init_x11():  # ~2s: garante que continua no topo
        gw = win.get_window()
        if gw is not None and isinstance(gw, GdkX11.X11Window):
            d = x11["d"] or Xlib.display.Display()
            d.create_resource_object("window",
                                     GdkX11.X11Window.get_xid(gw)).raise_window()
            d.flush()
    win.queue_draw()
    return True


def on_draw(_w, cr):
    d = state["data"] or {}
    W, H = geo["W"], geo["H"]
    s = d.get("screen") or {"x0": 0, "y0": 0, "x1": 1, "y1": 1}
    ax0, ay0, ax1, ay1 = s["x0"] * W, s["y0"] * H, s["x1"] * W, s["y1"] * H

    cr.set_source_rgba(0, 0, 0, 0)
    cr.paint()

    cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    cr.rectangle(0, 0, W, H)
    cr.rectangle(ax0, ay0, ax1 - ax0, ay1 - ay0)
    cr.set_source_rgba(0, 0, 0, 0.30)
    cr.fill()
    cr.set_fill_rule(cairo.FILL_RULE_WINDING)

    cr.set_line_width(2)
    cr.set_source_rgba(0, 0.9, 0.9, 0.55)
    cr.rectangle(ax0 + 1, ay0 + 1, ax1 - ax0 - 2, ay1 - ay0 - 2)
    cr.stroke()


def on_realize(_w):
    disp = Gdk.Display.get_default()
    mon = disp.get_monitor(0)
    g = mon.get_geometry()
    geo["W"], geo["H"] = float(g.width), float(g.height)
    win.fullscreen()
    win.move(0, 0)
    win.resize(g.width, g.height)
    init_x11()


screen = Gdk.Screen.get_default()
if screen is None:
    raise SystemExit(
        "overlay: sem conexão X (DISPLAY=%r XAUTHORITY=%r)"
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
# tamanho ANTES do mapa: no XWayland o resize dentro de realize não pega
_mon = Gdk.Display.get_default().get_monitor(0)
if _mon is not None:
    _g = _mon.get_geometry()
    win.set_default_size(_g.width, _g.height)
win.connect("draw", on_draw)
win.connect("realize", on_realize)
win.connect("destroy", lambda *_: Gtk.main_quit())

win.show_all()
win.fullscreen()
GLib.timeout_add(40, poll)
Gtk.main()
