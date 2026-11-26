"""Behaviour tests for the three-finger gestures: resize/move the mapped area,
the quick 3-finger tap (undo) and the side-band + vertical sweep (power
toggle).

    python3 -m unittest discover -s tests -t tests -v

Frames are the tuples tt.devices.fingers produces: (x, y, y_at_touch, t_at_touch).
"""
import sys
import unittest
from pathlib import Path

from helpers import SRC  # noqa: F401

from evdev import AbsInfo

from poor_mans_tablet.core.geometry import fit_to_pad_aspect
from poor_mans_tablet.gestures.power_toggle import power_toggle_fires, power_toggle_pending
from poor_mans_tablet.gestures.resize_area import ResizeMoveArea
from poor_mans_tablet.gestures.undo import Undo

PAD_X, PAD_Y = 3209, 2097
SCREEN_W, SCREEN_H = 2560, 1600
X_AXIS = AbsInfo(0, 0, PAD_X, 0, 0, 0)
Y_AXIS = AbsInfo(0, 0, PAD_Y, 0, 0, 0)
PAD_ASPECT = PAD_X / PAD_Y
FULL = {"x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0}


def finger(x, y, start_y=None, start_time=0.0):
    return (x, y, start_y if start_y is not None else y, start_time)


class AreaHarness(unittest.TestCase):
    def setUp(self):
        # A mid-screen area: the screen itself cannot grow, and an area already
        # touching the edges cannot be panned further, so the assertions below
        # need room in both directions.
        self.start = fit_to_pad_aspect({"x0": 0.30, "y0": 0.25,
                                        "x1": 0.70, "y1": 0.65},
                                       PAD_ASPECT, SCREEN_W, SCREEN_H)
        self.area = dict(self.start)
        self.commits = []
        self.gesture = ResizeMoveArea(
            self.area, fit_to_pad_aspect, PAD_ASPECT, SCREEN_W, SCREEN_H,
            lambda area: self.commits.append(dict(area)), X_AXIS, Y_AXIS)

    def width(self, area):
        return area["x1"] - area["x0"]

    def center_x(self, area):
        return (area["x0"] + area["x1"]) / 2

    def play(self, timeline):
        """timeline = [(seconds, [(x, y), ...]), ...] with three fingers, slot 0
        first, exactly as the serve loop feeds it."""
        for now, finger_points in timeline:
            self.gesture.frame(list(range(len(finger_points))),
                               [finger(*p) for p in finger_points], now)
        return self.area


class AnchorGate(AreaHarness):
    """The corner finger only *enables* the gesture: without one parked in a
    corner zone, three fingers must not resize anything."""

    def test_without_a_corner_anchor_nothing_moves(self):
        area = self.play([(0.0, [(1500, 900), (1700, 1000), (1600, 1200)]),
                          (0.10, [(1300, 700), (2100, 1300), (1600, 1200)]),
                          (0.20, [(1100, 500), (2500, 1500), (1600, 1200)])])
        self.assertEqual(area, self.start)
        self.assertEqual(self.commits, [])

    def test_the_closest_corner_finger_becomes_the_anchor(self):
        self.gesture.frame([0, 1, 2], [finger(60, 60), finger(1500, 900),
                                       finger(2900, 1900)], 0.0)
        self.assertEqual(self.gesture.anchor_slot, 0)

    def test_an_anchor_hugging_a_side_is_not_a_corner(self):
        self.gesture.frame([0, 1, 2], [finger(60, 1000), finger(1500, 900),
                                       finger(2000, 1000)], 0.0)
        self.assertIsNone(self.gesture.anchor_slot)


class ResizingTheArea(AreaHarness):
    def test_movers_spreading_grow_the_area_and_keep_the_pad_aspect(self):
        timeline = [((0.1 * step),
                     [(60, 60), (1200 - 25 * step, 900 - 15 * step),
                      (1400 + 25 * step, 900 + 15 * step)])
                    for step in range(12)]
        area = self.play(timeline)
        self.assertGreater(self.width(area), self.width(self.start),
                           "spreading the fingers did not enlarge the area")
        height = area["y1"] - area["y0"]
        self.assertAlmostEqual(self.width(area) * SCREEN_W / (height * SCREEN_H),
                               PAD_ASPECT, places=2)

    def test_movers_together_slide_the_area_without_resizing_it(self):
        timeline = [((0.1 * step),
                     [(60, 60), (1200 - 60 * step, 900 - 40 * step),
                      (1400 - 60 * step, 940 - 40 * step)])
                    for step in range(10)]
        area = self.play(timeline)
        self.assertAlmostEqual(self.width(area), self.width(self.start),
                               delta=0.05)
        self.assertLess(self.center_x(area), self.center_x(self.start),
                        "the area did not follow the fingers")

    def test_the_anchor_may_wander_without_dragging_the_area(self):
        """Only the two movers decide, so the finger parked in the corner is
        free to slide around while the gesture is held."""
        sliding = [((0.1 * step),
                    [(60, 60), (1200 - 60 * step, 900),
                     (1400 - 60 * step, 940)]) for step in range(6)]
        wandering = [((0.1 * step),
                      [(60 + 100 * step, 60 + 80 * step),
                       (1200 - 60 * step, 900), (1400 - 60 * step, 940)])
                     for step in range(6)]
        self.play(sliding)
        moved = self.center_x(self.area)
        self.area.update(self.start)
        self.gesture.previous_baseline = None
        self.play(wandering)
        self.assertAlmostEqual(self.center_x(self.area), moved, places=4,
                               msg="the corner finger dragged the area with it")

    def test_shrinking_stops_at_the_minimum_instead_of_collapsing(self):
        timeline = [((0.05 * step),
                     [(60, 60), (1200 + 55 * step, 900 + 35 * step),
                      (1400 - 55 * step, 940 - 35 * step)])
                    for step in range(24)]
        self.play(timeline)
        self.assertGreater(self.width(self.area), 0.04)
        self.assertGreater(self.area["y1"] - self.area["y0"], 0.04)

    def test_a_finger_landing_far_away_rebaselines_instead_of_teleporting(self):
        self.play([(0.0, [(60, 60), (1200, 900), (1400, 940)]),
                   (0.10, [(60, 60), (1210, 905), (1410, 945)]),
                   (0.20, [(60, 60), (1220, 910), (1420, 950)])])
        before = dict(self.area)
        # Both movers vanish and reappear on the other side of the pad.
        self.gesture.frame([0, 1, 2], [finger(60, 60), finger(3000, 1900),
                                       finger(3100, 1950)], 0.30)
        self.assertEqual(self.area, before,
                         "a tracking-id swap dragged the area across the screen")

    def test_the_area_is_persisted_once_when_the_fingers_lift(self):
        self.play([(0.0, [(60, 60), (1200, 900), (1400, 940)]),
                   (0.10, [(60, 60), (1100, 850), (1500, 990)]),
                   (0.20, [(60, 60), (1000, 800), (1600, 1040)])])
        self.assertEqual(self.commits, [])
        self.gesture.reset()
        self.assertEqual(len(self.commits), 1)
        self.assertEqual(self.commits[0], self.area)

    def test_nothing_is_committed_when_the_gesture_did_nothing(self):
        self.play([(0.0, [(1500, 900), (1700, 1000), (1600, 1200)])])
        self.gesture.reset()
        self.assertEqual(self.commits, [])

    def test_hold_forgets_the_baseline_so_resize_and_toggle_can_coexist(self):
        self.play([(0.0, [(60, 60), (1200, 900), (1400, 940)]),
                   (0.10, [(60, 60), (1210, 905), (1410, 945)])])
        self.gesture.hold()
        moved_before = dict(self.area)
        self.gesture.frame([0, 1, 2], [finger(60, 60), finger(1900, 905),
                                       finger(2110, 945)], 0.20)
        self.assertEqual(self.area, moved_before,
                         "hold() should only re-baseline, never apply a jump")


class UndoTap(unittest.TestCase):
    def setUp(self):
        self.fired = []
        self.undo = Undo(lambda: self.fired.append(1), PAD_X)

    def press(self, timeline):
        for now, finger_points in timeline:
            self.undo.on_three_fingers(list(range(len(finger_points))),
                                       [finger(*p) for p in finger_points], now)

    def test_a_quick_three_finger_tap_undoes(self):
        self.press([(0.0, [(900, 800), (1200, 900), (1500, 1000)]),
                    (0.05, [(900, 800), (1200, 900), (1500, 1000)])])
        self.undo.on_finger_count(2, 0.10)
        self.undo.on_finger_count(0, 0.15)
        self.assertEqual(self.fired, [1])

    def test_the_tap_survives_the_fingers_lifting_one_by_one(self):
        self.press([(0.0, [(900, 800), (1200, 900), (1500, 1000)])])
        self.undo.on_finger_count(2, 0.08)
        self.undo.on_finger_count(1, 0.14)
        self.undo.on_finger_count(0, 0.20)
        self.assertEqual(self.fired, [1])

    def test_pressing_for_too_long_is_not_a_tap(self):
        self.press([(0.0, [(900, 800), (1200, 900), (1500, 1000)]),
                    (0.30, [(900, 800), (1200, 900), (1500, 1000)]),
                    (0.70, [(900, 800), (1200, 900), (1500, 1000)])])
        self.undo.on_finger_count(2, 0.80)
        self.undo.on_finger_count(0, 0.85)
        self.assertEqual(self.fired, [])

    def test_a_sweep_is_not_a_tap(self):
        """That is the on/off gesture, and it must not also undo."""
        self.press([(0.0, [(900, 800), (1200, 900), (1500, 1000)]),
                    (0.05, [(900, 800), (1200, 900), (1500, 1000)]),
                    (0.10, [(900 + 400, 800), (1200 + 400, 900),
                            (1500 + 400, 1000)]),
                    (0.15, [(900 + 800, 800), (1200 + 800, 900),
                            (1500 + 800, 1000)])])
        self.undo.on_finger_count(2, 0.20)
        self.undo.on_finger_count(0, 0.25)
        self.assertEqual(self.fired, [])

    def test_holding_them_down_and_releasing_late_does_not_undo(self):
        self.press([(0.0, [(900, 800), (1200, 900), (1500, 1000)])])
        self.undo.on_finger_count(0, 5.0)
        self.assertEqual(self.fired, [])


SIDE_RIGHT = [(3000, 700), (3100, 1300)]
SWEEP = (400, 300)


class PowerToggle(unittest.TestCase):
    def sweep(self, travel_frac, start_time=0.0, now=None, anchors=SIDE_RIGHT):
        now = 2.5 * travel_frac if now is None else now
        y = SWEEP[1] + travel_frac * PAD_Y
        return power_toggle_fires([finger(*anchors[0], start_time=start_time),
                                   finger(*anchors[1], start_time=start_time),
                                   finger(SWEEP[0], y, SWEEP[1], start_time)],
                                  X_AXIS, Y_AXIS, now)

    def test_a_full_vertical_sweep_toggles(self):
        self.assertTrue(self.sweep(0.50))

    def test_half_way_is_undecided_not_fired(self):
        finger_points = [finger(SIDE_RIGHT[0][0], SIDE_RIGHT[0][1], start_time=0.0),
               finger(SIDE_RIGHT[1][0], SIDE_RIGHT[1][1], start_time=0.0),
               finger(SWEEP[0], SWEEP[1] + 0.20 * PAD_Y, SWEEP[1], 0.0)]
        self.assertFalse(power_toggle_fires(finger_points, X_AXIS, Y_AXIS, 1.0))
        self.assertTrue(power_toggle_pending(finger_points, X_AXIS, Y_AXIS, 1.0))

    def test_two_fingers_on_opposite_sides_never_toggle(self):
        finger_points = [finger(200, 900, 900, 0.0), finger(3100, 900, 900, 0.0),
               finger(1600, 200, 200, 0.0)]
        swept = [finger_points[0], finger_points[1], finger(1600, 200 + 0.8 * PAD_Y, 200, 0.0)]
        self.assertFalse(power_toggle_fires(swept, X_AXIS, Y_AXIS, 1.0))
        self.assertFalse(power_toggle_pending(swept, X_AXIS, Y_AXIS, 1.0))

    def test_the_left_side_works_the_same_way(self):
        finger_points = [finger(200, 700, 700, 0.0), finger(300, 1300, 1300, 0.0),
               finger(1600, 200 + 0.5 * PAD_Y, 200, 0.0)]
        self.assertTrue(power_toggle_fires(finger_points, X_AXIS, Y_AXIS, 1.0))

    def test_the_side_fingers_may_wobble_inside_the_band(self):
        finger_points = [finger(2950, 700, 700, 0.0), finger(3050, 1350, 1350, 0.0),
               finger(1600, 200 + 0.5 * PAD_Y, 200, 0.0)]
        self.assertTrue(power_toggle_fires(finger_points, X_AXIS, Y_AXIS, 1.0))

    def test_a_sweep_that_started_too_long_ago_is_stale(self):
        self.assertFalse(self.sweep(0.50, start_time=0.0, now=10.0))

    def test_four_fingers_are_not_this_gesture(self):
        finger_points = [finger(3000, 700, 700, 0.0), finger(3100, 1300, 1300, 0.0),
               finger(400, 200, 200, 0.0), finger(600, 900, 900, 0.0)]
        self.assertFalse(power_toggle_fires(finger_points, X_AXIS, Y_AXIS, 1.0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
