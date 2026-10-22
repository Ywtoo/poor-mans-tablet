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

| Gesture | Effect |
|---|---|
| 1 finger sliding | moves the pointer |
| pad **left button** + finger | click-drag — move windows, select text; it does **not** draw |
| **two quick taps**, holding the finger on the second | draws while the finger stays down |
| held **Shift**, or **CapsLock** on | draws while held |
| **1 finger still + the other tapping twice** | eraser mode on/off (persistent, with a notification) |
| pad **right button** + finger | eraser while the button is held |
| **2 fingers dragging together** | scroll |
| **2 fingers spreading/pinching** | zoom |
| **3 fingers: 1 parked in a pad corner + the other 2 spreading** | resizes the mapped area |
| 3 fingers: corner anchor + the other 2 **sliding together** | moves the mapped area |
| **quick 3-finger tap** | undo (Ctrl+Z in the focused app) |
| **2 fingers on one side + a 3rd sweeping down/up** | turns the tablet on/off — works while it is OFF |
| 4 fingers | turn off |

`Ctrl+Alt+Shift+T` toggles; `Ctrl+Alt+Shift+R` resets the area to full size. The
area is sized and moved by the 3-finger gesture above, nothing else: there is no
drag-a-rectangle picker. While the tablet is ON the physical pad stops
responding, because the daemon holds it exclusively (`EVIOCGRAB`) so libinput
cannot fight the gestures. A blue overlay shows the mapped area and where your
finger is.

## How it works

The kernel reports the raw position of each finger (evdev, protocol B), and
libinput cannot be extended with new gestures from the outside — so the daemon
reads the pad directly and drives three virtual uinput devices: an absolute
pointer, a wheel for scroll and zoom, and a keyboard that supplies Ctrl. Pure
userspace: no kernel module, no compositor patch, no libinput fork.

How each gesture is decided, the pinch's Ctrl timing, the process model, the
modules: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Install

```
git clone https://github.com/Ywtoo/poor-mans-tablet.git
cd poor-mans-tablet

# Fedora / Nobara
sudo dnf install python3-evdev python3-xlib python3-gobject gtk3 libnotify
# Debian / Ubuntu
sudo apt install python3-evdev python3-xlib python3-gi gir1.2-gtk-3.0 libnotify-bin
# Arch
sudo pacman -S python-evdev python-xlib python-gobject gtk3 libnotify

pkexec ./root_setup.sh      # once: uinput module + input group + /dev/uinput
./install.sh                # package in ~/.local/lib, shim in ~/.local/bin, user service
```

`root_setup.sh` is the only root step and it runs once. The `input` group only
takes effect on a new login; until then `install.sh` routes the service through
`sg input`, so it works immediately. `install.sh` names whichever dependency is
missing instead of half-installing: `python3-evdev` is the one it cannot do
without, and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) says what each other
one costs you.

Then `poor-mans-tablet toggle`, or `Ctrl+Alt+Shift+T` once the user service is
up (`systemctl --user status poor-mans-tablet`).

## Use

```
poor-mans-tablet toggle       # on/off (or the shortcut)
poor-mans-tablet status       # exits 1 when off, like systemctl is-active
poor-mans-tablet calibrate    # turns off and restores the area to full size
poor-mans-tablet reselect     # same, but turns the tablet back on
poor-mans-tablet version      # the version of the installed code
```

Config is `~/.config/poor-mans-tablet.json` — the mapped area is the `screen`
key, in screen fractions, so it survives a reboot and you can edit it by hand.
Logs are under `$XDG_RUNTIME_DIR/poor-mans-tablet/`. `./update.sh` pulls and
reinstalls, `./update.sh --check` only says how far behind you are, and
`./uninstall.sh` removes everything (`--purge` also the config).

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
- **Zoom is Ctrl+wheel**, so it zooms wherever Ctrl+wheel zooms and nowhere else.
- **The overlay needs an X connection** (X11 or XWayland). With no X server at all
  there is no area guide: the daemon stops trying after three exits and the tablet
  keeps working.

**Next**, in the order that would help most: testing on other touchpads and
desktops (that is what the beta label is for), per-monitor mapping for
multi-screen, and packaging as a distro package instead of `install.sh` copying
files.

## Security

- **One root step, once.** `root_setup.sh` loads and persists the `uinput` module,
  adds your user to the `input` group and installs a udev rule for `/dev/uinput`.
  `uninstall.sh` leaves that side alone on purpose and prints how to undo it.
- **The `input` group is broad.** Any process running as you can then read every
  input device — every keyboard, including anything you type elsewhere. It is the
  standard way to use evdev without root; understand what you are granting.
- **Exclusive grab of the pad while ON** (`EVIOCGRAB`): nothing else, libinput
  included, sees the touchpad until the tablet is off.
- **It sends keystrokes to the focused app** — Ctrl+Z for the undo tap and a held
  Ctrl during pinch zoom. That is not a side effect, it is how scroll, zoom and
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

## Author

Gabriel Nascimento.

## License

MIT — [LICENSE](LICENSE). Copyright (c) 2026 Gabriel Nascimento.
