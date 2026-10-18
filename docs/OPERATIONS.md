# Operations

The parts of the running system you touch occasionally: the service, the
permission bridge, the D-Bus interface, the logs and the update flow.

## Processes

Two systemd-visible things run, and only one of them is permanent:

- `poor-mans-tablet.service` (`systemctl --user`) runs `poor-mans-tablet run`:
  the resident service. It watches the keyboards for the hotkeys, watches the
  pad for the on/off sweep while the tablet is OFF, and owns the D-Bus
  interface. `PartOf=graphical-session.target`, `Restart=on-failure`.
- `poor-mans-tablet serve` is a **child spawned per tablet session** by
  `toggle`; its PID lives in `$XDG_RUNTIME_DIR/poor-mans-tablet/tablet.pid` and
  it is killed by `SIGTERM` when the tablet goes off. It spawns the overlay
  itself, and the overlay exits on its own when the state file goes away.

## Commands

```
poor-mans-tablet toggle       # on/off (or the shortcut)
poor-mans-tablet status       # exits 1 when off, the way systemctl is-active does
poor-mans-tablet calibrate    # turns off and restores the area to full size
poor-mans-tablet reselect     # same, but turns the tablet back on
poor-mans-tablet run          # the resident service (systemd starts this)
poor-mans-tablet serve        # the tablet loop itself (started by toggle)
poor-mans-tablet version      # the version of the installed code
```

## D-Bus

Interface of the resident service, for a system-level shortcut:

| Item | Value |
|---|---|
| Bus name | `io.github.ywtoo.PoorMansTablet` |
| Object path | `/io/github/ywtoo/PoorMansTablet` |
| Interface | `io.github.ywtoo.PoorMansTablet` |
| Methods | `Toggle` · `Status` (returns the serve PID, or empty when off) |

```
gdbus call --session \
  --dest io.github.ywtoo.PoorMansTablet \
  --object-path /io/github/ywtoo/PoorMansTablet \
  --method io.github.ywtoo.PoorMansTablet.Status
```

The bus name is a reverse-DNS identifier under a GitHub namespace, which is the
convention for software whose only "domain" is the repository.

## Permissions

- The pad and `/dev/uinput` need the `input` group, added once by
  `root_setup.sh`. A group change only takes effect on a new login, so until
  then the spawner routes the child through `sg input` (the systemd unit does
  the same). Once you have logged out and in, the direct path is used and `sg`
  is not involved.
- The `input` group is broad: any process running as you can then read every
  input device. That is the cost of evdev without root, and it is worth knowing
  before you install.
- While the tablet is ON the pad is held exclusively (`EVIOCGRAB`): nothing
  else, libinput included, sees it until the tablet goes off.

## State, logs and keys

- Config: `~/.config/poor-mans-tablet.json`. The mapped area is the `screen`
  key, in fractions of the screen, so it survives a reboot and can be edited by
  hand.
- Runtime: `$XDG_RUNTIME_DIR/poor-mans-tablet/` — `tablet.pid`, `calib.json`
  (what the overlay draws) and `daemon.log` (plus `overlay.log`).
- `TT_DEBUG=1` in the environment of the service turns on the raw event dump.
- Held Shift is read by the serve loop itself (keyboards opened read-only, no
  grab); CapsLock comes from `/sys/class/leds/input*::capslock/brightness`.

## Installing, updating, removing

- `install.sh` **copies** `src/tt` into `~/.local/lib/poor-mans-tablet/` and
  writes a `tt/VERSION` marker from `git describe --tags`, then
  `daemon-reload` + `enable` + `restart` of the user unit. Editing the repo
  without running `install.sh` again changes nothing in what is running.
- `update.sh` pulls with `git pull --ff-only` (when an upstream is configured)
  and reinstalls. `update.sh --check` only fetches and reports how many commits
  behind the checkout is; it changes nothing.
- A tablet session that is ON while you update keeps running the previous code
  until it is toggled again (`Ctrl+Alt+Shift+T`, or `poor-mans-tablet reselect`
  to restart with a reset area).
- Releases are signalled by annotated git tags (`v0.1.0`) and
  [CHANGELOG.md](../CHANGELOG.md).
- `uninstall.sh` removes the service, the shim and the package; `--purge` also
  deletes the config. It leaves the root side alone on purpose and prints how
  to undo it (the modprobe drop-in, the udev rule and the `input` group).
