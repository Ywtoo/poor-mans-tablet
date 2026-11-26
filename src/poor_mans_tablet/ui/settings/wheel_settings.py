"""Shortcut-wheel editing widgets and row management."""
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
from .wheel_model import WheelModel


class WheelSettingsMixin:

    def _wheel_binding_name(self):
        """A free name for a new slot: every existing slot is already in bindings."""
        taken = set(self.bindings)
        serial = 1
        while f"wheel{serial}" in taken:
            serial += 1
        return f"wheel{serial}"

    def _name_wheel_slots(self):
        """One stable name per slot, so adding or removing a row never renames
        the others (a key would jump to a different sector)."""
        self.wheel.ensure_names(self._wheel_binding_name)

    def _sync_wheel_rows(self):
        """Read the widgets back into the slot list; the order is the ring."""
        for index, name in enumerate(self.wheel.names):
            row = self.wheel_rows.get(name)
            if row is not None:
                self.wheel.set_label(index, row["entry"].get_text().strip())

    def _renumber_wheel_rows(self):
        for position, name in enumerate(self.wheel.names):
            row = self.wheel_rows.get(name)
            if row is not None:
                row["number"].set_text(str(position + 1))

    def _append_wheel_row(self, name, label):
        row = Gtk.ListBoxRow()
        row.set_activatable(False)
        row.get_style_context().add_class("gesture-row")
        layout = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        row.add(layout)
        number = Gtk.Label(label=str(len(self.wheel_rows) + 1), xalign=0)
        number.set_size_request(18, -1)
        number.get_style_context().add_class("gesture-description")
        layout.pack_start(number, False, False, 0)
        up_button = Gtk.Button(label="↑")
        up_button.set_size_request(28, -1)
        up_button.set_tooltip_text(self.tr("Mover item para cima"))
        up_button.connect("clicked", self.move_wheel_slot, name, -1)
        layout.pack_start(up_button, False, False, 0)
        down_button = Gtk.Button(label="↓")
        down_button.set_size_request(28, -1)
        down_button.set_tooltip_text(self.tr("Mover item para baixo"))
        down_button.connect("clicked", self.move_wheel_slot, name, 1)
        layout.pack_start(down_button, False, False, 0)
        entry = Gtk.Entry()
        entry.set_text(label)
        entry.set_placeholder_text(self.tr("Rótulo (opcional)"))
        entry.connect("changed", lambda *_: self.refresh_wheel_preview())
        layout.pack_start(entry, True, True, 0)
        button = Gtk.Button(label=self.binding_label(name))
        button.get_style_context().add_class("key-button")
        button.set_size_request(150, -1)
        button.connect("clicked", self.begin_capture, name)
        layout.pack_start(button, False, False, 0)
        clear_button = self._compact_button("×", self.clear_binding, name)
        clear_button.set_tooltip_text(self.tr("Deixar este item vazio"))
        layout.pack_start(clear_button, False, False, 0)
        remove_button = self._compact_button("−", self.remove_wheel_slot, name)
        remove_button.set_tooltip_text(self.tr("Remover este item"))
        layout.pack_start(remove_button, False, False, 0)
        self.binding_buttons[name] = button
        self.wheel_rows[name] = {"row": row, "number": number, "entry": entry}
        self.wheel_list.add(row)

    def move_wheel_slot(self, _button, name, offset):
        self._sync_wheel_rows()
        if not self.wheel.move(name, offset):
            return
        row = self.wheel_rows[name]["row"]
        self.wheel_list.remove(row)
        self.wheel_list.insert(row, self.wheel.names.index(name))
        self._renumber_wheel_rows()
        self.wheel_list.show_all()
        self.refresh_wheel_preview()

    def replace_wheel_slots(self, slots):
        """Replace wheel contents with a preset and rebuild its editable rows."""
        old_names = list(self.wheel.names)
        if self.capture_name in old_names:
            self.capture_name = self.capture_combo = None
        for name in old_names:
            row = self.wheel_rows.pop(name, None)
            if row is not None:
                row["row"].destroy()
            self.binding_buttons.pop(name, None)
            self.bindings.pop(name, None)
        self.wheel = WheelModel(slots, self.bindings)
        self._name_wheel_slots()
        for name, label in zip(self.wheel.names, self.wheel.labels):
            self._append_wheel_row(name, label)
        self._renumber_wheel_rows()
        self.wheel_list.show_all()
        self.refresh_wheel_preview()

    def add_wheel_slot(self, _button=None):
        """The wheel has no fixed size: each click adds one more sector."""
        self._sync_wheel_rows()
        name = self._wheel_binding_name()
        self.wheel.add(name)
        self._append_wheel_row(name, "")
        self._renumber_wheel_rows()
        self.wheel_list.show_all()
        self.refresh_wheel_preview()

    def remove_wheel_slot(self, _button, name):
        self._sync_wheel_rows()
        row = self.wheel_rows.pop(name, None)
        if row is None:
            return
        if self.capture_name == name:
            self.capture_name = None
        row["row"].destroy()
        self.binding_buttons.pop(name, None)
        self.wheel.remove(name)
        self._renumber_wheel_rows()
        self.wheel_list.show_all()
        self.refresh_wheel_preview()
