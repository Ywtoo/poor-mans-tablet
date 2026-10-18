# Changelog

Notable changes to poor-mans-tablet, newest first. `poor-mans-tablet version`
prints the tag or commit of the code that is actually installed, and
`./update.sh --check` says whether the checkout is behind its remote.

Versioning is semantic, and `0.x` means what it says: the features are all
there, and the combination of hardware and desktop it has been run on is one.

## 0.1.0 — 2026-10-18 · first public beta

Everything below is how it runs daily on KDE Plasma 6 / Wayland (Nobara/Fedora,
ELAN I2C touchpad, single monitor). 87 `unittest` tests, no pytest, no hardware
and no `/dev/uinput`.

### The tablet

- `Ctrl+Alt+Shift+T` turns a Protocol B touchpad into an absolute drawing tablet
  over a rectangle of the screen; `Ctrl+Alt+Shift+R` resets that rectangle.
- One finger moves the pointer, two quick taps with the finger held draw, the pad
  buttons click-drag, held Shift or CapsLock keeps drawing on, and the system's
  own scroll direction is respected (KDE per-device `NaturalScroll`, then
  GSettings, then natural).
- Eraser both ways: a persistent mode (one finger still + the other tapping
  twice, with a notification) and a momentary right-button drag.
- Two-finger page scroll on both axes, and pinch zoom by synthesizing Ctrl+wheel
  from the daemon — including the ~35 ms wait for `wl_keyboard.modifiers` that a
  Wayland client needs before the wheel counts as a zoom.
- A quick three-finger tap sends Ctrl+Z; three fingers with one parked in a pad
  corner resize or move the mapped area, with the pad's physical aspect locked.
- Two fingers on one edge plus a third sweeping vertically turns the tablet on and
  off — the only way back in from an OFF session — and four fingers is the
  emergency exit, which still shuts down cleanly.
- The blue area guide: a click-through X11 overlay (SHAPE extension) fed by a
  state file, showing the mapped area, a minimap and the live point.
- A resident user service: keyboard hotkey watch without grabbing, a pad watcher
  for the on gesture while OFF, and a D-Bus `Toggle`/`Status` interface.
- The device is an absolute pointer rather than a pen on purpose: with the
  `BTN_TOOL_*` tools the cursor blanks between strokes, because KWin only repaints
  on a new position event. What that costs is the tool-based eraser shortcuts —
  a touchpad reports fingers, not a stylus, so there was never pressure to send.

### The tooling

- `install.sh`, `update.sh`, `uninstall.sh` and `root_setup.sh` (the single root
  step), the package installed under `~/.local/lib/poor-mans-tablet/` with a
  `poor-mans-tablet` shim in `~/.local/bin`.
- `poor-mans-tablet version`, reading a `tt/VERSION` marker that `install.sh`
  writes from `git describe --tags`, and `./update.sh --check`, which only fetches
  and reports how far behind the checkout is. The READMEs no longer print a test
  count, because that number ages with every commit; it lives here.
- `install.sh` restarts the user service rather than only enabling it, so an
  update lands instead of leaving a running daemon on the previous code.
- `pkexec ./root_setup.sh` works without a username argument (pkexec does not set
  `SUDO_USER`), and the script creates the `input` group on a system that has none.
- The package is organized by role: `devices/` talks to the kernel, `gestures/`
  decides what a frame of fingers means, `ui/` owns the overlay process, and
  `cli`/`service`/`tablet` are the three process roles.
- English and Portuguese READMEs, with the architecture, operations and test
  notes under `docs/`.
