"""Gesture priority at the boundary between the device loop and recognizers."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from evdev import AbsInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tt.gestures.router import GestureRouter

AXIS = AbsInfo(0, 0, 1000, 0, 0, 0)


class GesturePriority(unittest.TestCase):
    def setUp(self):
        self.drawing = Mock()
        self.drawing.frame.return_value = False
        self.scroll = Mock()
        self.resize = Mock()
        self.undo = Mock()
        self.undo.is_pending.return_value = False
        self.router = GestureRouter(self.drawing, self.scroll, self.resize,
                                    self.undo, AXIS, AXIS)

    def test_two_fingers_scroll_when_the_eraser_is_not_pending(self):
        finger_points = [(400, 500, 500, 1), (600, 500, 500, 1)]
        self.assertFalse(self.router.frame([0, 1], finger_points, 1.1))
        self.scroll.frame.assert_called_once_with(finger_points, 1.1, None, [0, 1])

    def test_eraser_episode_suppresses_scroll(self):
        self.drawing.frame.return_value = True
        self.router.frame([0, 1], [(400, 500), (600, 500)], 1.1)
        self.scroll.frame.assert_not_called()
        self.scroll.reset.assert_called_once_with()

    def test_shift_is_forwarded_to_drawing(self):
        finger_points = [(500, 500)]
        self.router.frame([0], finger_points, 1.1, shift_held=True)
        self.drawing.frame.assert_called_once_with(
            [0], finger_points, 1.1, 1000, True, None)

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
        with patch("tt.gestures.router.notify"):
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
