"""Visual style for the GTK settings window."""
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk


_PROVIDER = None

_CSS = b"""
window, .settings-root, .settings-page, notebook, notebook stack {
    background-color: #202832;
    color: #e5e9ee;
}
label { color: #e5e9ee; }
list, list row, .settings-scroll, .settings-scroll viewport {
    background-color: #293440;
}
.gesture-row { background-color: #293440; padding: 7px 10px; border-bottom: 1px solid #3b4855; }
.gesture-row:hover { background: #303c48; }
.gesture-description { color: #b2bdc8; font-size: 12px; }
button { background: #303b47; color: #e5e9ee; border: 1px solid #4b5967;
         border-radius: 6px; padding: 7px 12px; }
button:hover { background: #3b4855; }
.key-button { background: #35424e; color: #e5e9ee; font-weight: bold; }
.key-chip { color: #d1d8df; border: 1px solid #4b5967; border-radius: 6px; padding: 7px; }
.compact-button { padding: 4px 6px; font-weight: bold; }
.primary-button { background: #287db8; color: #ffffff; border-color: #287db8;
                  font-weight: bold; }
.primary-button:hover { background: #216a9e; }
entry { background: #242e38; color: #e5e9ee; border: 1px solid #4b5967;
        border-radius: 6px; padding: 7px 9px; }
notebook header { background: #202832; border-bottom: 1px solid #3b4855; }
notebook tab { padding: 7px 16px; color: #b2bdc8; }
notebook tab:checked { color: #ffffff; background: #35424e; font-weight: bold;
                       border-bottom: 2px solid #48adff; }
"""


def install_settings_style():
    """Apply the dark, neutral settings palette to the current GTK screen."""
    global _PROVIDER
    _PROVIDER = Gtk.CssProvider()
    _PROVIDER.load_from_data(_CSS)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), _PROVIDER,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
