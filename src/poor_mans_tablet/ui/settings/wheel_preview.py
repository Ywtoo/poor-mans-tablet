"""GTK widget that previews the configured shortcut wheel."""
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from ..overlay.drawing import draw_shortcut_wheel


class ShortcutWheelPreview(Gtk.DrawingArea):
    """Draw current wheel slots without coupling the settings model to Cairo."""

    def __init__(self, get_slots, translate):
        super().__init__()
        self._get_slots = get_slots
        self._translate = translate
        self.set_size_request(190, 160)
        self.set_halign(Gtk.Align.CENTER)
        self.connect("draw", self._draw)

    def _draw(self, _widget, context):
        width = self.get_allocated_width()
        height = self.get_allocated_height()
        slots = self._get_slots()
        if not slots:
            slots = [{"label": self._translate("Item {number}", number=index),
                      "shortcut": ""} for index in range(1, 5)]
        draw_shortcut_wheel(context, {
            "x": width / 2,
            "y": height / 2,
            "radius": min(width, height) * 0.43,
            "hole": 0.3,
            "selected": 0,
            "slots": slots,
        }, width, height)
        return False
