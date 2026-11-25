"""Readable shortcut names, including the numeric keypad."""
import sys
import unittest
from pathlib import Path

from evdev import ecodes

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tt.devices.shortcuts import parse_shortcut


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

    def test_an_unknown_key_still_fails(self):
        with self.assertRaises(ValueError):
            parse_shortcut("KP_Nope")


if __name__ == "__main__":
    unittest.main()
