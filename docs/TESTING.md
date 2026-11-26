# Tests

```
python3 -m unittest discover -s tests -t tests -v
```

Plain `unittest`, no pytest, no hardware and no `/dev/uinput`: every gesture
module is covered by decisions, not by screenshots. (The current count is in
[CHANGELOG.md](../CHANGELOG.md), because a number like that ages with every
commit.)

- `tests/test_keyboard_monitor.py` — physical keyboard filtering, per-event modifier state,
  multiple keyboards, unplug/reconnect and cleanup.
- `tests/test_gesture_router.py` — the wheel vs scroll, undo/power vs area
  adjustment, forwarding Shift and emergency exit.
- `tests/test_gesture_wheel.py` — the corner-anchor wheel: one finger alone never
  opens it, a still corner anchor plus a centre finger does, the sector under the
  selector is the slot fired on lift, the middle or lifting the anchor first
  cancels, a moving anchor hands the frame back to scroll, and empty slots send
  nothing.
- `tests/test_tablet_session.py` — click press/release through the real session
  loop, four-finger exit, unplugged pad and cleanup after preparation fails.
- `tests/test_gestures_scroll.py` — pinch vs scroll classification across
  realistic stroke shapes, the wheel event signs (including `REL_HWHEEL`, which
  counts the opposite way in the kernel ABI), the Ctrl latch order, touchpad
  detection on stub devices, where the scroll direction comes from.
- `tests/test_gestures_draw.py` — a bare touch or a bare button press must stay
  pointing/clicking, the double-tap-and-hold window, Shift and CapsLock as the
  drawing triggers, and the momentary right-button eraser.
- `tests/test_gestures_three_finger.py` — the corner anchor gate (no anchor, no
  resize), movers spreading = bigger area with the pad aspect intact, movers
  sliding = panned area, a wandering anchor that must not drag anything, the
  minimum-size floor, re-baselining after a tracking-id swap, one commit per
  gesture; the undo tap (quick fires, held or swept does not); the power toggle
  (fires / undecided / rejected when the two side fingers are on opposite edges).
- `tests/test_devices_and_overlay.py` — pad → screen mapping, clamping, axis
  invert, the button edges and per-frame position events the pointer emits,
  protocol B slot handling, the area-fitting math, the overlay process spawning
  on X11 as well as Wayland with a bounded restart policy, and when the
  `sg input` permission bridge is needed.

Known limits are written as tests (`test_documented_limitation_*`), so a
documented weakness is also an executed one.

The click-through behavior also has an opt-in integration test on an X11 session
or a Wayland session with XWayland available:

```
python3 tests/test_overlay_input.py --x11
```

It briefly opens the real guide without grabbing the pad and queries its X11
input region after GTK maps it. The region must remain empty; a full-screen
region would block clicks to the applications underneath. Regular test discovery
skips this check, since it requires a graphical session.

Drawing and scrolling inside actual applications still need manual checks on a
real compositor, with the fake pads — they create their
own uinput device (so they need the same `/dev/uinput` access as the app) and
leave the physical touchpad alone:

```
python3 tests/fakepad.py 60      # one repeated two-finger stroke, for 60 s
python3 tests/gesturepad.py 90   # scripted scenario: aim, draw, pinch, pan, exit
```
