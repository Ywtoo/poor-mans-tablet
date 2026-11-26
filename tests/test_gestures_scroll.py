"""Hardware-free behaviour tests for the two-finger gestures and the synthetic
wheel/keyboard devices.

    python3 -m unittest discover -s tests -t tests -v

These cover the parts that are pure logic: gesture classification, the event
signs handed to the wheel, and where the scroll direction comes from.
tests/fakepad.py and tests/gesturepad.py stay for manual end-to-end
runs against the real compositor, since nothing here can assert what KWin does.
"""
import math
import os
import random
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from helpers import SRC  # noqa: F401

from evdev import AbsInfo, ecodes

from poor_mans_tablet.devices import detect, wheel_keys
from poor_mans_tablet.gestures.scroll import SCROLL_SETTLE_DELAY, Scroll

PAD_X, PAD_Y = 3209, 2097
FRAME_DT = 1 / 80.0


class Recorder:
    """Stands in for WheelKeys: counts what the gesture layer emitted."""

    def __init__(self):
        self.scrolls = []
        self.pinches = []

    def scroll(self, dy_frac, dx_frac):
        self.scrolls.append((dy_frac, dx_frac))

    def pinch(self, direction):
        self.pinches.append(direction)

    def reset(self):
        pass


def play(frames, dt=FRAME_DT, allow_zoom=True):
    """Feed finger frames (as the daemon does) and return the recorder."""
    rec = Recorder()
    scroll = Scroll(rec, PAD_X, PAD_Y)
    t = 0.0
    previous = None
    for left, right in frames:
        movement = ({0: (0.0, 0.0), 1: (0.0, 0.0)} if previous is None else
                    {0: (left[0] - previous[0][0], left[1] - previous[0][1]),
                     1: (right[0] - previous[1][0], right[1] - previous[1][1])})
        scroll.frame([(left[0], left[1], 0, 0), (right[0], right[1], 0, 0)], t,
                     movement, [0, 1], allow_zoom=allow_zoom)
        previous = (left, right)
        t += dt
    return rec


def pinch_frames(spread_px, n=24, drift=0.0, wobble=0.0, seed=1, closing=False):
    """Two fingers separated along X, changing their distance by spread_px."""
    rnd = random.Random(seed)
    out = []
    half0, half1 = (600, 600 + spread_px // 2) if not closing else (600 + spread_px // 2, 600)
    for i in range(n):
        half = half0 + (half1 - half0) * (i / (n - 1))
        cx = 1600 + drift * i
        dx = wobble * rnd.uniform(-1, 1)
        dy = wobble * rnd.uniform(-1, 1)
        out.append(((cx - half + dx, 1000 + dy), (cx + half + dx, 1000 + dy)))
    return out


def scroll_frames(travel_px=14, n=24, wobble=0.0, axis="v", spread_drift=0.0, seed=2):
    """Two fingers translating together. Wobble is independent per finger (as
    real sensor jitter is), so it partly cancels in the centroid and the spread.
    axis="v" = fingers side by side along X, stroke travelling down Y."""
    rnd = random.Random(seed)

    def j():
        return wobble * rnd.uniform(-1, 1)

    out = []
    for i in range(n):
        step = travel_px * i
        half = 400 + spread_drift * i
        if axis == "v":
            out.append(((1200 - half + j(), 1000 + step + j()),
                        (1200 + half + j(), 1000 + step + j())))
        else:
            out.append(((1000 + step + j(), 1200 - half + j()),
                        (1000 + step + j(), 1200 + half + j())))
    return out


class WheelIdentificationWindow(unittest.TestCase):
    """While the shortcut wheel only identifies its pair (corner anchor + centre
    finger), the selector drifting near the centre used to read as a pinch and
    zoom the app before the wheel even opened."""

    def test_the_undecided_pair_emits_nothing(self):
        rec = play(pinch_frames(400), allow_zoom=False)
        self.assertEqual((rec.pinches, rec.scrolls), ([], []))

    def test_zoom_resumes_when_the_pair_is_not_the_wheel(self):
        rec = Recorder()
        scroll = Scroll(rec, PAD_X, PAD_Y)
        t = 0.0
        previous = None
        for index, (left, right) in enumerate(pinch_frames(400)):
            movement = ({0: (0.0, 0.0), 1: (0.0, 0.0)} if previous is None else
                        {0: (left[0] - previous[0][0], left[1] - previous[0][1]),
                         1: (right[0] - previous[1][0], right[1] - previous[1][1])})
            scroll.frame([(left[0], left[1], 0, 0), (right[0], right[1], 0, 0)],
                         t, movement, [0, 1], allow_zoom=index >= 15)
            previous = (left, right)
            t += FRAME_DT
        self.assertGreater(len(rec.pinches), 0)


class PinchIsDetected(unittest.TestCase):
    """A pinch must zoom. It used to be gated on a 2%-of-the-pad spread change
    *in a single frame*, which no real pinch reaches, so the gesture emitted
    neither zoom nor scroll."""

    def test_normal_pinches_zoom(self):
        shapes = {
            "light 200px": pinch_frames(200),
            "medium 400px": pinch_frames(400),
            "hard 900px": pinch_frames(900, n=20),
            "tiny 100px": pinch_frames(100, n=32),
            "slow 400px over 0.5s": pinch_frames(400, n=40),
            "pinch close": pinch_frames(400, closing=True),
            "with hand drift 6px/f": pinch_frames(400, drift=6),
            "with finger wobble 12px": pinch_frames(400, wobble=12),
        }
        for name, frames in shapes.items():
            with self.subTest(shape=name):
                rec = play(frames)
                self.assertGreater(len(rec.pinches), 0,
                                   f"{name} produced no zoom")
                self.assertEqual(len(rec.scrolls), 0,
                                 f"{name} leaked into page scroll")

    def test_spreading_and_closing_both_report_direction(self):
        self.assertEqual(set(play(pinch_frames(400)).pinches), {1})
        self.assertEqual(set(play(pinch_frames(400, closing=True)).pinches), {-1})

    def test_documented_limitation_fast_lateral_drift_reads_as_scroll(self):
        """Pinching while the whole hand slides sideways (~1100px/s) moves the
        centroid more than the spread, so it is treated as scroll on purpose."""
        rec = play(pinch_frames(400, drift=14))
        self.assertEqual(rec.pinches, [])
        self.assertGreater(len(rec.scrolls), 0)


class ScrollIsNotStolenByPinch(unittest.TestCase):
    def test_two_finger_scroll_never_zooms(self):
        shapes = {
            "clean vertical": scroll_frames(),
            "slow vertical": scroll_frames(travel_px=5, n=30),
            "flick with wobble": scroll_frames(travel_px=30, n=16, wobble=20),
            "horizontal": scroll_frames(axis="h"),
            "horizontal wobbly": scroll_frames(axis="h", wobble=20),
            "fingers wobble 40px": scroll_frames(wobble=40),
            "fingers diverge slightly": scroll_frames(spread_drift=8),
        }
        for name, frames in shapes.items():
            with self.subTest(shape=name):
                self.assertEqual(play(frames).pinches, [],
                                 f"{name} was misread as a pinch")

    def test_two_finger_scroll_still_scrolls(self):
        """No dead zone: a stroke that passes neither gate must not be silent."""
        shapes = {
            "clean vertical": scroll_frames(),
            "slow vertical": scroll_frames(travel_px=5, n=30),
            "fingers diverge 8px/f": scroll_frames(spread_drift=8),
        }
        for name, frames in shapes.items():
            with self.subTest(shape=name):
                self.assertGreater(len(play(frames).scrolls), 0,
                                   f"{name} produced nothing at all")


class ScrollFollowsRawDeltas(unittest.TestCase):
    """The low-pass filter exists only to stabilise the pinch/scroll decision.
    What reaches the wheel must be the raw finger motion, so the tuned scroll
    travel never changes by accident."""

    def expected_vertical(self, frames, dt):
        out = []
        prev = None
        t = 0.0
        for left, right in frames:
            cx = (left[0] + right[0]) / 2.0
            cy = (left[1] + right[1]) / 2.0
            if prev is not None and t >= SCROLL_SETTLE_DELAY:
                dcx, dcy = cx - prev[0], cy - prev[1]
                velocity = math.hypot(abs(dcx / PAD_X) / dt,
                                      abs(dcy / PAD_Y) / dt)
                gain = Scroll._accel(velocity)
                out.append(round(dcy / PAD_Y * gain, 9))
            prev = (cx, cy)
            t += dt
        return out

    def test_vertical_output_matches_the_raw_pipeline(self):
        for wobble in (0, 15, 40):
            with self.subTest(wobble=wobble):
                frames = scroll_frames(wobble=wobble, seed=7)
                got = [round(dy, 9) for dy, _dx in play(frames).scrolls]
                self.assertEqual(got, self.expected_vertical(frames, FRAME_DT))

    def test_axis_lock_keeps_a_vertical_drag_off_the_horizontal_axis(self):
        """The lock commits ~0.22s into the stroke, so the second half of a 0.6s
        wobbly vertical drag must report nothing sideways."""
        scrolls = play(scroll_frames(travel_px=30, n=48, wobble=15)).scrolls
        after_lock = scrolls[len(scrolls) // 2:]
        self.assertTrue(after_lock)
        self.assertEqual({dx for _dy, dx in after_lock}, {0.0})


def fake_wheel(natural):
    """WheelKeys without touching /dev/uinput."""
    obj = object.__new__(wheel_keys.WheelKeys)
    obj.natural = natural
    obj.wheel_accumulator = {"vertical": 0.0, "horizontal": 0.0}
    obj.writes = []
    obj.scroll_uinput = FakeDevice(obj.writes)
    obj.keyboard_uinput = FakeDevice(obj.writes, "kbd")
    obj.zoom_held = False
    obj.zoom_keys = (ecodes.KEY_LEFTCTRL,)
    obj.scroll_modifiers = {"vertical": (), "horizontal": ()}
    obj.scroll_wheel_axes = {"vertical": "vertical", "horizontal": "horizontal"}
    obj.scroll_sensitivity = {"vertical": 1.0, "horizontal": 1.0}
    obj.scroll_keys_held = ()
    obj._last_pinch = 0.0
    return obj


class FakeDevice:
    def __init__(self, sink, tag="wheel"):
        self.sink = sink
        self.tag = tag

    def write(self, _type, code, value):
        self.sink.append((self.tag, code, value))

    def syn(self):
        pass

    def close(self):
        pass


class WheelEventSigns(unittest.TestCase):
    """Content-follows-finger in natural mode, on both axes."""

    def test_swipe_down_scrolls_the_page_down(self):
        dev = fake_wheel(True)
        dev.scroll(0.01, 0.0)
        _tag, code, value = dev.writes[0]
        self.assertEqual(code, ecodes.REL_WHEEL_HI_RES)
        self.assertGreater(value, 0)

    def test_swipe_right_moves_the_content_right(self):
        dev = fake_wheel(True)
        dev.scroll(0.0, 0.01)
        _tag, code, value = dev.writes[0]
        self.assertEqual(code, ecodes.REL_HWHEEL_HI_RES)
        # REL_HWHEEL counts the opposite way from REL_WHEEL in the kernel ABI.
        self.assertLess(value, 0)

    def test_inverted_mode_flips_both_axes_together(self):
        dev = fake_wheel(False)
        dev.scroll(0.01, 0.0)
        vertical = dev.writes[0][2]
        dev2 = fake_wheel(False)
        dev2.scroll(0.0, 0.01)
        horizontal = dev2.writes[0][2]
        self.assertLess(vertical, 0)
        self.assertGreater(horizontal, 0)

    def test_full_sweep_travel_is_the_tuned_scale(self):
        dev = fake_wheel(True)
        for _ in range(80):
            dev.scroll(1.0 / 80, 0.0)
        units = sum(v for _t, c, v in dev.writes
                    if c == ecodes.REL_WHEEL_HI_RES)
        self.assertAlmostEqual(units, wheel_keys.SCROLL_VERTICAL_SCALE,
                               delta=wheel_keys.SCROLL_VERTICAL_SCALE * 0.02)


class ConfigurableScrolling(unittest.TestCase):
    def test_default_navigation_sends_photoshop_chords_on_the_vertical_wheel(self):
        events = []
        def device(_capabilities, name):
            return FakeDevice(events, "wheel" if name.endswith("Scroll") else "kbd")
        with patch.object(wheel_keys, "_natural_scroll", return_value=(True, "test")), \
                patch.object(wheel_keys, "UInput", side_effect=device), \
                patch.object(wheel_keys.time, "sleep"):
            dev = wheel_keys.WheelKeys()
            self.assertEqual(dev.zoom_keys, (ecodes.KEY_LEFTALT,))
            dev.scroll(0, .1)
            self.assertEqual(events[0], ("kbd", ecodes.KEY_LEFTCTRL, 1))
            self.assertIn(("wheel", ecodes.REL_WHEEL_HI_RES, 180), events)
            self.assertFalse(any(code == ecodes.REL_HWHEEL_HI_RES for _tag, code, _value in events))
            dev.pinch(1)
            self.assertIn(("kbd", ecodes.KEY_LEFTCTRL, 0), events)
            self.assertIn(("kbd", ecodes.KEY_LEFTALT, 1), events)
            dev.close()

    def test_each_axis_uses_its_own_sensitivity(self):
        dev = fake_wheel(True)
        dev.scroll_sensitivity = {"vertical": .25, "horizontal": .5}
        dev.scroll(.1, .1)
        values = {code: value for tag, code, value in dev.writes
                  if tag == "wheel" and code in (ecodes.REL_WHEEL_HI_RES,
                                                  ecodes.REL_HWHEEL_HI_RES)}
        self.assertEqual(values[ecodes.REL_WHEEL_HI_RES], 60)
        self.assertEqual(values[ecodes.REL_HWHEEL_HI_RES], -90)

    def test_modifier_precedes_wheel_and_stays_held_until_release(self):
        dev = fake_wheel(True)
        dev.scroll_modifiers["vertical"] = (ecodes.KEY_LEFTALT,)
        with patch.object(wheel_keys.time, "sleep"):
            dev.scroll(.1, 0)
            dev.scroll(.1, 0)
        self.assertEqual(dev.writes[0], ("kbd", ecodes.KEY_LEFTALT, 1))
        self.assertEqual(dev.writes.count(("kbd", ecodes.KEY_LEFTALT, 1)), 1)
        self.assertNotIn(("kbd", ecodes.KEY_LEFTALT, 0), dev.writes)
        dev.reset()
        self.assertEqual(dev.writes[-1], ("kbd", ecodes.KEY_LEFTALT, 0))

    def test_axes_with_different_keys_do_not_leak_the_previous_modifier(self):
        dev = fake_wheel(True)
        dev.scroll_modifiers = {"vertical": (ecodes.KEY_LEFTALT,),
                                "horizontal": (ecodes.KEY_LEFTSHIFT,)}
        with patch.object(wheel_keys.time, "sleep"):
            dev.scroll(.1, .1)
        dev.close()
        keys = [event for event in dev.writes if event[0] == "kbd"]
        self.assertEqual(keys, [("kbd", ecodes.KEY_LEFTALT, 1),
                                ("kbd", ecodes.KEY_LEFTALT, 0),
                                ("kbd", ecodes.KEY_LEFTSHIFT, 1),
                                ("kbd", ecodes.KEY_LEFTSHIFT, 0)])

    def test_zoom_releases_scroll_key_before_latching_its_own(self):
        dev = fake_wheel(True)
        dev.scroll_modifiers["horizontal"] = (ecodes.KEY_LEFTSHIFT,)
        with patch.object(wheel_keys.time, "sleep"):
            dev.scroll(0, .1)
            dev.pinch(1)
        dev.close()
        self.assertEqual([event for event in dev.writes if event[0] == "kbd"],
                         [("kbd", ecodes.KEY_LEFTSHIFT, 1),
                          ("kbd", ecodes.KEY_LEFTSHIFT, 0),
                          ("kbd", ecodes.KEY_LEFTCTRL, 1),
                          ("kbd", ecodes.KEY_LEFTCTRL, 0)])


class PinchHoldsControl(unittest.TestCase):
    """A Wayland client learns the modifier state asynchronously, so Ctrl must
    be latched before the wheel arrives and stay down for the whole gesture."""

    def test_one_press_per_episode_and_release_on_reset(self):
        dev = fake_wheel(True)
        dev.pinch(1)
        dev.pinch(1)
        dev.pinch(-1)
        presses = [v for _t, c, v in dev.writes
                   if c == ecodes.KEY_LEFTCTRL and v == 1]
        releases = [v for _t, c, v in dev.writes
                    if c == ecodes.KEY_LEFTCTRL and v == 0]
        self.assertEqual(len(presses), 1)
        self.assertEqual(releases, [])
        self.assertTrue(dev.zoom_held)
        dev.reset()
        self.assertFalse(dev.zoom_held)
        self.assertEqual(len([v for _t, c, v in dev.writes
                              if c == ecodes.KEY_LEFTCTRL and v == 0]), 1)

    def test_wheel_event_carries_a_full_detent(self):
        dev = fake_wheel(True)
        dev.pinch(1)
        codes = [c for _t, c, _v in dev.writes if c in
                 (ecodes.REL_WHEEL, ecodes.REL_WHEEL_HI_RES)]
        self.assertEqual(codes, [ecodes.REL_WHEEL, ecodes.REL_WHEEL_HI_RES])
        values = [v for _t, c, v in dev.writes
                  if c == ecodes.REL_WHEEL_HI_RES]
        self.assertEqual(values, [wheel_keys.WHEEL_UNITS_PER_DETENT])

    def test_stale_episode_does_not_leave_control_stuck(self):
        dev = fake_wheel(True)
        dev.pinch(1)
        dev._last_pinch = 0.0          # pretend a long gap
        dev.pinch(1)
        self.assertTrue(dev.zoom_held)
        dev.close()
        self.assertFalse(dev.zoom_held)


class StubNode:
    """Minimal stand-in for evdev.InputDevice: enough for capability probing."""

    def __init__(self, name, keys=(), mt=True):
        self.name = name
        self._keys = list(keys)
        self._mt = mt

    def capabilities(self):
        return {ecodes.EV_KEY: self._keys}

    def absinfo(self, axis):
        if not self._mt:
            raise OSError(22, "Invalid argument")   # what the kernel answers
        return AbsInfo(0, 0, 3209, 0, 0, 160)

    def close(self):
        pass


FINGERS = (ecodes.BTN_TOOL_FINGER, ecodes.BTN_TOOL_DOUBLETAP,
           ecodes.BTN_TOOL_TRIPLETAP)


class PadDetection(unittest.TestCase):
    """Detection must not need a config edit on a pad that is not the ELAN one
    this project started on — but it must still skip touchscreens, keyboards
    and the virtual nodes the app itself creates."""

    def test_pads_are_recognised_by_capability_not_by_vendor(self):
        for name in ("ACME Generic Device",                     # no brand hint
                     "DLL0755:01 06CB:76AF Touchpad",
                     "SynPS/2 Synaptics TouchPad",
                     "Apple Internal Keyboard / Trackpad"):
            node = StubNode(name, keys=FINGERS)
            with self.subTest(name=name):
                self.assertTrue(detect._looks_like_pad(node))

    def test_non_pads_are_rejected(self):
        cases = {
            "touchscreen": StubNode("ELAN Touchscreen", keys=FINGERS),
            "keyboard": StubNode("AT Translated Set 2 keyboard"),
            "own virtual node": StubNode("PoorMans-Tablet-Virtual",
                                         keys=FINGERS),
            "no MT axes": StubNode("Elan Unknown", keys=FINGERS, mt=False),
            "MT without finger tools": StubNode("Elan Weird", keys=()),
        }
        for label, node in cases.items():
            with self.subTest(case=label):
                self.assertFalse(detect._looks_like_pad(node))

    def test_explicit_pad_names_outrank_brand_hints(self):
        rank = detect._name_rank
        self.assertGreater(rank(StubNode("Some Vendor Touchpad")),
                           rank(StubNode("ELAN SMBus")))
        self.assertGreater(rank(StubNode("ELAN SMBus")),
                           rank(StubNode("ACME Generic Device")))

    def test_a_name_hint_reaches_nodes_without_finger_tools(self):
        """The fake pads in tests/ only write ABS_MT_*; deviceName has to find
        them even though auto-detection would (correctly) skip them."""
        node = StubNode("elan touchpad fake", keys=())
        self.assertTrue(detect._has_mt(node))
        self.assertFalse(detect._looks_like_pad(node))


class NaturalScrollFollowsTheSystem(unittest.TestCase):
    """The wheel direction must be what the desktop was set to, for the pad in
    use. The first version took the last naturalscroll= line in kcminputrc,
    whichever device it belonged to."""

    def kde(self, text, wanted):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "kcminputrc").write_text(text)
            saved = os.environ.get("XDG_CONFIG_HOME")
            os.environ["XDG_CONFIG_HOME"] = d
            try:
                return wheel_keys._kde_natural_scroll(wanted)
            finally:
                if saved is None:
                    os.environ.pop("XDG_CONFIG_HOME", None)
                else:
                    os.environ["XDG_CONFIG_HOME"] = saved

    def test_each_device_gets_its_own_setting(self):
        text = ("[Libinput][1][1][PoorMans-Tablet-Virtual]\nNaturalScroll=true\n"
                "[Libinput][1267][228][Elan Touchpad]\nNaturalScroll=false\n"
                "[Libinput][1165][4129][ITE Tech Device(1)]\nNaturalScroll=true\n")
        self.assertIs(self.kde(text, "ELAN Touchpad"), False)
        self.assertIs(self.kde(text, "ite tech device(1)"), True)

    def test_our_own_virtual_device_never_decides(self):
        """KDE writes a section for the uinput node we create; it has no say."""
        text = ("[Libinput][1][1][PoorMans-Tablet-Virtual]\nNaturalScroll=true\n"
                "[Libinput][1739][32980][Synaptics Thing]\nNaturalScroll=false\n")
        self.assertIs(self.kde(text, "a pad not in the file"), False)

    def test_missing_file_leaves_the_question_open(self):
        """None means "this desktop did not answer", so the caller can try the
        next one instead of silently assuming a direction."""
        with tempfile.TemporaryDirectory() as d:
            saved = os.environ.get("XDG_CONFIG_HOME")
            os.environ["XDG_CONFIG_HOME"] = d
            try:
                self.assertIsNone(wheel_keys._kde_natural_scroll("pad"))
            finally:
                if saved is None:
                    os.environ.pop("XDG_CONFIG_HOME", None)
                else:
                    os.environ["XDG_CONFIG_HOME"] = saved


if __name__ == "__main__":
    unittest.main(verbosity=2)
