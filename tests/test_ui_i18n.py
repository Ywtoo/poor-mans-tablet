"""Language resolution and complete translation of the settings UI."""
import ast
from pathlib import Path
import string
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
from helpers import SRC  # noqa: F401
from poor_mans_tablet.ui.i18n import ENGLISH, resolve_language, translate


class SettingsLanguages(unittest.TestCase):
    def test_locale_and_saved_choice(self):
        self.assertEqual(resolve_language("auto", {"LANG": "pt_BR.UTF-8"}), "pt_BR")
        self.assertEqual(resolve_language("auto", {"LANG": "en_US.UTF-8"}), "en")
        self.assertEqual(resolve_language("auto", {"LANG": "pt_BR", "LC_ALL": "en_GB"}), "en")
        self.assertEqual(resolve_language("pt_BR", {"LANG": "en_US"}), "pt_BR")
        self.assertEqual(resolve_language("en", {"LANG": "pt_BR"}), "en")

    def test_every_settings_caption_has_an_english_translation(self):
        sources = (
            "ui/settings/window.py",
            "ui/settings/pages.py",
            "ui/settings/wheel_settings.py",
            "ui/bindings.py",
        )
        messages = set()
        for source in sources:
            tree = ast.parse((ROOT / "src/poor_mans_tablet" / source).read_text())
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and node.func.attr == "tr" and node.args
                        and isinstance(node.args[0], ast.Constant)
                        and isinstance(node.args[0].value, str)):
                    messages.add(node.args[0].value)
                if isinstance(node, ast.Assign) and any(
                        isinstance(target, ast.Name) and target.id == "GESTURE_ROWS"
                        for target in node.targets):
                    for _art, title, description, _binding, fixed in ast.literal_eval(node.value):
                        messages.update((title, description))
                        if fixed:
                            messages.add(fixed)
        self.assertFalse(messages - ENGLISH.keys(), f"Missing translations: {messages - ENGLISH.keys()}")

    def test_translations_preserve_template_fields(self):
        formatter = string.Formatter()
        for portuguese, english in ENGLISH.items():
            fields = lambda text: {field for _text, field, _spec, _conversion
                                   in formatter.parse(text) if field is not None}
            self.assertEqual(fields(portuguese), fields(english), portuguese)

    def test_shortcut_error_templates_are_translated(self):
        self.assertEqual(translate("Tecla desconhecida: {key}", "en").format(key="FOO"),
                         "Unknown key: FOO")
        self.assertEqual(translate("Sensibilidade", "pt_BR"), "Sensibilidade")


if __name__ == "__main__":
    unittest.main()
