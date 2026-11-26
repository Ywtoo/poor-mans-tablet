"""The shortcut wheel keeps names, labels and shortcuts aligned."""
import sys
import unittest
from pathlib import Path

from helpers import SRC  # noqa: F401
from poor_mans_tablet.ui.settings.wheel_model import WheelModel


class WheelModelTest(unittest.TestCase):
    def make(self, slots):
        bindings = {}
        names = iter(f"wheel{number}" for number in range(1, 100))
        model = WheelModel(slots, bindings)
        model.ensure_names(lambda: next(names))
        return model, bindings

    def test_saved_slots_become_named_items(self):
        model, bindings = self.make([
            {"label": "Undo", "shortcut": "Ctrl+Z"},
            {"label": "", "shortcut": "E"},
        ])
        self.assertEqual(model.names, ["wheel1", "wheel2"])
        self.assertEqual(bindings["wheel1"], "Ctrl+Z")
        self.assertEqual(model.slots(), [
            {"label": "Undo", "shortcut": "Ctrl+Z"},
            {"label": "", "shortcut": "E"},
        ])

    def test_adding_a_slot_keeps_the_existing_names(self):
        model, bindings = self.make([{"label": "A", "shortcut": "F1"}])
        model.add("wheel7")
        model.set_label(1, "B")
        bindings["wheel7"] = "F2"
        self.assertEqual(model.names, ["wheel1", "wheel7"])
        self.assertEqual(model.slots(), [
            {"label": "A", "shortcut": "F1"},
            {"label": "B", "shortcut": "F2"},
        ])

    def test_removing_a_slot_removes_its_label_and_shortcut(self):
        model, bindings = self.make([
            {"label": "A", "shortcut": "F1"},
            {"label": "B", "shortcut": "F2"},
        ])
        model.remove("wheel1")
        self.assertEqual(model.names, ["wheel2"])
        self.assertEqual(model.labels, ["B"])
        self.assertNotIn("wheel1", bindings)
        self.assertEqual(model.slots(), [{"label": "B", "shortcut": "F2"}])

    def test_removing_an_unknown_name_is_a_no_op(self):
        model, _bindings = self.make([{"label": "A", "shortcut": "F1"}])
        model.remove("wheel9")
        self.assertEqual(len(model), 1)

    def test_reordering_keeps_labels_and_shortcuts_together(self):
        model, _bindings = self.make([
            {"label": "A", "shortcut": "F1"},
            {"label": "B", "shortcut": "F2"},
            {"label": "C", "shortcut": "F3"},
        ])
        self.assertTrue(model.move("wheel3", -2))
        self.assertEqual(model.slots(), [
            {"label": "C", "shortcut": "F3"},
            {"label": "A", "shortcut": "F1"},
            {"label": "B", "shortcut": "F2"},
        ])
        self.assertFalse(model.move("wheel3", -1))


if __name__ == "__main__":
    unittest.main()
