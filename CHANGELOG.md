# Changelog

Notable changes to poor-mans-tablet, newest first. `poor-mans-tablet version`
prints the tag or commit of the code that is actually installed, and
`./scripts/update.sh --check` says whether the checkout is behind its remote.

Versioning is semantic, and `0.x` means what it says: the features are all
there, and the combination of hardware and desktop it has been run on is one.

## 0.2.0 — 2026-11-26 · shortcut wheel and release installs

- Ship as a release tarball (`scripts/package.sh`) that installs without git or
  a compiler; `scripts/setup.sh` runs the one-time root step and the user
  install in a single command, asking for the password once.
- Add release updates: `poor-mans-tablet update [--check]` and an **About** tab
  in the settings window read GitHub Releases, verify the asset's SHA-256 and
  run the downloaded installer. Git checkouts keep using `scripts/update.sh`.
- Add a `Makefile` (`make setup/install/update/package/test/check/uninstall/
  purge/clean`) and make the installer stage the package before swapping it,
  keep the window icon after installing, stop a detached `serve` before
  restarting, and refuse only launchers it does not own.

- Turn the eraser gesture into a corner-anchor shortcut wheel that sends only
  keys, with as many items as the person adds: the sectors divide the ring by
  themselves, and every distance is a fraction of the pad so the gesture works
  on any touchpad. While the pair is only being identified, scroll and zoom stay
  silent for it, so moving the selector can no longer pinch the app first.
- Split the settings window into tabs for gestures, the shortcut wheel and the
  screen/device, with the on/off switch and language in the header and a single
  save bar underneath, so the wheel items no longer sit at the bottom of the
  gesture list.
- Share keyboard discovery and per-device held keys between the resident service
  and tablet session, including releasing modifiers on disconnection.
- Move gesture priority into `gestures/router.py`; separate configuration,
  runtime files and desktop integration into their own modules.
- Replace drawing state dictionaries with dataclasses and expand abbreviated
  variable names throughout the application.
- Give tablet sessions explicit prepare/run/close steps and separate the area
  border, help text and minimap into plain drawing functions.
- Remove the unused mouse-based area selector from the guide and share its
  display environment setup with the rest of the application.
- Fix the guide intercepting clicks after GTK maps its window: keep an empty
  input region in GTK and reapply the X11 shape after mapping.
- Close the parent's log handle after spawning a tablet session and share the
  area-reset routine between `calibrate` and `reselect`.
- Add a Portuguese code-reading guide and tests for keyboard handling, gesture
  priority, area-reset commands and the real overlay input region.
- Add the corner-anchor shortcut wheel: hold one finger still in a pad corner and
  rest a second finger in the centre; slide it to a sector and lift it to send
  that slot's key. The slots (label + key) are configured in the settings window;
  the wheel only presses keys and never scrolls. The old "still finger + two
  taps" eraser toggle is gone: the pad's right button is still the momentary
  eraser, and an app's eraser key fits a wheel slot.
- Keep the settings vocabulary (default bindings, gesture rows and readable key
  names) in `ui/bindings.py`, so `config_app.py` only builds the window.
- Drop the obsolete `arm_key_write` path, the unused contact begin/end tracking
  and the duplicated binding labels; the scroll output is the raw finger motion
  again, with the filter used only to decide pinch versus scroll.
- Validation: 124 tests without hardware, plus one opt-in GTK/X11 test. Standard
  discovery reports 125 tests with the graphical test skipped.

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
