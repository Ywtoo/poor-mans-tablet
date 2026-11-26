"""Gesture priority at the boundary between the device loop and recognizers."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from evdev import AbsInfo

from helpers import SRC  # noqa: F401
from poor_mans_tablet.gestures.router import GestureCoordinator

AXIS = AbsInfo(0, 0, 1000, 0, 0, 0)


class GesturePriority(unittest.TestCase):
    def setUp(self):
        self.drawing = Mock()
        self.drawing.frame.return_value = False
        self.drawing.write_lock_contact_id = None
        self.drawing.write_lock_drains_contacts = False
        self.scroll = Mock()
        self.resize = Mock()
        self.undo = Mock()
        self.undo.is_pending.return_value = False
        self.router = GestureCoordinator(self.drawing, self.scroll, self.resize,
                                         self.undo, AXIS, AXIS)

    def test_the_shortcut_wheel_owns_its_frame_and_stops_the_stroke(self):
        self.router.wheel = Mock()
        self.router.wheel.frame.return_value = True
        self.assertFalse(self.router.frame([0, 1], [(30, 30), (500, 500)], 1.1))
        self.drawing.frame.assert_not_called()
        self.drawing.cancel.assert_called_once_with()
        self.scroll.reset.assert_called_once_with()
        self.resize.frame.assert_not_called()

    def test_three_fingers_reset_the_shortcut_wheel(self):
        self.router.wheel = Mock()
        finger_points = [(100, 100, 100, 1), (400, 500, 500, 1), (600, 500, 500, 1)]
        self.assertFalse(self.router.frame([0, 1, 2], finger_points, 1.1))
        self.router.wheel.frame.assert_not_called()
        self.router.wheel.reset.assert_called_once_with()

    def test_two_fingers_scroll_when_the_wheel_does_not_own_the_frame(self):
        finger_points = [(400, 500, 500, 1), (600, 500, 500, 1)]
        self.assertFalse(self.router.frame([0, 1], finger_points, 1.1))
        self.scroll.frame.assert_called_once_with(finger_points, 1.1, None, [0, 1],
                                                  allow_zoom=True)

    def test_the_wheel_identification_window_silences_zoom(self):
        """A selector moving near the centre during the hold is not a pinch."""
        self.router.wheel = Mock()
        self.router.wheel.frame.return_value = False
        self.router.wheel.identifying = True
        finger_points = [(30, 30), (500, 500)]
        self.assertFalse(self.router.frame([0, 1], finger_points, 1.1))
        self.scroll.frame.assert_called_once_with(finger_points, 1.1, None,
                                                  [0, 1], allow_zoom=False)

    def test_the_wheel_keeps_scroll_out_while_it_owns_the_frame(self):
        self.router.wheel = Mock()
        self.router.wheel.frame.return_value = True
        self.router.frame([0, 1], [(30, 30), (500, 500)], 1.1)
        self.scroll.frame.assert_not_called()
        self.scroll.reset.assert_called_once_with()

    def test_scroll_keys_are_released_before_resuming_a_single_finger_stroke(self):
        events = []
        self.scroll.reset.side_effect = lambda: events.append("release-scroll")
        self.drawing.frame.side_effect = lambda *args: events.append("draw") or False
        self.router.frame([0], [(500, 500)], 1.1)
        self.assertEqual(events, ["release-scroll", "draw"])

    def test_a_possible_undo_blocks_area_adjustment(self):
        self.undo.is_pending.return_value = True
        self.router.frame([0, 1, 2], [(400, 500, 500, 1)] * 3, 1.1)
        self.resize.frame.assert_not_called()
        self.resize.hold.assert_called_once_with()
        self.drawing.on_three_fingers.assert_called_once_with()
        self.scroll.reset.assert_called_once_with()

    def test_a_half_power_swipe_blocks_area_adjustment(self):
        finger_points = [(100, 300, 300, 1), (200, 300, 300, 1), (700, 700, 500, 1)]
        self.assertFalse(self.router.frame([0, 1, 2], finger_points, 1.1))
        self.resize.frame.assert_not_called()
        self.resize.hold.assert_called_once_with()

    def test_a_full_power_swipe_stops_without_moving_the_area(self):
        finger_points = [(100, 300, 300, 1), (200, 300, 300, 1), (700, 900, 500, 1)]
        with patch("poor_mans_tablet.gestures.router.notify_off"):
            self.assertTrue(self.router.frame([0, 1, 2], finger_points, 1.1))
        self.resize.frame.assert_not_called()
        self.drawing.frame.assert_not_called()

    def test_area_adjustment_runs_after_other_three_finger_gestures_are_rejected(self):
        finger_points = [(100, 100, 100, 1), (400, 500, 500, 1), (600, 500, 500, 1)]
        self.assertFalse(self.router.frame([0, 1, 2], finger_points, 1.1))
        self.resize.frame.assert_called_once_with([0, 1, 2], finger_points, 1.1, None)
        self.resize.hold.assert_not_called()

    def test_four_fingers_stop_without_emitting_drawing_or_scroll(self):
        self.assertTrue(self.router.frame([0, 1, 2, 3], [(500, 500)] * 4, 1.1))
        self.drawing.frame.assert_not_called()
        self.scroll.frame.assert_not_called()

    def test_explicit_drawing_lock_ignores_extra_fingers_and_emergency_chord(self):
        self.drawing.write_lock_contact_id = 8
        points = [(100, 100), (200, 200), (300, 300), (400, 400)]
        self.assertFalse(self.router.frame([8, 9, 10, 11], points, 1.1))
        self.drawing.frame.assert_called_once_with(
            [8], [points[0]], 1.1, 1000, None)
        self.scroll.frame.assert_not_called()
        self.resize.frame.assert_not_called()

    def test_fingers_remaining_after_owner_lifts_are_discarded_until_all_up(self):
        self.drawing.write_lock_contact_id = 8
        self.drawing.write_lock_drains_contacts = True
        # Four leftover contacts cannot trigger emergency stop in this episode.
        self.assertFalse(self.router.frame([9, 10, 11, 12], [(0, 0)] * 4, 1.1))
        self.drawing.write_lock_contact_id = None
        self.assertTrue(self.router.write_lock_draining)
        self.assertFalse(self.router.frame([9, 10], [(0, 0)] * 2, 1.2))
        self.assertFalse(self.router.frame([], [], 1.3))
        self.assertFalse(self.router.write_lock_draining)
        self.assertTrue(self.router.frame([9, 10, 11, 12], [(0, 0)] * 4, 1.4))
