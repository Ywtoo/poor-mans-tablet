#!/usr/bin/env python3
"""Sobreposição da mesa digitalizadora: calibração (2 toques) e área ativa.

Camada do compositor (wlr-layer-shell via gtk4-layer-shell): sempre no topo,
sem foco de teclado e sem roubar cliques. Lê o estado do daemon em
$XDG_RUNTIME_DIR/touchpad-tablet/calib.json; sai quando o daemon morre.
"""
import json
import math
import os
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
try:
    gi.require_version("LayerShell", "1.0")
    from gi.repository import LayerShell  # noqa: F401
except ValueError:
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gtk4LayerShell as LayerShell  # noqa: E402
from gi.repository import GLib, Gtk  # noqa: E402

RUN_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "touchpad-tablet"
CALIB_FILE = RUN_DIR / "calib.json"

state = {"data": None, "missing": 0}


def poll():
    try:
        state["data"] = json.loads(CALIB_FILE.read_text())
        state["missing"] = 0
    except (OSError, json.JSONDecodeError):
        state["missing"] += 1
        if state["missing"] >= 15:  # ~600ms sem daemon
            win.destroy()
            return False
    area.queue_draw()
    return True


def rounded_rect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def draw_text(cr, x, y, text, size, rgba, align="left"):
    cr.select_font_face("sans-serif", 0, 0)
    cr.set_font_size(size)
    ext = cr.text_extents(text)
    ox = x - (ext.width / 2 if align == "center" else 0)
    oy = y - (ext.height / 2 if align == "center" else 0)
    cr.set_source_rgba(*rgba)
    cr.move_to(ox, oy)
    cr.show_text(text)


def on_draw(_area, cr, W, H):
    d = state["data"] or {}
    mode = d.get("mode", "calib")
    live = d.get("live")
    corners = d.get("corners") or []

    if mode == "tablet":
        # borda indicadora
        cr.set_line_width(6)
        cr.set_source_rgba(0, 0.9, 0.9, 0.85)
        cr.rectangle(3, 3, W - 6, H - 6)
        cr.stroke()
        draw_text(cr, W / 2, 26, "MESA DIGITALIZADORA ATIVA — Ctrl+Alt+Shift+T ou 3 dedos p/ sair",
                  15, (0, 0.9, 0.9, 0.9), align="center")
        # minimapa do touchpad (canto inferior direito)
        pad_w = min(320.0, W * 0.25)
        pad_h = pad_w / 1.53
        px, py = W - pad_w - 24, H - pad_h - 24
        cr.set_source_rgba(0.05, 0.05, 0.08, 0.55)
        rounded_rect(cr, px, py, pad_w, pad_h, 12)
        cr.fill()
        cr.set_line_width(1.5)
        cr.set_source_rgba(1, 1, 1, 0.35)
        rounded_rect(cr, px, py, pad_w, pad_h, 12)
        cr.stroke()
        r = d.get("region") or {"x0": 0, "y0": 0, "x1": 1, "y1": 1}
        cr.set_line_width(2)
        cr.set_source_rgba(1, 0.8, 0, 0.9)
        cr.rectangle(px + r["x0"] * pad_w, py + r["y0"] * pad_h,
                     (r["x1"] - r["x0"]) * pad_w, (r["y1"] - r["y0"]) * pad_h)
        cr.stroke()
        if live:
            cr.set_source_rgba(0, 1, 1, 0.95)
            cr.arc(px + live[0] * pad_w, py + live[1] * pad_h, 7, 0, 2 * math.pi)
            cr.fill()
        return

    # ---- modo calibração
    cr.set_source_rgba(0.03, 0.03, 0.06, 0.45)
    cr.paint()
    msg = ("CALIBRAÇÃO — toque 1 no canto SUPERIOR-ESQUERDO da área útil do touchpad"
           if len(corners) == 0 else
           "toque 2 no canto INFERIOR-DIREITO da área útil")
    draw_text(cr, W / 2, H * 0.12, msg, 22, (1, 1, 1, 0.95), align="center")
    draw_text(cr, W / 2, H * 0.12 + 34, "O ponto aparecerá na tela onde seu dedo encostou no touchpad.",
              15, (1, 1, 1, 0.7), align="center")

    for i, c in enumerate(corners):
        x, y = c[0] * W, c[1] * H
        cr.set_source_rgba(1, 0.8, 0, 0.95)
        cr.arc(x, y, 12, 0, 2 * math.pi)
        cr.fill()
        draw_text(cr, x + 18, y - 18, str(i + 1), 20, (1, 1, 1, 1))
    if len(corners) == 2:
        (x0, y0), (x1, y1) = corners
        cr.set_dash([8, 6])
        cr.set_source_rgba(1, 0.8, 0, 0.8)
        cr.rectangle(x0 * W, y0 * H, (x1 - x0) * W, (y1 - y0) * H)
        cr.stroke()
        cr.set_dash([])

    if live:
        x, y = live[0] * W, live[1] * H
        cr.set_line_width(2)
        cr.set_source_rgba(0, 1, 1, 0.9)
        cr.move_to(0, y); cr.line_to(W, y)
        cr.move_to(x, 0); cr.line_to(x, H)
        cr.stroke()
        cr.arc(x, y, 18, 0, 2 * math.pi)
        cr.stroke()


win = Gtk.Window()
LayerShell.init_for_window(win)
LayerShell.set_layer(win, LayerShell.Layer.OVERLAY)
LayerShell.set_anchor(win, LayerShell.Edge.TOP, True)
LayerShell.set_anchor(win, LayerShell.Edge.BOTTOM, True)
LayerShell.set_anchor(win, LayerShell.Edge.LEFT, True)
LayerShell.set_anchor(win, LayerShell.Edge.RIGHT, True)
LayerShell.set_exclusive_zone(win, 0)
LayerShell.set_keyboard_mode(win, LayerShell.KeyboardMode.NONE)

area = Gtk.DrawingArea()
area.set_hexpand(True)
area.set_vexpand(True)
area.set_can_target(False)  # cliques atravessam a sobreposição
area.set_draw_func(on_draw)
win.set_child(area)
win.connect("destroy", lambda *_: loop.quit())
win.present()

loop = GLib.MainLoop()
GLib.timeout_add(40, poll)
loop.run()
