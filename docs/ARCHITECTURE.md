# touchpad-tablet architecture

```
user (systemd --user)
│
├─ touchpad-tablet run   (resident: touchpad-tablet.service)
│   ├─ keyboard_watch_loop: reads the keyboards through evdev (no grab)
│   │     Ctrl+Alt+Shift+T = toggle · Ctrl+Alt+Shift+R = restart with a reset area
│   ├─ pad_gesture_watch_loop: while OFF, 2 fingers on a side + vertical sweep = on
│   ├─ D-Bus dev.gabriel.touchpadtablet /Toggle /Status (for a system shortcut)
│   └─ toggle(): kills or starts `... serve` (through sg input until the group is active)
│
├─ touchpad-tablet serve  (the child process while active; PID in RUN_DIR/tablet.pid)
│   ├─ finds the pad by capability (MT on X+Y + finger tools; skips touchscreens,
│   │     keyboards and its own virtual nodes); config deviceName is an override only
│   ├─ EVIOCGRAB on /dev/input/eventN of the pad (the physical touchpad freezes)
│   ├─ loop select([pad, keyboards...], 1 s) → on every SYN_REPORT decides by live fingers
│   │    0-2 fingers → Drawing.frame (+ Scroll.frame when exactly 2 and not inside an
│   │                 eraser episode) · ResizeMoveArea.frame · Undo.on_finger_count
│   │    3 fingers   → Drawing.on_three_fingers, Scroll.reset, Undo, PowerToggle
│   │                 (fires | pending → ResizeMoveArea.hold | otherwise frame)
│   │    4+ fingers  → turn off (emergency exit)
│   ├─ uinput pointer "Touchpad-Tablet-Virtual": ABS_X/Y (0..32767, resolution 160)
│   │     + BTN_LEFT/RIGHT/MIDDLE. Draw = move with BTN_LEFT held; momentary erase =
│   │     move with BTN_RIGHT. No BTN_TOOL_PEN/RUBBER/MOUSE, no ABS_PRESSURE/DISTANCE.
│   ├─ uinput wheel "Touchpad-Tablet-Scroll": REL_WHEEL/REL_HWHEEL (+_HI_RES, 120/detent)
│   ├─ uinput keyboard "Touchpad-Tablet-Keys": KEY_LEFTCTRL + KEY_Z (Ctrl+Z, Ctrl+wheel)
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

Why it is **not** a pen device any more: with the `BTN_TOOL_*` tools the daemon has to
take the pen out of proximity when the finger lifts, and KWin only repaints the cursor on
a new position event — in practice the system cursor went blank between strokes. An
absolute pointer that never leaves proximity fixes that; the price is losing pressure and
the tool-based eraser shortcuts.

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
`modprobe uinput` + `/etc/modules-load.d/touchpad-tablet.conf` (with the module unloaded
there is no virtual device at all, whatever else succeeded), `usermod -aG input` and the
`99-uinput-tablet.rules` udev rule. `install.sh` checks `evdev` and warns about the others;
none of it is packaged (no venv: it uses the system Python).

Scroll direction: `_natural_scroll()` looks up `NaturalScroll` **in the section of the pad
in use** in `kcminputrc` (format `[Libinput][bustype][vendor][product]Name`), ignoring the
section KDE writes for our own virtual pointer; if KDE did not answer it falls back to
`gsettings` (GNOME/Cinnamon) and only then to natural. `SyntheticInput` receives the chosen
pad name precisely for that lookup.
