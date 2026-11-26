# 🚀 poor-mans-tablet

Turn a Linux laptop **touchpad** into a **drawing tablet**: absolute pointer
positioning over a rectangle of the screen, with two-finger scroll, pinch zoom,
hand-drawn strokes and undo — on **Wayland or X11**, without buying a tablet.

<p align="center">
  <a href="https://github.com/Ywtoo/poor-mans-tablet/releases"><img src="https://img.shields.io/github/v/release/Ywtoo/poor-mans-tablet?style=for-the-badge" alt="Release"></a>
  <img src="https://img.shields.io/badge/status-beta-orange?style=for-the-badge" alt="Status: beta">
  <img src="https://img.shields.io/github/license/Ywtoo/poor-mans-tablet?style=for-the-badge" alt="License">
  <img src="https://img.shields.io/badge/python-3-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3">
  <img src="https://img.shields.io/badge/platform-Linux%20(Wayland%20%2B%20X11)-blue?style=for-the-badge" alt="Linux">
</p>

<p align="center">🇧🇷 Ler em Português → <a href="README.pt-BR.md">README.pt-BR.md</a></p>

## See it in action

Draw in PhotoCraft using the touchpad. The app result and the hand gesture are
shown side by side.

<table><tr><th>PhotoCraft screen</th><th>Touchpad gesture</th></tr><tr>
<td><img src="media/demos/screen-draw.gif" width="360" alt="A stroke drawn in PhotoCraft"></td>
<td><img src="media/demos/gesture-draw.gif" width="360" alt="Hand drawing with the touchpad"></td>
</tr></table>

## Why this exists

I studied on my laptop and wanted to take notes by hand, but a mouse is terrible
for that. Looking at the touchpad, I went hunting for the raw absolute position
of the finger. On Windows I did not manage to get it without writing a driver; on
Linux the kernel already exposes it through evdev. So I moved to Linux and built
this — a poor man's Wacom out of the touchpad that is already under your hands.

**Beta.** The gestures are all implemented and this is my daily driver, but it
has only ever run on one machine: what it needs now is testers with other
touchpads and other desktops.

*Not affiliated with or endorsed by Wacom. Wacom is a trademark of Wacom Co.,
Ltd. — the name is about the idea, not the brand.*

## The gestures

One hotkey switches the pad between normal touchpad and tablet. In tablet mode:

| Preview | Gesture | Action / shortcut |
|---|---|---|
| <img src="docs/assets/gestures/animated/draw.gif" width="84" height="48" alt="A finger drawing a freehand stroke"> | **1 finger** + drawing key, **CapsLock ON**, or **two taps** (hold the second) | Draw; the key is configurable. The left pad button remains a normal click-drag. |
| <img src="docs/assets/gestures/animated/scroll-vertical.gif" width="84" height="48" alt="Two fingers sliding up and down"> | **2 fingers sliding vertically** | Vertical scroll. The gesture simulates the chosen key automatically; sensitivity has its own slider. |
| <img src="docs/assets/gestures/animated/scroll-horizontal.gif" width="84" height="48" alt="Two fingers sliding sideways"> | **2 fingers sliding horizontally** | Horizontal scroll. The gesture simulates the chosen key automatically; sensitivity has its own slider. |
| <img src="docs/assets/gestures/animated/zoom.gif" width="84" height="48" alt="Two fingers pinching and spreading"> | **2 fingers spreading / pinching** | Zoom; configurable modifier + wheel. |
| <img src="docs/assets/gestures/animated/undo.gif" width="84" height="48" alt="A quick three-finger tap"> | **Quick 3-finger tap** | Undo; Ctrl+Z by default. |
| <img src="docs/assets/gestures/animated/wheel.gif" width="84" height="48" alt="One finger anchored at a corner while a second finger moves over the wheel sectors"> | **1 finger still in a touchpad corner + a second finger in the centre** | Shortcut wheel: slide the centre finger to a sector and lift it to send that slot's key. Lifting the corner finger first cancels. Keys only — the wheel never scrolls. Add as many items as you like in the settings: the sectors divide the ring by themselves. |
| <img src="docs/assets/gestures/animated/resize.gif" width="84" height="48" alt="An anchored finger at the touchpad corner while two fingers spread"> | **1 finger held at a touchpad corner + 2 spreading** | Resize the mapped area. |
| <img src="docs/assets/gestures/animated/move.gif" width="84" height="48" alt="An anchored finger at the touchpad corner while two fingers slide"> | **1 finger held at a touchpad corner + 2 sliding together** | Move the mapped area. |
| <img src="docs/assets/gestures/animated/power.gif" width="84" height="48" alt="Two fingers stay on either side while a third sweeps vertically"> | **2 fingers fixed on the same side + a third sweeping vertically** | Toggle on/off, including while OFF; Ctrl+Alt+Shift+T by default. |
| <img src="docs/assets/gestures/animated/exit.gif" width="84" height="48" alt="Four fingers touching together"> | **4 fingers touching together** | Emergency stop: end the tablet session. |
| <img src="docs/assets/gestures/animated/reset.gif" width="84" height="48" alt="Reset the mapped area to the full screen"> | **Reset button or keyboard shortcut** | Restore the full-screen area; Ctrl+Alt+Shift+R by default. |

## Install

Download the latest `poor-mans-tablet-<version>.tar.gz` from the
[releases page](https://github.com/Ywtoo/poor-mans-tablet/releases), extract it,
and run:

```sh
tar -xzf poor-mans-tablet-*.tar.gz
cd poor-mans-tablet-*
./scripts/setup.sh
```

Or install from a checkout:

```sh
git clone https://github.com/Ywtoo/poor-mans-tablet.git
cd poor-mans-tablet
make setup
```

The setup script asks for your password only if it needs to configure `uinput`
and the `input` group. It checks dependencies and offers to install missing
packages; on Wayland, it also offers XWayland if needed. Then open
`poor-mans-tablet-config`; `Ctrl+Alt+Shift+T` toggles the tablet. See
[docs/USAGE.md](docs/USAGE.md) for dependency alternatives and detailed settings.

## Settings and demos

<p align="center"><img src="media/config.png" width="720" alt="Settings window in dark mode"></p>

Each example pairs a PhotoCraft screen recording with the hand gesture on the
touchpad. The hand videos keep their original framing; the screen recording
shows the result of the gesture.

### Moving and resizing the mapped area

The three-finger gesture moves and resizes the mapped area.

<table><tr><th>PhotoCraft screen</th><th>Touchpad gesture</th></tr><tr>
<td><img src="media/demos/screen-area.gif" width="360" alt="The mapped area being resized"></td>
<td><img src="media/demos/gesture-area.gif" width="360" alt="Hand moving and resizing the mapped area on the touchpad"></td>
</tr></table>

### Turning the tablet on and off

The gesture switches between tablet mode and the normal touchpad.

<table><tr><th>PhotoCraft screen</th><th>Touchpad gesture</th></tr><tr>
<td><img src="media/demos/screen-power.gif" width="360" alt="Tablet mode switching on and off"></td>
<td><img src="media/demos/gesture-power.gif" width="360" alt="The on and off gesture on the touchpad"></td>
</tr></table>

### Scrolling and zooming

Two fingers control navigation and zoom in the app.

<table><tr><th>PhotoCraft screen</th><th>Touchpad gesture</th></tr><tr>
<td><img src="media/demos/screen-navigation.gif" width="360" alt="The drawing being zoomed and navigated in PhotoCraft"></td>
<td><img src="media/demos/gesture-navigation.gif" width="360" alt="Two-finger navigation gesture on the touchpad"></td>
</tr></table>

### Shortcut wheel

Hold one finger at a corner, choose a tool with the other, then lift to send
the configured shortcut.

<table><tr><th>PhotoCraft screen</th><th>Touchpad gesture</th></tr><tr>
<td><img src="media/demos/screen-wheel.gif" width="360" alt="Shortcut wheel open in PhotoCraft"></td>
<td><img src="media/demos/gesture-wheel.gif" width="360" alt="Hand selecting a wheel sector on the touchpad"></td>
</tr></table>

For palm handling, button behaviour, gesture details, settings and service
permissions, see the [usage guide](docs/USAGE.md).

## How it works

The kernel reports the raw position of each finger (evdev, protocol B), and
libinput cannot be extended with new gestures from the outside — so the daemon
reads the pad directly and drives three virtual uinput devices: an absolute
pointer, a wheel for scroll and zoom, and a keyboard that supplies Ctrl. Pure
userspace: no kernel module, no compositor patch, no libinput fork.

How each gesture is decided, the pinch's Ctrl timing, the process model, the
modules: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Use

```
poor-mans-tablet toggle       # on/off (or the shortcut)
poor-mans-tablet reselect     # resets the area and turns the tablet back on
poor-mans-tablet version      # the version of the installed code
poor-mans-tablet update       # fetch and install the newest release
poor-mans-tablet update --check   # only ask whether a release is newer
```

An installed release can update from the command line or the **About** tab. For
a source checkout, use `./scripts/update.sh`. Configuration, logs and removal
instructions are in the [usage guide](docs/USAGE.md).

The resident service, the D-Bus interface (`Toggle`/`Status`), the permission
bridge and the restart rules: [docs/OPERATIONS.md](docs/OPERATIONS.md).

## Limits and compatibility

Tested on exactly one machine: **KDE Plasma 6 on Wayland**, single monitor, ELAN
I2C touchpad, Nobara/Fedora.

**Not hardware- or desktop-bound by design:**

- Any Protocol B multitouch pad that reports finger tools is auto-detected; if
  detection ever picks the wrong node, `deviceName` takes a substring of the name.
  Touchscreens, keyboards and this app's own virtual nodes are skipped.
- Any drawing app, because the device is a plain pointer — anything that accepts
  mouse drawing accepts it.
- The hotkeys, the gestures and the wheel are desktop-independent: they talk to
  the kernel, not to a compositor. Scroll direction comes from your own setting
  (KDE's per-device `NaturalScroll`, else GNOME/GSettings, else natural).

**Never tried, so treat as unverified:** multi-monitor (the area is a fraction of
one screen rectangle and a second monitor is not addressed by the code at all),
other compositors and window managers, the overlay's always-on-top behaviour
outside KDE, and any second physical touchpad.

**Limits of the mechanism itself:**

- **No pressure.** A touchpad senses fingers, so there is no pressure to send:
  apps that only draw with a pen must be set to draw with the pointer (Krita:
  draw with the arrow cursor; GIMP: paint on click).
- **Zoom sends the configured modifier + wheel** (Alt by default); match that
  binding to the focused app in settings.
- **The overlay needs an X server connection.** Linux desktop sessions normally
  use X11 or Wayland; a headless setup may use neither. In Wayland, this guide
  relies on XWayland, an X11 compatibility server that the compositor usually
  starts. XWayland is not a separate session and may be absent or disabled.
  Without an X connection there is no area guide; the tablet itself keeps working.

## Suggestions and bug reports

Found a bug, want a new feature, or have a change you think is necessary? Open an
[issue on GitHub](https://github.com/Ywtoo/poor-mans-tablet/issues). Include your
Linux distribution, desktop and session (X11 or Wayland), touchpad model, steps
to reproduce the problem, and what you expected to happen.

## Security

The one-time setup changes input-device permissions. The app processes input
locally and sends configured shortcuts to the focused app; it uses no network or
telemetry. See [docs/USAGE.md](docs/USAGE.md) for the permission and device-access
details.

## Testing

```
python3 -m unittest discover -s tests -t tests -v
```

Plain `unittest`, no pytest, no hardware and no `/dev/uinput`: the gesture modules
are covered by decisions, not by screenshots, and known limits are written as
tests. The per-file inventory and the fake pads for the manual end-to-end pass are
in [docs/TESTING.md](docs/TESTING.md).

The overlay also has an opt-in graphical test on X11 or Wayland with XWayland:

```sh
python3 tests/test_overlay_input.py --x11
```

It checks that the mapped guide keeps an empty input region so clicks pass
through to the applications underneath.

## Reading

- [docs/LEITURA-DO-CODIGO.md](docs/LEITURA-DO-CODIGO.md) — code-reading guide in Portuguese
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — process model, modules, layout, requirements
- [docs/OPERATIONS.md](docs/OPERATIONS.md) — service, D-Bus, permissions, logs, update, uninstall
- [docs/USAGE.md](docs/USAGE.md) — detailed gestures, settings, dependencies and permissions
- [docs/MAINTAINING.md](docs/MAINTAINING.md) — packaging and publishing a release
- [docs/TESTING.md](docs/TESTING.md) — test inventory and manual tools
- [CHANGELOG.md](CHANGELOG.md) — what is in each release
- [media/README.md](media/README.md) — optional real-screen demo recordings

## Support

Want to help me maintain my projects, fix bugs and add new features? You can buy
me a snack:

<p><a href="https://ko-fi.com/ywtoo"><img src="https://img.shields.io/badge/Buy%20me%20a-snack-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white" alt="Buy me a snack on Ko-fi"></a></p>

The project stays free, and no features are locked behind support. For bugs or
feature ideas, open an [issue](https://github.com/Ywtoo/poor-mans-tablet/issues).

## Author

Gabriel Nascimento.

## License

MIT — [LICENSE](LICENSE). Copyright (c) 2026 Gabriel Nascimento.
