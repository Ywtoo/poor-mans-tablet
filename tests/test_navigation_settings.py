"""Factory navigation bindings and migration of existing choices."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from helpers import SRC  # noqa: F401
from poor_mans_tablet.core import config as settings


class NavigationPreferences(unittest.TestCase):
    def load(self, preferences):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps(preferences))
            with patch.object(settings, "CFG_PATH", path):
                return settings.load_cfg()

    def test_new_config_uses_photoshop_navigation(self):
        config = self.load({})
        for key, value in settings.PHOTOSHOP_NAVIGATION.items():
            self.assertEqual(config[key], value)
        self.assertEqual(
            [slot["shortcut"] for slot in config["wheelSlots"]],
            ["X", "E", "B", "I", "C", "L", "M"])

    def test_default_wheel_labels_follow_selected_language(self):
        config = self.load({"language": "pt_BR"})
        self.assertEqual(config["wheelSlots"][1]["label"], "Borracha")
        self.assertEqual(config["wheelSlots"][3]["label"], "Conta-gotas")
        english = self.load({"language": "en"})
        self.assertEqual(english["wheelSlots"][1]["label"], "Eraser")

    def test_explicit_empty_wheel_remains_empty(self):
        self.assertEqual(self.load({"wheelSlots": []})["wheelSlots"], [])

    def test_legacy_saved_horizontal_binding_keeps_native_wheel(self):
        config = self.load({"scrollHorizontalModifier": "Shift", "zoomModifier": "Ctrl"})
        self.assertEqual(config["scrollHorizontalModifier"], "Shift")
        self.assertEqual(config["scrollHorizontalWheel"], "horizontal")
        self.assertEqual(config["zoomModifier"], "Ctrl")

    def test_wheel_slots_are_unlimited_and_sanitized(self):
        config = self.load({"wheelSlots": [{"label": "Borracha", "shortcut": "E"}]})
        self.assertEqual(config["wheelSlots"],
                         [{"label": "Borracha", "shortcut": "E"}])
        many = [{"label": f"Slot {index}", "shortcut": f"F{index}"}
                for index in range(40)]
        self.assertEqual(
            [slot["shortcut"] for slot in self.load({"wheelSlots": many})["wheelSlots"]],
            [f"F{index}" for index in range(40)])
        self.assertEqual(self.load({"wheelSlots": "nope"})["wheelSlots"], [])
        self.assertEqual(
            self.load({"wheelSlots": [{"label": 7, "shortcut": None}, "x"]})["wheelSlots"],
            [{"label": "", "shortcut": ""}])

    def test_explicit_output_and_sensitivity_are_preserved(self):
        config = self.load({"scrollHorizontalModifier": "Alt",
                            "scrollHorizontalWheel": "vertical",
                            "scrollHorizontalSensitivity": .3})
        self.assertEqual(config["scrollHorizontalModifier"], "Alt")
        self.assertEqual(config["scrollHorizontalWheel"], "vertical")
        self.assertEqual(config["scrollHorizontalSensitivity"], .3)


if __name__ == "__main__":
    unittest.main()
