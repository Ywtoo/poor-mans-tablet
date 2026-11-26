"""Readable shortcut names, including the numeric keypad."""
import sys
import unittest
from pathlib import Path

from evdev import ecodes

from helpers import SRC  # noqa: F401
from poor_mans_tablet.devices.shortcuts import ShortcutError, parse_shortcut


class ShortcutNames(unittest.TestCase):
    def test_letters_and_modifiers(self):
        self.assertEqual(parse_shortcut("Ctrl+Shift+Z"),
                         (ecodes.KEY_LEFTCTRL, ecodes.KEY_LEFTSHIFT, ecodes.KEY_Z))

    def test_keypad_digits_use_the_gtk_spelling(self):
        """The settings window reports numpad keys as KP_1, evdev as KEY_KP1."""
        self.assertEqual(parse_shortcut("KP_1"), (ecodes.KEY_KP1,))
        self.assertEqual(parse_shortcut("Ctrl+KP_0"),
                         (ecodes.KEY_LEFTCTRL, ecodes.KEY_KP0))

    def test_keypad_operators(self):
        self.assertEqual(parse_shortcut("KP_Add"), (ecodes.KEY_KPPLUS,))
        self.assertEqual(parse_shortcut("KP_Subtract"), (ecodes.KEY_KPMINUS,))
        self.assertEqual(parse_shortcut("KP_Divide"), (ecodes.KEY_KPSLASH,))
        self.assertEqual(parse_shortcut("KP_Decimal"), (ecodes.KEY_KPDOT,))
        self.assertEqual(parse_shortcut("KP_Enter"), (ecodes.KEY_KPENTER,))

    def test_an_unknown_key_reports_the_key(self):
        with self.assertRaises(ShortcutError) as failure:
            parse_shortcut("KP_Nope")
        self.assertEqual(failure.exception.code, "unknown_key")
        self.assertEqual(failure.exception.token, "KP_NOPE")

    def test_an_empty_or_modifier_only_shortcut_has_its_own_code(self):
        with self.assertRaises(ShortcutError) as empty:
            parse_shortcut("", require_action_key=True)
        self.assertEqual(empty.exception.code, "empty")
        with self.assertRaises(ShortcutError) as modifiers:
            parse_shortcut("Ctrl+Alt", require_action_key=True)
        self.assertEqual(modifiers.exception.code, "modifiers_only")


if __name__ == "__main__":
    unittest.main()
