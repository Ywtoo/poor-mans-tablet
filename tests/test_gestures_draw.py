"""Behaviour tests for the 1-2 finger touch machine (tt.gestures.draw): when the
tablet draws, when it only moves the pointer, when it click-drags, when it
erases, and how the eraser MODE episode is recognised.

    python3 -m unittest discover -s tests -t tests -v

No hardware, no /dev/uinput, no compositor: the tablet below is a recorder, so
these assert the decisions (point / click-drag / draw / erase), not what the
desktop does with the events.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from evdev import ecodes

from tt.gestures import draw
from tt.gestures.draw import Drawing

PAD_X = 3209


class FakeTablet:
    """Stands in for Pointer: records the decision made for each frame."""

    def __init__(self):
        self.calls = []

    def cursor_frame(self, x, y, left=False, right=False):
        self.calls.append(("cursor", x, y, bool(left), bool(right)))

    def draw_frame(self, x, y, touch, eraser=False):
        self.calls.append(("draw", x, y, bool(touch), bool(eraser)))

    def hide(self):
        self.calls.append(("hide",))

    def draws(self):
        return [c for c in self.calls if c[0] == "draw"]

    def cursors(self):
        return [c for c in self.calls if c[0] == "cursor"]

    def last(self):
        return self.calls[-1]


class TouchMachine(unittest.TestCase):
    """`replay(timeline)` replays frames the way the serve loop does:
    timeline = [(seconds, [(x, y), ...]), ...] with one entry per SYN_REPORT."""

    def setUp(self):
        self.tablet = FakeTablet()
        self.drawing = Drawing(self.tablet)
        self.notes = []
        self.caps = False
        self._saved_caps = draw.caps_on
        self._saved_notify = draw.notify
        draw.caps_on = lambda: self.caps
        draw.notify = lambda msg, *a, **k: self.notes.append(msg)

    def tearDown(self):
        draw.caps_on = self._saved_caps
        draw.notify = self._saved_notify

    def replay(self, timeline, buttons=None):
        buttons = buttons or {}
        for index, (now, finger_points) in enumerate(timeline):
            for code, value in buttons.get(index, ()):
                self.drawing.handle_button(code, value, ecodes)
            self.drawing.frame(list(range(len(finger_points))), finger_points, now, PAD_X)
        return self.tablet


class PointingIsNotDrawing(TouchMachine):
    """Drawing needs explicit intent. A bare touch, or a bare pad-button press,
    must stay a pointer/click, or selecting text and moving windows would
    paint."""

    def test_a_finger_sliding_without_trigger_only_moves_the_pointer(self):
        tablet = self.replay([(0.0, [(1000, 1000)]),
                           (0.0125, [(1050, 1020)]),
                           (0.025, [(1100, 1040)])])
        self.assertEqual(tablet.draws(), [])
        self.assertEqual(len(tablet.cursors()), 3)
        self.assertEqual({c[3] for c in tablet.cursors()}, {False})

    def test_the_left_button_is_a_click_drag_and_not_a_stroke(self):
        tablet = self.replay(
            [(0.0, [(1000, 1000)]), (0.05, [(1100, 1050)])],
            buttons={0: [(ecodes.BTN_LEFT, 1)]})
        self.assertEqual(tablet.draws(), [], "a plain button press drew")
        self.assertEqual([c[3] for c in tablet.cursors()], [True, True])
        self.assertEqual([c[4] for c in tablet.cursors()], [False, False])

    def test_the_right_button_without_trigger_is_a_right_click(self):
        tablet = self.replay(
            [(0.0, [(1000, 1000)])],
            buttons={0: [(ecodes.BTN_RIGHT, 1)]})
        self.assertEqual(tablet.draws(), [])
        self.assertEqual(tablet.cursors()[0][4], True)

    def test_a_single_quick_tap_does_not_stroke(self):
        tablet = self.replay([(0.0, [(1200, 900)]), (0.10, [])])
        self.assertEqual(tablet.draws(), [])
        self.assertEqual(tablet.calls[-1], ("hide",))

    def test_two_fingers_never_draw(self):
        tablet = self.replay([(0.0, [(900, 900), (1500, 900)]),
                           (0.20, [(880, 880), (1480, 880)])])
        self.assertEqual(tablet.draws(), [])
        self.assertEqual(tablet.cursors(), [])


class DrawingTriggers(TouchMachine):
    """The three documented ways to say "paint": double-tap and hold, Shift
    held, CapsLock on."""

    def test_double_tap_then_hold_draws_until_the_finger_lifts(self):
        tablet = self.replay([(0.0, [(1200, 900)]),        # 1st tap
                           (0.10, []),                  # lifted, quick
                           (0.25, [(1210, 905)]),       # 2nd tap lands, held
                           (0.35, [(1300, 950)]),
                           (0.45, [(1400, 1000)]),
                           (0.55, [])])                 # release, stop
        draws = tablet.draws()
        self.assertEqual([d[3] for d in draws], [True] * 3)
        self.assertEqual(draws[0][1:3], (1210, 905))
        self.assertEqual(tablet.calls[-1], ("hide",))
        self.assertIsNone(self.drawing.write_lock_contact_id,
                          "double-tap drawing does not start palm protection")

    def test_armed_shift_stroke_continues_until_its_finger_lifts(self):
        self.drawing.arm_key_write(17)
        self.drawing.frame([17], [(1200, 900)], 0.0, PAD_X)
        self.assertEqual(len(self.tablet.draws()), 1)
        self.assertEqual(self.drawing.write_lock_contact_id, 17)

        self.drawing.frame([17], [(1300, 950)], 0.1, PAD_X)
        self.assertEqual(len(self.tablet.draws()), 2,
                         "the Shift press arms this stroke through finger lift")
        self.assertEqual(self.drawing.write_lock_contact_id, 17,
                         "extra contacts remain ignored until the owner lifts")

        self.drawing.frame([], [], 0.2, PAD_X)
        self.assertIsNone(self.drawing.write_lock_contact_id)

    def test_a_slow_second_tap_is_not_a_double_tap(self):
        """The 2nd touch only locks the stroke if it lands within 0.35 s."""
        tablet = self.replay([(0.0, [(1200, 900)]),
                           (0.10, []),
                           (0.90, [(1210, 905)]),
                           (1.00, [(1300, 950)])])
        self.assertEqual(tablet.draws(), [])

    def test_a_second_tap_far_away_is_not_a_double_tap(self):
        tablet = self.replay([(0.0, [(200, 400)]),
                           (0.10, []),
                           (0.25, [(2600, 1800)]),
                           (0.35, [(2700, 1850)])])
        self.assertEqual(tablet.draws(), [])

    def test_shift_press_arms_the_stroke_for_its_single_contact(self):
        self.drawing.arm_key_write(0)
        tablet = self.replay([(0.0, [(1000, 1000)]), (0.05, [(1100, 1050)])])
        self.assertEqual([d[3] for d in tablet.draws()], [True, True])

    def test_caps_lock_does_the_same_without_any_key_being_held(self):
        self.caps = True
        tablet = self.replay([(0.0, [(1000, 1000)])])
        self.assertEqual([d[3] for d in tablet.draws()], [True])
        self.assertEqual(self.drawing.write_lock_contact_id, 0)


class Erasing(TouchMachine):
    def test_right_button_while_drawing_is_the_momentary_eraser(self):
        self.drawing.arm_key_write(0)
        tablet = self.replay(
            [(0.0, [(1000, 1000)]), (0.05, [(1100, 1050)])],
            buttons={0: [(ecodes.BTN_RIGHT, 1)]})
        self.assertEqual([d[4] for d in tablet.draws()], [True, True])
        self.assertEqual([d[3] for d in tablet.draws()], [True, True])

    def test_still_finger_plus_two_quick_taps_turns_eraser_mode_on(self):
        """The anchor sits still for >0.3 s; the other finger taps twice
        quickly. This is the persistent write/erase switch."""
        tablet = self.replay([
            (0.0,  [(500, 1000)]),                       # anchor lands
            (0.40, [(500, 1000), (1500, 1000)]),         # tapper lands
            (0.60, [(500, 1000)]),                       # tap 1 lifts
            (0.75, [(500, 1000), (1500, 1000)]),         # tapper lands again
            (0.95, [(500, 1000)]),                       # tap 2 lifts -> toggle
        ])
        self.assertTrue(self.drawing.eraser_mode)
        self.assertEqual(self.notes,
                         ["ERASER MODE — same gesture again to draw"])

        # ... and from now on a drawing stroke erases with no button held.
        self.caps = True
        tablet.calls.clear()
        self.replay([(1.2, [(1000, 1000)]), (1.3, [(1100, 1050)])])
        self.assertEqual([d[4] for d in tablet.draws()], [True, True])
        self.assertEqual([d[3] for d in tablet.draws()], [True, True])

    def test_the_same_gesture_turns_eraser_mode_back_off(self):
        self.drawing.eraser_mode = True
        self.replay([
            (0.0,  [(500, 1000)]),
            (0.40, [(500, 1000), (1500, 1000)]),
            (0.60, [(500, 1000)]),
            (0.75, [(500, 1000), (1500, 1000)]),
            (0.95, [(500, 1000)]),
        ])
        self.assertFalse(self.drawing.eraser_mode)
        self.assertEqual(self.notes, ["DRAW MODE"])

    def test_the_taps_are_not_counted_when_the_anchor_is_moving(self):
        """Two fingers sliding together is scroll, not the eraser switch: only a
        finger that held still for 0.3 s becomes the anchor."""
        self.replay([
            (0.0,  [(500, 1000), (1500, 1000)]),
            (0.10, [(520, 1010), (1520, 1010)]),
            (0.20, [(540, 1020), (1540, 1020)]),
            (0.30, [(500, 1000)]),
            (0.45, [(500, 1000), (1500, 1000)]),
            (0.65, [(500, 1000)]),
        ])
        self.assertFalse(self.drawing.eraser_mode)
        self.assertEqual(self.notes, [])


class EpisodesAreClosed(TouchMachine):
    def test_the_two_finger_episode_suppresses_the_page_scroll(self):
        """frame() must report the episode so the loop skips Scroll.frame, or
        toggling the eraser would also drag the page."""
        self.caps = False
        self.replay([(0.0, [(500, 1000)]),
                  (0.40, [(500, 1000), (1500, 1000)])])
        active = self.drawing.frame([0, 1], [(500, 1000), (1510, 1000)],
                                    0.4125, PAD_X)
        self.assertTrue(active)

    def test_three_fingers_down_clear_the_stroke_bookkeeping(self):
        self.replay([(0.0, [(1200, 900)])])
        self.drawing.on_three_fingers()
        self.assertEqual(self.tablet.calls[-1], ("hide",))
        self.assertFalse(self.drawing.stroke.active)
        self.tablet.calls.clear()
        # A finger landing afterwards is a fresh touch, not a held stroke.
        self.replay([(1.0, [(1200, 900)])])
        self.assertEqual(self.tablet.draws(), [])

    def test_a_moved_first_touch_is_not_remembered_as_a_tap(self):
        """Pressing, sliding a long way and lifting must not make the *next*
        touch a double-tap stroke."""
        tablet = self.replay([(0.0, [(200, 200)]),
                           (0.50, [(2800, 1900)]),
                           (0.60, []),
                           (0.70, [(2800, 1900)]),
                           (0.80, [(2900, 1950)])])
        self.assertEqual(tablet.draws(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
