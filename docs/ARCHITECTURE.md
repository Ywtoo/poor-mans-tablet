# poor-mans-tablet architecture

```
user (systemd --user)
│
├─ poor-mans-tablet run   (resident: poor-mans-tablet.service)
│   ├─ keyboard_watch_loop: reads the keyboards through evdev (no grab)
│   │     configurable keyboard chords = toggle / reset area
│   ├─ pad_gesture_watch_loop: while OFF, 2 fingers on a side + vertical sweep = on
│   ├─ D-Bus io.github.ywtoo.PoorMansTablet /Toggle /Status (for a system shortcut)
│   └─ toggle(): kills or starts `... serve` (through sg input until the group is active)
│
├─ poor-mans-tablet serve  (the child process while active; PID in RUN_DIR/tablet.pid)
│   ├─ finds the pad by capability (MT on X+Y + finger tools; skips touchscreens,
│   │     keyboards and its own virtual nodes); config deviceName is an override only
│   ├─ EVIOCGRAB on /dev/input/eventN of the pad (the physical touchpad freezes)
│   ├─ loop select([pad, keyboards...], 1 s) → TouchFrame → GestureCoordinator
│   │    drawing owner (key, CapsLock or double-tap hold) → keep tracking its ID
│   │       and ignore extra contacts during the stroke; the momentary drawing key
│   │       also drains remaining contacts after its owner lifts
│   │    0-2 fingers → ShortcutWheel.frame first (two contacts: a still corner anchor
│   │                 plus a centre finger; keys only) · Drawing.frame
│   │                 (+ Scroll.frame when exactly 2) ·
│   │                 ResizeMoveArea.frame · Undo.on_finger_count
│   │    3 fingers   → Drawing.on_three_fingers, Scroll.reset, Undo, PowerToggle
│   │                 (fires | pending → ResizeMoveArea.hold | otherwise frame)
│   │    4+ fingers  → turn off (emergency exit), unless a one-finger write lock owns input
│   ├─ uinput pointer "PoorMans-Tablet-Virtual": ABS_X/Y (0..32767, resolution 160)
│   │     + BTN_LEFT/RIGHT/MIDDLE. Draw = move with BTN_LEFT held; momentary erase =
│   │     move with BTN_RIGHT. No BTN_TOOL_PEN/RUBBER/MOUSE, no ABS_PRESSURE/DISTANCE.
│   ├─ uinput wheel "PoorMans-Tablet-Scroll": REL_WHEEL/REL_HWHEEL (+_HI_RES, 120/detent)
│   ├─ uinput keyboard "PoorMans-Tablet-Keys": configured shortcuts and wheel modifiers
│   └─ writes RUN_DIR/calib.json ({mode, screen, contacts, wheel}) for the overlay
│
└─ calib_overlay.py  (child of serve, needs an X connection: X11 or XWayland)
    └─ GTK3 + GdkX11 + Xlib (shape extension) — undecorated window kept on top,
       click-through through an EMPTY GTK input region and X11 input shape;
       polls calib.json → border of the
       active area, all live contact dots in the minimap and the shortcut wheel while it is open;
       exits by itself when the state file has
       been gone for 0.6 s. The area is adjusted with the 3-finger gesture;
       the overlay only displays it and never captures input.
       AreaOverlay restarts it after a crash and gives up after 3 exits,
       so a session without any X server just loses the guide.
```

Input chain: kernel evdev → libinput → KWin (Wayland) → any application, like a common
absolute pointer. There is no pressure: apps that only draw with a pen have to be
configured to draw with the pointer (Krita: draw with the arrow cursor; GIMP: paint on
click).

Why the device is an **absolute pointer** rather than a pen: with the `BTN_TOOL_*` tools
the daemon has to take the pen out of proximity when the finger lifts, and KWin only
repaints the cursor on a new position event — in practice the system cursor goes blank
between strokes. A pointer that never leaves proximity avoids that; what it gives up is
the tool-based eraser shortcuts. There was never pressure to lose either: the pad reports
fingers, not a stylus, so `ABS_PRESSURE` would be a number nobody types.

Gesture classification: pinch and scroll are the same two fingers, so there is no state
machine — every frame is re-decided from short decaying windows. Signed net spread
dominating → zoom; centroid movement dominating → scroll. The decision runs on a low-pass
copy of the signals (wobble cancels because the spread window is signed), while the raw
centroid movement drives the scroll output, so tuning the decision never changes the
travel. Fast-flick acceleration is capped to
reduce sudden jumps in the emitted wheel events.

## Modules

The code is modular: `devices/` is everything that talks to the kernel, `gestures/` is
everything that decides what a frame of fingers means, and the root of `tt/`
contains process entry points, configuration and desktop integration.

- `tt/cli.py` — the commands: toggle, area reset, spawning the `serve` child
- `tt/service.py` — the resident service: keyboard hotkeys, the pad watcher while OFF,
  and the D-Bus interface
- `tt/tablet.py` — `serve()` prepares, runs and closes a `TabletSession`;
  device setup, event reading and cleanup have separate methods
- `tt/settings.py` — configuration defaults, load/save and application paths
- `tt/runtime.py` — PID status, overlay state file and installed version
- `tt/desktop.py` — display environment and notifications
- `tt/geometry.py` — the mapped-area math that keeps the pad's physical aspect
- `tt/devices/detect.py` — finds the touchpad from its capabilities (with `deviceName` as
  an override), its axis ranges, screen size, session type
- `tt/devices/keyboard.py` — shared keyboard discovery, per-device held keys and CapsLock LED
- `tt/devices/shortcuts.py` — readable shortcut strings parsed into evdev key codes
- `tt/devices/events.py` — drain pending evdev events
- `tt/devices/fingers.py` — protocol B parser producing stable contact IDs and immutable
  `TouchFrame`s with positions, per-frame movement and contact begin/end state
- `tt/devices/pointer.py` — what moves on screen: the absolute-pointer uinput device;
  `draw_frame()` = move with the left button down, `cursor_frame()` = move alone or drag
  like a click
- `tt/devices/wheel_keys.py` — the wheel uinput (scroll + pinch zoom) and the keyboard
  uinput (Ctrl+Z), plus reading the system scroll direction
- `tt/gestures/router.py` — `GestureCoordinator`: contact ownership and priority between drawing, the wheel, scroll, undo, power and area gestures
- `tt/gestures/wheel.py` — `ShortcutWheel`: the corner-anchor radial menu; it presses configured keys and never scrolls. It has as many sectors as configured items (one per list entry), and every threshold is a fraction of the pad's abs ranges. The identification window owns no frame but silences zoom and scroll for that pair, because a selector drifting near the centre otherwise reads as a pinch; once opened, or once a pair is refused, the choice holds until every finger lifts
- `tt/gestures/draw.py` — pointer/drawing stroke triggers, contact ownership and buttons; the right button is the momentary eraser
- `tt/gestures/scroll.py` — 2-finger scroll **and** pinch zoom
- `tt/gestures/resize_area.py` — resize/move the area: corner anchor + 2 movers
- `tt/gestures/undo.py` — quick 3-finger tap = Ctrl+Z
- `tt/gestures/power_toggle.py` — side band + vertical sweep = on/off
- `tt/ui/bindings.py` — the settings vocabulary: default bindings, gesture rows and readable key names
- `tt/ui/overlay.py` — the overlay process (spawn, restart policy)
- `tt/ui/overlay_drawing.py` — drawing functions for the area border and minimap;
  no GTK window lifecycle or shared window state

## Layout

```
src/poor-mans-tablet              thin launcher (finds the tt/ package, calls tt.cli.main)
src/poor-mans-tablet-config       settings app launcher
src/config_app.py                 GTK3 settings window and gesture guide
src/calib_overlay.py              GTK3/X11 overlay (the mapped-area outline)
src/tt/                           the package above
tests/test_gesture_router.py      priority between competing gestures
tests/test_gesture_wheel.py       the corner-anchor shortcut wheel
tests/test_keyboard_monitor.py    keyboard discovery, modifiers and disconnection
tests/test_gestures_scroll.py     2-finger scroll and pinch zoom
tests/test_gestures_draw.py       1-2 finger decisions: point / click / draw
tests/test_gestures_three_finger.py  area resize+move, undo tap, power toggle
tests/test_devices_and_overlay.py mapping, button sequence, MT parser, pad detection, guide
tests/test_overlay_input.py       opt-in GTK/X11 click-through regression test
tests/test_tablet_session.py      click forwarding, emergency exit and device cleanup
tests/gesturepad.py               fake pad with a full scenario, for manual E2E
tests/fakepad.py                  fake pad with a repeated stroke, for manual E2E
requirements.txt                  Python dependencies
docs/                             these notes, the test inventory, operations
media/                            the demo clips (see media/README.md)
```

## Runtime pieces

- **The daemon side** is `python3` + `evdev` (reads the pad and the keyboards) +
  `uinput` (creates the three virtual devices) + a `select()` loop that dispatches finger
  frames to the gesture modules. No asyncio, no GUI toolkit on this side.
- **The overlay GUI** is a GTK3/X11 click-through window
  (`src/calib_overlay.py`, using the SHAPE extension). It is an on-screen guide, not an
  app UI. `poor-mans-tablet-config` opens the separate settings window and is also
  installed in the applications menu.
- **Everything else is system plumbing**: `systemd --user` (the resident service),
  `notify-send` (libnotify), `sg`/shadow-utils (the permission bridge until a new login),
  D-Bus/Gio (the `Toggle`/`Status` interface).

The guide's empty input region is registered with GTK using `cairo.Region()`
and its X11 shape is reapplied on `map-event`. Applying only a raw X11 shape
during `realize` is insufficient: GTK can overwrite it while mapping the
window, causing the full-screen guide to intercept mouse and touchpad clicks.
The opt-in test in [TESTING.md](TESTING.md) checks the actual mapped X11 region.

Why the pinch waits ~35 ms before the first wheel beat: a Wayland client gets modifier
state through `wl_keyboard.modifiers`, which is asynchronous. Sending Ctrl+wheel in the
same instant meant the app still saw a plain scroll — on the machine this was written on,
in a browser/PDF viewer, that is zero zoom. Note that the **daemon** presses Ctrl: the
user's hands never leave the pad. Ctrl stays latched for the whole gesture and is released
in `reset()`/`close()`.

Requirements: `python3-evdev`, `python3-xlib` (screen resolution), PyGObject + GTK3 (the
`Gtk-3.0`/`GdkX11-3.0` typelibs: service and overlay), pycairo (the guide's empty
input region), `libnotify`/`notify-send`, `sg` from
shadow-utils (`install.sh` resolves it through PATH instead of hardcoding the path), and
the `input` group + access to `/dev/uinput`. `root_setup.sh` does the root part once:
`modprobe uinput` + `/etc/modules-load.d/poor-mans-tablet.conf` (with the module unloaded
there is no virtual device at all, whatever else succeeded), `usermod -aG input` and the
`99-uinput-tablet.rules` udev rule. `install.sh` checks `evdev` and warns about the others;
none of it is packaged (no venv: it uses the system Python).

What breaks without each dependency:

- `python3-evdev` — **hard requirement**: reads the pad and creates the uinput devices.
  Without it nothing runs, and `install.sh` stops there instead of half-installing.
- `python3-xlib` — screen size. Without it the mapping falls back to a guessed 1920x1080
  and the cursor lands misaligned.
- PyGObject + GTK3 (the `Gtk-3.0`/`GdkX11-3.0` typelibs) — the resident `run` service
  (hotkey watcher + D-Bus interface) and the overlay. Without them the hotkey does nothing
  and there is no area guide; `toggle` from the command line still works.
- `libnotify` (`notify-send`) — otherwise you see no on/off message at all.
- pycairo (`cairo`) — the guide cannot start without it; the tablet process and
  resident hotkeys can still run.

`requirements.txt` has the pip equivalents.

Scroll direction: `_natural_scroll()` looks up `NaturalScroll` **in the section of the pad
in use** in `kcminputrc` (format `[Libinput][bustype][vendor][product]Name`), ignoring the
section KDE writes for our own virtual pointer; if KDE did not answer it falls back to
`gsettings` (GNOME/Cinnamon) and only then to natural. `WheelKeys` receives the chosen
pad name precisely for that lookup.
