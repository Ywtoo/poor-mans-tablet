"""The shortcut-wheel data: one name, label and shortcut per sector.

The window used to keep `wheel_slots`, `bindings` and `wheel_names` aligned by
hand. This model owns that alignment, so adding or removing a row cannot leave
a label or shortcut behind. Shortcuts themselves stay in the shared `bindings`
dict the rest of the window already edits.
"""


class WheelModel:
    def __init__(self, slots, bindings):
        self.bindings = bindings
        self.names = []
        self.labels = [slot.get("label", "") for slot in slots]
        self._saved_shortcuts = [slot.get("shortcut", "") for slot in slots]

    def ensure_names(self, free_name):
        """Give every slot a stable name, once, and load its saved shortcut."""
        while len(self.names) < len(self.labels):
            index = len(self.names)
            name = free_name()
            self.names.append(name)
            self.bindings[name] = (self._saved_shortcuts[index]
                                   if index < len(self._saved_shortcuts) else "")
        del self.names[len(self.labels):]
        self._saved_shortcuts = []

    def shortcut(self, name):
        return self.bindings.get(name, "")

    def set_label(self, index, label):
        self.labels[index] = label

    def add(self, name):
        self.names.append(name)
        self.labels.append("")
        self.bindings[name] = ""

    def remove(self, name):
        if name not in self.names:
            return
        index = self.names.index(name)
        del self.names[index]
        del self.labels[index]
        self.bindings.pop(name, None)

    def move(self, name, offset):
        """Move a slot while keeping its label and shortcut attached to it."""
        if name not in self.names:
            return False
        old_index = self.names.index(name)
        new_index = max(0, min(len(self.names) - 1, old_index + offset))
        if new_index == old_index:
            return False
        name = self.names.pop(old_index)
        label = self.labels.pop(old_index)
        self.names.insert(new_index, name)
        self.labels.insert(new_index, label)
        return True

    def slots(self):
        return [{"label": self.labels[index],
                 "shortcut": self.bindings.get(name, "")}
                for index, name in enumerate(self.names)]

    def __len__(self):
        return len(self.names)
