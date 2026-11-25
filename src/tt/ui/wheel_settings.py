"""Shortcut-wheel editing widgets and row management."""
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk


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
        while len(self.wheel_names) < len(self.wheel_slots):
            name = self._wheel_binding_name()
            self.wheel_names.append(name)
            self.bindings.setdefault(name, "")
        del self.wheel_names[len(self.wheel_slots):]

    def _sync_wheel_rows(self):
        """Read the widgets back into the slot list; the order is the ring."""
        for index, name in enumerate(self.wheel_names):
            row = self.wheel_rows.get(name)
            if row is None or index >= len(self.wheel_slots):
                continue
            self.wheel_slots[index]["label"] = row["entry"].get_text().strip()
            self.wheel_slots[index]["shortcut"] = self.bindings.get(name, "")

    def _renumber_wheel_rows(self):
        for position, name in enumerate(self.wheel_names):
            row = self.wheel_rows.get(name)
            if row is not None:
                row["number"].set_text(str(position + 1))

    def _append_wheel_row(self, name, slot):
        row = Gtk.ListBoxRow()
        row.set_activatable(False)
        row.get_style_context().add_class("gesture-row")
        layout = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        row.add(layout)
        number = Gtk.Label(label=str(len(self.wheel_rows) + 1), xalign=0)
        number.set_size_request(18, -1)
        number.get_style_context().add_class("gesture-description")
        layout.pack_start(number, False, False, 0)
        entry = Gtk.Entry()
        entry.set_text(slot["label"])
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

    def add_wheel_slot(self, _button=None):
        """The wheel has no fixed size: each click adds one more sector."""
        self._sync_wheel_rows()
        name = self._wheel_binding_name()
        self.wheel_names.append(name)
        self.wheel_slots.append({"label": "", "shortcut": ""})
        self.bindings[name] = ""
        self._append_wheel_row(name, self.wheel_slots[-1])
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
        if name in self.wheel_names:
            index = self.wheel_names.index(name)
            del self.wheel_names[index]
            del self.wheel_slots[index]
        self.bindings.pop(name, None)
        self._renumber_wheel_rows()
        self.wheel_list.show_all()
        self.refresh_wheel_preview()
