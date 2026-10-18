# touchpad-tablet

Turn your Linux laptop's touchpad into a **drawing tablet**: one hotkey, and the
pad maps a rectangle of the screen with **absolute positioning**, presented to
the system as a pointer with mouse buttons. Draw, erase, scroll, pinch-zoom and
undo without lifting your hands from the pad.

Portuguese version: [README.pt-BR.md](README.pt-BR.md) · architecture notes:
[docs/ARQUITETURA.md](docs/ARQUITETURA.md) (PT)

It is a userspace daemon — no kernel module, no compositor patch, no fork of
libinput. Your existing `deviceName`/`NaturalScroll` settings are respected.

## How to use

- `Ctrl+Alt+Shift+T` turns the tablet on/off (a resident daemon reads the
  keyboards through evdev; there is also D-Bus `dev.gabriel.touchpadtablet` →
  `Toggle` if you prefer a system shortcut).
- `Ctrl+Alt+Shift+R` resets the mapped area to full size.
- There is no "drag a rectangle to pick the area": the area comes from
  `~/.config/touchpad-tablet.json` and is adjusted **with the 3-finger gesture
  (anchor in a pad corner)** — size and position, with the pad's physical aspect
  ratio locked.
- While the tablet is ON the physical touchpad stops responding: the daemon
  holds it exclusively (`EVIOCGRAB`) so libinput cannot fight the gestures.
- The blue area overlay only appears on **Wayland**; on X11 it is skipped (you
  can still draw, just without the guide).

In tablet mode:

| Action | Effect |
|---|---|
| 1 finger sliding | **moves the mouse pointer** (the cursor never disappears, not even mid-stroke) |
| pad **left button** + finger | **normal click-drag** (move windows, select text) — it does NOT draw |
| **two quick taps**, holding the finger on the 2nd | draws while the finger stays down |
| holding **Shift** (like for a capital letter) | every tap draws while held; release, stop. **CapsLock on** does the same continuously |
| **1 finger still + the other tapping twice quickly** | toggles **ERASER MODE** (write ↔ erase, persistent; a notification tells you). While on, everything you draw erases |
| pad **right button** + finger | **momentary eraser**: drag with the right button = erase while the finger is down (apps that erase with the right button; Krita/GIMP in brush mode ignore it) |
| **2 fingers dragging together** | **scrolls the page** (same direction as the system 2-finger tap: finger down = page down; vertical and horizontal) |
| **2 fingers spreading/pinching** | **zoom** (sends Ctrl+wheel to the focused app — browser, PDF viewer, Krita) |
| 3 fingers: **1 parked in one of the 4 pad corners + the other 2 spreading/pinching** | resizes the mapped area (the corner finger only enables the gesture; the two movers decide) |
| 3 fingers: **corner anchor + the other 2 sliding together** | moves the mapped area |
| **quick 3-finger tap** | **undo** (sends Ctrl+Z to the focused app) |
| **2 fingers on one side (left or right) + a 3rd sweeping down/up** | turns the tablet on/off (works while it is OFF too; the two side fingers may wobble) |
| 4 fingers | turn off (emergency exit) |

## Compatibility & requirements

Tested on **KDE Plasma 6 / Wayland**, single monitor, ELAN I2C touchpad
(`Elan Touchpad`), Nobara/Fedora. What that means for other setups:

- **Touchpad**: any Protocol B multitouch pad that reports finger tools is found
  automatically — no config edit needed. Touchscreens, keyboards and the app's
  own virtual nodes are skipped. If detection ever picks the wrong node, set
  `deviceName` to a substring of its name (the daemon log lists what was seen).
- **Drawing apps**: it is a plain pointer, so anything that accepts mouse
  drawing accepts it. No pressure/distance is sent, so pressure curves in
  Krita/Inkscape need "pen" settings to be ignored or a mouse-sized brush.
- **Desktop**: the hotkey daemon, gestures and scrolling are DE-independent.
  The blue overlay needs X11 + GTK3, so on Wayland-only sessions it appears via
  XWayland, and on pure X11 you simply get no overlay.
- **Scroll direction** comes from your system setting: KDE's per-device
  `NaturalScroll` in `kcminputrc`, otherwise GNOME/GSettings
  (`org.gnome.desktop.peripherals.touchpad natural-scroll`), otherwise natural.
- **One screen at a time**: the area is a fraction of the compositor rectangle;
  multi-monitor is not supported.
- Packages: `python3-evdev` (hard requirement — reads the pad and creates the
  uinput devices), `python3-xlib` (screen size; without it the mapping falls
  back to a guessed 1920x1080 and the cursor lands misaligned), PyGObject + GTK3
  (the `Gtk-3.0`/`GdkX11-3.0` typelibs: needed by the resident `run` service and
  the overlay), `libnotify` (`notify-send`, otherwise you see no on/off
  messages). `requirements.txt` has the pip equivalents.

## Install

```
# Fedora / Nobara
sudo dnf install python3-evdev python3-xlib python3-gobject gtk3 libnotify
# Debian / Ubuntu
sudo apt install python3-evdev python3-xlib python3-gi gir1.2-gtk-3.0 libnotify-bin
# Arch
sudo pacman -S python-evdev python-xlib python-gobject gtk3 libnotify

pkexec ./root_setup.sh      # once: uinput module + input group + /dev/uinput
./install.sh                # package in ~/.local/lib, shim in ~/.local/bin, user service
```

`root_setup.sh` loads and persists the `uinput` module, adds you to the `input`
group and opens `/dev/uinput`. The group only takes effect after a new login —
until then `install.sh` wires the service through `sg input` so it works
immediately. `install.sh` warns about whichever dependency is missing instead of
half-installing.

Then: `touchpad-tablet toggle`, or `Ctrl+Alt+Shift+T` once the user service is
running (`systemctl --user status touchpad-tablet`).

To remove it: `./uninstall.sh` (`--purge` also deletes the config). It leaves
the root side alone on purpose and prints how to undo it.

## How it works (gestures + modules)

The kernel MT protocol (protocol B) reports each finger in its own slot
(`ABS_MT_SLOT` + `TRACKING_ID` + `POSITION_X/Y`). libinput only knows
scroll/tap/etc. — its gesture set is fixed in code and you cannot add custom
gestures from the outside — so the daemon reads the **raw events** and computes
everything itself: scroll = movement of the 2-finger centroid; resize/move area
= with 3 fingers, the one parked inside a corner zone acts as an anchor (it only
enables the gesture) and the **two moving fingers** decide everything: their
distance scales the area, their midpoint slides it. On/off = a per-frame check,
no state machine: with 3 fingers down, if 2 are in the side band (35% next to
the left or right edge, they may wobble) and the third swept ≥35% of the height
from where it landed (within 2.5 s), it fires.

Output is three virtual uinput devices:

- **`Touchpad-Tablet-Virtual`** — the absolute pointer: `ABS_X/Y` (range 0..32767,
  `resolution=160`) + `BTN_LEFT/BTN_RIGHT/BTN_MIDDLE`. Drawing is moving with
  `BTN_LEFT` held; momentary erasing is moving with `BTN_RIGHT` held. It does
  **not** use the pen tools (`BTN_TOOL_PEN/RUBBER/MOUSE`, `ABS_PRESSURE/DISTANCE`)
  any more: leaving and re-entering proximity with those tools is what made KWin
  blank the visible cursor mid-stroke.
- **`Touchpad-Tablet-Scroll`** — only `REL_WHEEL`/`REL_HWHEEL` (+`_HI_RES`,
  120 units per detent) for scrolling and for the pinch.
- **`Touchpad-Tablet-Keys`** — a keyboard that presses Ctrl+Z for the undo tap
  and holds **Ctrl** for the pinch.

Everything is a virtual device: nothing is injected into another process.

The pinch keeps Ctrl latched for the whole gesture and waits ~35 ms before the
first wheel beat, because a Wayland client receives modifier state through an
asynchronous `wl_keyboard.modifiers` event — without that beat the wheel is read
as a plain scroll and browser PDF viewers do not zoom.

Pinch and scroll are the same two fingers, so the classifier re-decides every
frame from short decaying windows: signed net spread dominating → zoom, centroid
movement dominating → scroll. The decision uses a low-pass copy of the signals
(wobble cancels out because the spread window is signed); the scroll output keeps
the raw finger deltas, so the tuned scroll travel never shifts by accident.

The code is modular (package `tt`), each part independent:

- `tt/config.py` — settings, paths, notify, pid/calib files, CapsLock
- `tt/device_detection.py` — finds the touchpad from its capabilities (with
  `deviceName` as an override), its axis ranges, screen size, Wayland check, and
  the mapped-area math that keeps the pad's physical aspect ratio
- `tt/multitouch.py` — protocol B parser (slot/tracking id/position) producing
  live finger frames (used by the serve loop and by the watcher)
- `tt/virtual_tablet.py` — what moves on screen: the absolute-pointer uinput
  device; `draw_frame()` = move with the left button down, `cursor_frame()` =
  move alone or drag like a click
- `tt/synthetic_input.py` — the wheel synthesizer (scroll + pinch zoom) and the
  keyboard (Ctrl+Z), plus reading the system scroll direction
- `tt/gesture_draw.py` — tap/stroke/buttons/eraser mode (1–2 fingers)
- `tt/gesture_scroll.py` — 2-finger scroll **and** pinch zoom
- `tt/gesture_resize_move_area.py` — resize/move the area: corner anchor + 2 movers
- `tt/gesture_undo.py` — quick 3-finger tap = Ctrl+Z
- `tt/gesture_power_toggle.py` — side band + vertical sweep = on/off
- `tt/tablet_daemon.py` — power on/off, service, CLI, gesture dispatch loop

## Tests

```
python3 -m unittest discover -s tests -t tests -v
```

Plain `unittest` (no pytest, no hardware, no `/dev/uinput`): pinch vs scroll
classification across realistic stroke shapes, the wheel event signs (including
`REL_HWHEEL`, which counts the opposite way in the kernel ABI), the Ctrl latch
that makes browser PDF viewers zoom, touchpad detection on stub devices and
where the scroll direction comes from. Known limits are written as tests
(`test_documented_limitation_*`). `tests/fakepad.py` and `tests/gesturepad.py`
remain for manual end-to-end runs against the real compositor — what KWin does
with the events is not testable here.

## CLI

```
touchpad-tablet toggle       # on/off (or the shortcut)
touchpad-tablet status
touchpad-tablet calibrate    # turns off and restores the area to full size (then adjust with 3 fingers)
touchpad-tablet reselect     # same, but turns the tablet back on
```

There is no "select the area by dragging" any more — the area is only adjusted
with the 3-finger gesture (the overlay's interactive phase is still in
`calib_overlay.py`, but nothing writes `mode: "select"`).

## Scripts

- `install.sh` — installs/updates the files and the `touchpad-tablet.service` user service
- `update.sh` — `git pull` (if there is a remote) + `install.sh`
- `uninstall.sh` — removes the service and the binaries (`--purge` also the config)
- `root_setup.sh` — the root part, run once

## Layout

```
src/touchpad-tablet          thin launcher (finds the tt/ package, calls
                             tt.tablet_daemon.main)
src/tt/*.py                  modules (list above)
src/calib_overlay.py         GTK3/X11 overlay (shows the active area; Wayland only)
tests/test_gesture_scroll.py real tests (no hardware)
tests/gesturepad.py          fake pad with a full scenario, for manual E2E
tests/fakepad.py             fake pad with a repeated stroke, for manual E2E
requirements.txt             Python dependencies
docs/ARQUITETURA.md          architecture notes (Portuguese)
```

Installed as: `~/.local/lib/touchpad-tablet/{tt/, calib_overlay.py}` +
shim `~/.local/bin/touchpad-tablet`.

## Notes

- Without a new login, the daemon uses `sg input` as the permission bridge.
- Held Shift is read by the serve loop itself (keyboards opened in read-only
  mode); CapsLock comes from `/sys/class/leds/input*::capslock/brightness`.
- Daemon logs: `$XDG_RUNTIME_DIR/touchpad-tablet/daemon.log` (and
  `overlay.log`). `TT_DEBUG=1` turns on the raw event dump.
- `install.sh` **copies** `src/tt` into `~/.local/lib` — editing the repo without
  running `install.sh` again changes nothing in the app that is running.
- The mapped area is saved in the config (`screen`), so it survives a reboot and
  you can edit it by hand.

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Gabriel Nascimento.
