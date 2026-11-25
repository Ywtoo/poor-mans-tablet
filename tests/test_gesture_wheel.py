"""The two-finger shortcut wheel: a still anchor in a pad corner plus a
selector finger in the centre."""
import math
import sys
import unittest
from pathlib import Path

from evdev import AbsInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tt.gestures.wheel import ShortcutWheel

AXIS = AbsInfo(0, 0, 1000, 0, 0, 0)
SLOTS = [{"label": f"Slot {index}", "shortcut": f"F{index + 1}"}
         for index in range(6)]
ANCHOR = (60, 60)
CENTRE = (500, 500)


class ShortcutWheelGesture(unittest.TestCase):
    def setUp(self):
        self.pressed = []
        self.wheel = ShortcutWheel(SLOTS, self.pressed.append, AXIS, AXIS)

    def frame(self, points, time, ids=None):
        return self.wheel.frame(ids if ids is not None else [10, 11][:len(points)],
                                points, time)

    def hold(self, start=0.0):
        """Anchor down with the selector in the centre until the wheel opens.
        While it only watches, the wheel owns nothing — scroll keeps the frame."""
        self.assertFalse(self.frame([ANCHOR, CENTRE], start))
        self.assertFalse(self.frame([ANCHOR, CENTRE], start + 0.1))
        self.assertFalse(self.wheel.is_open)
        self.assertTrue(self.frame([ANCHOR, CENTRE], start + 0.25))
        self.assertTrue(self.wheel.is_open)

    def test_one_finger_in_the_corner_never_opens_the_wheel(self):
        self.assertFalse(self.frame([ANCHOR], 0.0))
        self.assertFalse(self.frame([ANCHOR], 0.5))
        self.assertFalse(self.wheel.is_open)

    def test_a_corner_anchor_plus_a_centre_finger_opens_the_wheel(self):
        self.assertFalse(self.frame([ANCHOR, CENTRE], 0.0))
        self.assertFalse(self.wheel.is_open)
        self.assertTrue(self.frame([ANCHOR, CENTRE], 0.25))
        self.assertTrue(self.wheel.is_open)

    def test_the_sector_under_the_selector_fires_on_lift(self):
        self.hold()
        self.assertTrue(self.frame([ANCHOR, (900, 500)], 0.3))
        self.assertEqual(self.wheel.selected, 1)
        self.assertTrue(self.frame([ANCHOR], 0.4))
        self.assertEqual(self.pressed, ["F2"])
        self.assertFalse(self.wheel.is_open)

    def test_each_sector_keeps_its_own_slot(self):
        self.hold()
        self.frame([ANCHOR, (846, 700)], 0.3)  # 60° past the top, clockwise
        self.assertEqual(self.wheel.selected, 2)
        self.frame([], 0.4)
        self.assertEqual(self.pressed, ["F3"])

    def test_lifting_in_the_middle_cancels(self):
        self.hold()
        self.frame([ANCHOR, CENTRE], 0.3)
        self.assertIsNone(self.wheel.selected)
        self.frame([ANCHOR], 0.4)
        self.assertEqual(self.pressed, [])

    def test_lifting_the_anchor_first_cancels(self):
        self.hold()
        self.frame([ANCHOR, (900, 500)], 0.3)
        self.assertTrue(self.frame([(900, 500)], 0.4, ids=[11]))
        self.assertEqual(self.pressed, [])
        self.assertFalse(self.frame([], 0.5))

    def test_the_leftover_finger_never_starts_a_stroke(self):
        """After firing, the anchor still down keeps owning the frame."""
        self.hold()
        self.frame([ANCHOR, (900, 500)], 0.3)
        self.assertTrue(self.frame([ANCHOR], 0.4))
        self.assertTrue(self.frame([ANCHOR], 0.5))
        self.assertFalse(self.frame([], 0.6))

    def test_the_identification_window_claims_no_zoom(self):
        """The router reads this to keep the selector from pinching the app
        during the hold."""
        self.frame([ANCHOR, CENTRE], 0.0)
        self.assertTrue(self.wheel.identifying)
        self.frame([ANCHOR, CENTRE], 0.25)
        self.assertFalse(self.wheel.identifying)
        self.assertTrue(self.wheel.is_open)

    def test_a_moving_anchor_hands_the_frame_back(self):
        self.frame([ANCHOR, CENTRE], 0.0)
        self.assertFalse(self.frame([(400, 60), CENTRE], 0.05))
        self.assertFalse(self.wheel.is_open)

    def test_a_refused_episode_stays_refused_until_every_finger_lifts(self):
        """The gesture is decided once: a lost wheel attempt never comes back
        mid-episode, even if the fingers return to the wheel shape."""
        self.frame([ANCHOR, CENTRE], 0.0)
        self.assertFalse(self.frame([(400, 60), CENTRE], 0.05))
        self.assertFalse(self.frame([ANCHOR, CENTRE], 0.30))
        self.assertFalse(self.wheel.is_open)
        self.frame([], 0.40)
        self.frame([ANCHOR, CENTRE], 0.50)
        self.frame([ANCHOR, CENTRE], 0.60)
        self.assertTrue(self.frame([ANCHOR, CENTRE], 0.75))
        self.assertTrue(self.wheel.is_open)

    def test_a_scroll_that_begins_in_the_corner_is_never_taken_over(self):
        self.frame([ANCHOR, CENTRE], 0.0)
        for step in range(1, 6):
            self.assertFalse(self.frame([(60 + 40 * step, 60 + 40 * step),
                                         (500 + 40 * step, 500 + 40 * step)],
                                        0.05 * step))
        self.assertFalse(self.wheel.is_open)

    def test_two_fingers_in_the_corners_are_not_the_wheel(self):
        self.assertFalse(self.frame([ANCHOR, (60, 940)], 0.0))
        self.assertFalse(self.frame([ANCHOR, (60, 940)], 0.5))
        self.assertFalse(self.wheel.is_open)

    def test_a_quick_two_finger_tap_never_fires(self):
        self.assertFalse(self.frame([ANCHOR, CENTRE], 0.0))
        self.assertFalse(self.frame([ANCHOR], 0.05))
        self.assertFalse(self.frame([], 0.10))
        self.assertEqual(self.pressed, [])

    def test_a_selector_far_from_the_centre_does_not_open(self):
        # (779, 281) is as far from the centre as a finger can be without
        # entering a corner zone: outside the opening radius, still not corner.
        self.assertFalse(self.frame([ANCHOR, (779, 281)], 0.0))
        self.assertFalse(self.frame([ANCHOR, (779, 281)], 0.4))
        self.assertFalse(self.wheel.is_open)
        self.assertEqual(self.wheel.state, "idle")

    def test_empty_slots_show_but_send_nothing(self):
        slots = [{"label": "", "shortcut": ""} for _index in range(6)]
        slots[1]["shortcut"] = "B"
        self.wheel = ShortcutWheel(slots, self.pressed.append, AXIS, AXIS)
        self.hold()
        self.frame([ANCHOR, (500, 100)], 0.3)  # sector 0 is empty
        self.frame([], 0.4)
        self.assertEqual(self.pressed, [])
        self.hold(start=1.0)
        self.frame([ANCHOR, (846, 700)], 1.3)  # sector 2 is empty too
        self.frame([], 1.4)
        self.assertEqual(self.pressed, [])
        self.hold(start=2.0)
        self.frame([ANCHOR, (900, 500)], 2.3)  # straight right: the configured one
        self.frame([], 2.4)
        self.assertEqual(self.pressed, ["B"])

    def test_a_wheel_without_configured_slots_never_owns_a_frame(self):
        self.wheel = ShortcutWheel(
            [{"label": "vazio", "shortcut": ""} for _index in range(6)],
            self.pressed.append, AXIS, AXIS)
        self.assertFalse(self.frame([ANCHOR], 0.0))
        self.assertFalse(self.frame([ANCHOR, CENTRE], 0.1))
        self.assertFalse(self.frame([ANCHOR, CENTRE], 0.5))
        self.assertFalse(self.frame([], 0.6))

    def test_a_single_item_ring_fires_wherever_the_finger_is(self):
        self.wheel = ShortcutWheel([{"label": "Só", "shortcut": "F1"}],
                                   self.pressed.append, AXIS, AXIS)
        self.hold()
        self.frame([ANCHOR, (900, 500)], 0.3)
        self.assertEqual(self.wheel.selected, 0)
        self.frame([], 0.4)
        self.assertEqual(self.pressed, ["F1"])

    def test_many_slots_divide_the_ring_by_themselves(self):
        """The wheel has no fixed size: 24 items are 24 equal sectors."""
        self.wheel = ShortcutWheel(
            [{"label": f"S{index}", "shortcut": f"F{index}"} for index in range(24)],
            self.pressed.append, AXIS, AXIS)
        self.hold()
        middle = -math.pi / 2 + 11.5 * (2 * math.pi / 24)
        self.frame([ANCHOR, (500 + 500 * math.cos(middle),
                             500 + 500 * math.sin(middle))], 0.3)
        self.assertEqual(self.wheel.selected, 11)
        self.frame([], 0.4)
        self.assertEqual(self.pressed, ["F11"])

    def test_the_whole_gesture_scales_with_the_pad(self):
        """Nothing is absolute: a wide pad reports the same gesture in its own
        units and gets the same sectors."""
        self.wheel = ShortcutWheel(SLOTS, self.pressed.append,
                                   AbsInfo(0, 0, 2000, 0, 0, 0),
                                   AbsInfo(0, 0, 1000, 0, 0, 0))
        self.frame([(120, 120), (1000, 500)], 0.0)
        self.frame([(120, 120), (1000, 500)], 0.25)
        self.assertTrue(self.wheel.is_open)
        self.frame([(120, 120), (1800, 500)], 0.3)  # 0.4 of the width, right
        self.assertEqual(self.wheel.selected, 1)
        self.frame([], 0.4)
        self.assertEqual(self.pressed, ["F2"])

    def test_a_small_pad_uses_the_same_thresholds(self):
        self.wheel = ShortcutWheel(SLOTS, self.pressed.append, AbsInfo(0, 0, 400, 0, 0, 0),
                                   AbsInfo(0, 0, 400, 0, 0, 0))
        self.frame([(24, 24), (200, 200)], 0.0)
        self.frame([(24, 24), (200, 200)], 0.25)
        self.assertTrue(self.wheel.is_open)
        self.frame([(24, 24), (360, 200)], 0.3)
        self.assertEqual(self.wheel.selected, 1)
        self.frame([], 0.4)
        self.assertEqual(self.pressed, ["F2"])


if __name__ == "__main__":
    unittest.main()
