# poor-mans-tablet architecture

```
user (systemd --user)
│
├─ poor-mans-tablet run   (resident: poor-mans-tablet.service)
│   ├─ keyboard_watch_loop: reads the keyboards through evdev (no grab)
│   │     Ctrl+Alt+Shift+T = toggle · Ctrl+Alt+Shift+R = restart with a reset area
│   ├─ pad_gesture_watch_loop: while OFF, 2 fingers on a side + vertical sweep = on
│   ├─ D-Bus io.github.ywtoo.PoorMansTablet /Toggle /Status (for a system shortcut)
│   └─ toggle(): kills or starts `... serve` (through sg input until the group is active)
│
├─ poor-mans-tablet serve  (the child process while active; PID in RUN_DIR/tablet.pid)
│   ├─ finds the pad by capability (MT on X+Y + finger tools; skips touchscreens,
│   │     keyboards and its own virtual nodes); config deviceName is an override only
│   ├─ EVIOCGRAB on /dev/input/eventN of the pad (the physical touchpad freezes)
│   ├─ loop select([pad, keyboards...], 1 s) → on every SYN_REPORT decides by live fingers
│   │    0-2 fingers → Drawing.frame (+ Scroll.frame when exactly 2 and not inside an
│   │                 eraser episode) · ResizeMoveArea.frame · Undo.on_finger_count
│   │    3 fingers   → Drawing.on_three_fingers, Scroll.reset, Undo, PowerToggle
│   │                 (fires | pending → ResizeMoveArea.hold | otherwise frame)
│   │    4+ fingers  → turn off (emergency exit)
│   ├─ uinput pointer "PoorMans-Tablet-Virtual": ABS_X/Y (0..32767, resolution 160)
│   │     + BTN_LEFT/RIGHT/MIDDLE. Draw = move with BTN_LEFT held; momentary erase =
│   │     move with BTN_RIGHT. No BTN_TOOL_PEN/RUBBER/MOUSE, no ABS_PRESSURE/DISTANCE.
│   ├─ uinput wheel "PoorMans-Tablet-Scroll": REL_WHEEL/REL_HWHEEL (+_HI_RES, 120/detent)
│   ├─ uinput keyboard "PoorMans-Tablet-Keys": KEY_LEFTCTRL + KEY_Z (Ctrl+Z, Ctrl+wheel)
│   └─ writes RUN_DIR/calib.json ({mode, screen, live}) for the overlay
│
└─ calib_overlay.py  (child of serve, needs an X connection: X11 or XWayland)
    └─ GTK3 + GdkX11 + Xlib (shape extension) — undecorated window kept on top,
       click-through through an EMPTY input shape; polls calib.json → border of the
       active area, minimap and live dot; exits by itself when the state file has
       been gone for 0.6 s. The interactive "select" mode is still in
       the file, but nothing writes mode:"select", so today the area is only
       adjusted with the 3-finger gesture. AreaOverlay restarts it while it keeps
       dying and gives up after 3 exits, so a session without any X server just
       loses the guide.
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
copy of the signals (wobble cancels because the spread window is signed), while the scroll
output keeps the raw finger deltas, so the tuned scroll travel never shifts by accident.

## Modules

The code is modular: `devices/` is everything that talks to the kernel, `gestures/` is
everything that decides what a frame of fingers means, and the root of `tt/` is everything
that is a process.

- `tt/cli.py` — the commands: toggle, area reset, spawning the `serve` child
- `tt/service.py` — the resident service: keyboard hotkeys, the pad watcher while OFF,
  and the D-Bus interface
- `tt/tablet.py` — the `serve` loop: grab the pad and hand every finger frame to the
  gesture modules
- `tt/settings.py` — settings, paths, notify, pid/calib files, CapsLock, version marker
- `tt/geometry.py` — the mapped-area math that keeps the pad's physical aspect
- `tt/devices/detect.py` — finds the touchpad from its capabilities (with `deviceName` as
  an override), its axis ranges, screen size, session type
- `tt/devices/fingers.py` — protocol B parser (slot/tracking id/position) producing live
  finger frames (used by the serve loop and by the watcher)
- `tt/devices/pointer.py` — what moves on screen: the absolute-pointer uinput device;
  `draw_frame()` = move with the left button down, `cursor_frame()` = move alone or drag
  like a click
- `tt/devices/wheel_keys.py` — the wheel uinput (scroll + pinch zoom) and the keyboard
  uinput (Ctrl+Z), plus reading the system scroll direction
- `tt/gestures/draw.py` — tap/stroke/buttons/eraser mode (1–2 fingers)
- `tt/gestures/scroll.py` — 2-finger scroll **and** pinch zoom
- `tt/gestures/resize_area.py` — resize/move the area: corner anchor + 2 movers
- `tt/gestures/undo.py` — quick 3-finger tap = Ctrl+Z
- `tt/gestures/power_toggle.py` — side band + vertical sweep = on/off
- `tt/ui/overlay.py` — the overlay process (spawn, restart policy)

## Layout

```
src/poor-mans-tablet              thin launcher (finds the tt/ package, calls tt.cli.main)
src/calib_overlay.py              GTK3/X11 overlay (the blue area guide)
src/tt/                           the package above
tests/test_gestures_scroll.py     2-finger scroll and pinch zoom
tests/test_gestures_draw.py       1-2 finger decisions: point / click / draw / erase
tests/test_gestures_three_finger.py  area resize+move, undo tap, power toggle
tests/test_devices_and_overlay.py mapping, button sequence, MT parser, pad detection, guide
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
- **The only GUI** is the blue area guide: a GTK3/X11 click-through window
  (`src/calib_overlay.py`, using the SHAPE extension). It is an on-screen guide, not an
  app UI.
- **Everything else is system plumbing**: `systemd --user` (the resident service),
  `notify-send` (libnotify), `sg`/shadow-utils (the permission bridge until a new login),
  D-Bus/Gio (the `Toggle`/`Status` interface).

Why the pinch waits ~35 ms before the first wheel beat: a Wayland client gets modifier
state through `wl_keyboard.modifiers`, which is asynchronous. Sending Ctrl+wheel in the
same instant meant the app still saw a plain scroll — on the machine this was written on,
in a browser/PDF viewer, that is zero zoom. Note that the **daemon** presses Ctrl: the
user's hands never leave the pad. Ctrl stays latched for the whole gesture and is released
in `reset()`/`close()`.

Requirements: `python3-evdev`, `python3-xlib` (screen resolution), PyGObject + GTK3 (the
`Gtk-3.0`/`GdkX11-3.0` typelibs: service and overlay), `libnotify`/`notify-send`, `sg` from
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

`requirements.txt` has the pip equivalents.

Scroll direction: `_natural_scroll()` looks up `NaturalScroll` **in the section of the pad
in use** in `kcminputrc` (format `[Libinput][bustype][vendor][product]Name`), ignoring the
section KDE writes for our own virtual pointer; if KDE did not answer it falls back to
`gsettings` (GNOME/Cinnamon) and only then to natural. `WheelKeys` receives the chosen
pad name precisely for that lookup.
