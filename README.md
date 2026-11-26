# 🚀 poor-mans-tablet

Turn a Linux laptop **touchpad** into a **drawing tablet**: absolute pointer
positioning over a rectangle of the screen, with two-finger scroll, pinch zoom,
hand-drawn strokes and undo — on **Wayland or X11**, without buying a tablet.

<p align="center">
  <a href="https://github.com/Ywtoo/poor-mans-tablet/releases"><img src="https://img.shields.io/github/v/release/Ywtoo/poor-mans-tablet?style=flat-square" alt="Release"></a>
  <img src="https://img.shields.io/badge/status-beta-orange?style=flat-square" alt="Status: beta">
  <img src="https://img.shields.io/github/license/Ywtoo/poor-mans-tablet?style=flat-square" alt="License">
  <img src="https://img.shields.io/badge/python-3-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3">
  <img src="https://img.shields.io/badge/platform-Linux%20(Wayland%20%2B%20X11)-blue?style=flat-square" alt="Linux">
</p>

<p align="center">🇧🇷 Ler em Português → <a href="README.pt-BR.md">README.pt-BR.md</a></p>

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

The pad's **right button** can also provide momentary eraser/right-button input
while drawing, depending on the focused app.

For a drawing stroke, the initiating finger owns the contact sequence and extra
contacts are ignored, preventing a palm from starting scroll or zoom. This also
applies to double-tap-and-hold drawing. With CapsLock or double-tap drawing,
other contacts are recognized again as soon as the drawing finger lifts.

With **CapsLock on**, one finger draws until it lifts; CapsLock itself stays on
until toggled off. The configured drawing key (Shift by default) is momentary:
hold it with one finger on the pad to draw, then release it to return to pointer
movement, even if the finger stays down. Contacts after a Shift stroke remain
suppressed until all fingers have lifted.

The 4-finger gesture is handled inside the tablet session, so it cannot respond
if that process stops processing input.

`Ctrl+Alt+Shift+T` toggles; `Ctrl+Alt+Shift+R` resets the area to full size by
default. Both shortcuts can be changed in settings. The area is sized and moved
by the 3-finger gesture above, nothing else: there is no
drag-a-rectangle picker. While the tablet is ON the physical pad stops
responding, because the daemon holds it exclusively (`EVIOCGRAB`) so libinput
cannot fight the gestures. While ON, GNOME/Plasma gestures, other gesture
managers and apps expecting direct multitouch from the pad do not receive it.
This app's own scroll and zoom still work through its simulated wheel and keys;
native touchpad gestures return when the tablet is OFF. The transparent overlay
shows a subtle outline of the mapped area and every active contact in its
minimap, with no text or tint over the app.

## How it works

The kernel reports the raw position of each finger (evdev, protocol B), and
libinput cannot be extended with new gestures from the outside — so the daemon
reads the pad directly and drives three virtual uinput devices: an absolute
pointer, a wheel for scroll and zoom, and a keyboard that supplies Ctrl. Pure
userspace: no kernel module, no compositor patch, no libinput fork.

How each gesture is decided, the pinch's Ctrl timing, the process model, the
modules: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Install

Download `poor-mans-tablet-<version>.tar.gz` from the
[releases page](https://github.com/Ywtoo/poor-mans-tablet/releases), then:

```
tar -xzf poor-mans-tablet-*.tar.gz
cd poor-mans-tablet-*

# Fedora / Nobara
sudo dnf install python3-evdev python3-xlib python3-gobject gtk3 libnotify
# Debian / Ubuntu
sudo apt install python3-evdev python3-xlib python3-gi gir1.2-gtk-3.0 libnotify-bin
# Arch
sudo pacman -S python-evdev python-xlib python-gobject gtk3 libnotify

./scripts/setup.sh                  # asks for the root password once
```

That is the whole install: the script checks the dependencies, loads/persists
the `uinput` module, adds you to the `input` group, opens `/dev/uinput`, copies
the package to `~/.local/lib/poor-mans-tablet`, creates the launchers, the menu
entry and the user service. The `input` group only takes effect on a new login;
until then `scripts/install.sh` routes the service through `sg input`, so the tablet
works immediately. `python3-evdev` is the only dependency the installer cannot
work without; it names anything else missing instead of half-installing.

Then `poor-mans-tablet toggle`, or `Ctrl+Alt+Shift+T` once the user service is
up (`systemctl --user status poor-mans-tablet`).

### From a git checkout

```
git clone https://github.com/Ywtoo/poor-mans-tablet.git
cd poor-mans-tablet
make setup                          # or ./scripts/setup.sh
```

The installer also adds **Poor Man's Tablet** to the applications menu and
provides `poor-mans-tablet-config` to open the settings window. It shows the
detected pad and screen resolution, previews every gesture, edits the keyboard
bindings, resets the area to full screen, and toggles the tablet. CapsLock stays
available for drawing but is not listed as an editable shortcut.

Settings are split into four tabs — **Gestures and shortcuts**, **Shortcut
wheel**, **Screen and device** and **About** — so the list of gestures is not
mixed with the wheel items. The on/off switch and the language selector stay in
the header, and **Save and apply shortcuts** sits in a bar below every tab.
**About** shows the installed version and checks GitHub Releases for updates.

The vertical and horizontal scroll rows each have an independent **sensitivity
slider** and an optional key selector. CapsLock is shown beside the drawing key.
The interface has a **Português / English** selector and remembers your choice.
The initial navigation preset uses Photoshop-style wheel bindings: plain wheel
for vertical scroll, **Ctrl + wheel** for horizontal scroll and **Alt + wheel**
for zoom. The wheel axis sent to the app is selectable; **Photoshop defaults**
restores these bindings without changing scroll sensitivity.

### Maintainer: build the tarball

```
make package                        # dist/poor-mans-tablet-v0.1.0.tar.gz + .sha256
```

The archive contains the package, the art and the scripts, so the other machine
needs neither git nor a compiler. Publish it as a GitHub Release with the asset
named exactly `poor-mans-tablet-<tag>.tar.gz`; `poor-mans-tablet update` checks
the SHA-256 that GitHub reports for the asset.

This is a plain Python package, not a PyInstaller binary: GTK, PyGObject, evdev
and Xlib stay distro packages. Bundling them would not remove the root step
(uinput and the `input` group cannot be installed from user space).

## Use

```
poor-mans-tablet toggle       # on/off (or the shortcut)
poor-mans-tablet reselect     # resets the area and turns the tablet back on
poor-mans-tablet version      # the version of the installed code
poor-mans-tablet update       # fetch and install the newest release
poor-mans-tablet update --check   # only ask whether a release is newer
```

Config is `~/.config/poor-mans-tablet.json` — the mapped area is the `screen`
key, in screen fractions, so it survives a reboot and you can edit it by hand.
Logs are under `$XDG_RUNTIME_DIR/poor-mans-tablet/`. `./scripts/update.sh` pulls and
reinstalls, `./scripts/update.sh --check` only says how far behind you are, and
`./scripts/uninstall.sh` removes everything (`--purge` also the config).

A tarball install updates itself from GitHub Releases: `poor-mans-tablet update`
downloads `poor-mans-tablet-<tag>.tar.gz`, checks the SHA-256 published with the
release and runs its installer. Settings → **About** shows the installed version
and has **Check for updates** / **Download and install update**. A git checkout
keeps using `./scripts/update.sh`, which pulls and reinstalls. The update check
needs the repository to be public and to have at least one published release.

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
- **The overlay needs an X connection** (X11 or XWayland). With no X server at all
  there is no area guide: the daemon stops trying after three exits and the tablet
  keeps working.

**Next**, in the order that would help most: testing on other touchpads and
desktops (that is what the beta label is for), per-monitor mapping for
multi-screen, and official `.deb`/`.rpm` packages once the beta settles.

## Security

- **One root step, once.** `scripts/root_setup.sh` loads and persists the `uinput` module,
  adds your user to the `input` group and installs a udev rule for `/dev/uinput`.
  `scripts/uninstall.sh` leaves that side alone on purpose and prints how to undo it.
- **The `input` group is broad.** Any process running as you can then read every
  input device — every keyboard, including anything you type elsewhere. It is the
  standard way to use evdev without root; understand what you are granting.
- **Exclusive grab of the pad while ON** (`EVIOCGRAB`): nothing else, libinput
  included, sees the touchpad until the tablet is off.
- **It sends keystrokes to the focused app** — the configured shortcut for the
  undo tap and a held zoom modifier during pinching. That is not a side effect, it is how scroll, zoom and
  undo work with your hands on the pad.
- **It reads your own settings and state:** the system scroll direction, and
  `/sys/class/leds/input*::capslock/brightness` for CapsLock.
- **No network, no telemetry, no secrets.** Everything is local: config in
  `~/.config/poor-mans-tablet.json`, logs under `$XDG_RUNTIME_DIR`.

## Related projects

Other takes on exposing touchpad input as a usable device: **abstouch-nux**
(absolute input devices on Wayland) and the kernel's own tablet drivers
(`wacom_uart`, `hid-wacom`) for real hardware. This borrows nothing from them —
the gesture layer is the specific part — but they are worth reading before you
decide what you need.

## Testing

```
python3 -m unittest discover -s tests -t tests -v
```

Plain `unittest`, no pytest, no hardware and no `/dev/uinput`: the gesture modules
are covered by decisions, not by screenshots, and known limits are written as
tests. The per-file inventory and the fake pads for the manual end-to-end pass are
in [docs/TESTING.md](docs/TESTING.md).

The overlay also has an opt-in graphical test on X11 or XWayland:

```sh
python3 tests/test_overlay_input.py --x11
```

It checks that the mapped guide keeps an empty input region so clicks pass
through to the applications underneath.

## Reading

- [docs/LEITURA-DO-CODIGO.md](docs/LEITURA-DO-CODIGO.md) — code-reading guide in Portuguese
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — process model, modules, layout, requirements
- [docs/OPERATIONS.md](docs/OPERATIONS.md) — service, D-Bus, permissions, logs, update, uninstall
- [docs/TESTING.md](docs/TESTING.md) — test inventory and manual tools
- [CHANGELOG.md](CHANGELOG.md) — what is in each release
- [media/README.md](media/README.md) — the demo clips, once recorded

## Support

The project is free and stays free. If it saved you from buying a tablet, you
can buy me a coffee at [ko-fi.com/ywtoo](https://ko-fi.com/ywtoo) — no features
are locked behind it.

## Author

Gabriel Nascimento.

## License

MIT — [LICENSE](LICENSE). Copyright (c) 2026 Gabriel Nascimento.
