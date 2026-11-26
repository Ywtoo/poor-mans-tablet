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
  `scripts/root_setup.sh`. A group change only takes effect on a new login, so until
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

- `scripts/setup.sh` runs `root_setup.sh` (only when the `input` group is still
  missing) and then `install.sh`; `make setup` is the same thing.
- `scripts/install.sh` **copies** the `poor_mans_tablet/` package and the
  bundled art into `~/.local/lib/poor-mans-tablet/` (staged in `*.new.$$`, then
  swapped), and writes a `poor_mans_tablet/VERSION` marker: the archive's
  `VERSION` file when installing a release tarball, `git describe --tags`
  otherwise. Then `daemon-reload`, stops a detached `serve` (a tablet left ON
  runs old code otherwise), `enable` + `restart` of the user unit. Editing the
  repo without running `install.sh` again changes nothing in what is running.
- `scripts/update.sh` pulls with `git pull --ff-only` (when an upstream is configured)
  and reinstalls. `scripts/update.sh --check` only fetches and reports how many commits
  behind the checkout is; it changes nothing.
- `scripts/package.sh` builds `dist/poor-mans-tablet-<tag>.tar.gz` plus a
  `.sha256`, with the same tree `install.sh` expects. That archive installs
  without git, and its `VERSION` reports the release tag.
- Installed copies update from GitHub Releases with `poor-mans-tablet update`
  (or `update --check`); the asset must be named
  `poor-mans-tablet-<tag>.tar.gz`, and the check trusts the release's
  `sha256:` digest. Settings → **About** exposes the same check.
- `install.sh` restarts the user unit, so an update applies immediately; only a
  `serve` process outside systemd (tablet left ON) is stopped first.
- Releases are signalled by annotated git tags (`v0.1.0`) and
  [CHANGELOG.md](../CHANGELOG.md).
- `scripts/uninstall.sh` removes the service, the shim and the package; `--purge` also
  deletes the config. It leaves the root side alone on purpose and prints how
  to undo it (the modprobe drop-in, the udev rule and the `input` group).
