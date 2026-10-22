#!/usr/bin/env bash
# Installs poor-mans-tablet (user side). Root once: pkexec ./root_setup.sh
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"

if ! python3 -c "import evdev" 2>/dev/null; then
  echo "missing python3-evdev — install it first (see requirements.txt)" >&2
  exit 1
fi

# Dependencies the code imports beyond evdev: without them the app only half
# works (misaligned pointer / no resident service and no overlay).
missing=""
python3 -c "import Xlib.display" 2>/dev/null || missing+=" python3-xlib"
python3 -c "import gi; gi.require_version('Gtk','3.0')" 2>/dev/null || missing+=" PyGObject+GTK3 (python3-gobject/gtk3)"
python3 -c "import cairo" 2>/dev/null || missing+=" pycairo (python3-cairo/python-cairo)"
[ -n "$missing" ] && echo "WARNING: missing:$missing — mapping may fall back to 1920x1080 and the 'run' service (hotkey + overlay) will not start." >&2
command -v notify-send >/dev/null || echo "WARNING: notify-send missing (libnotify) — you will not see any on/off message." >&2

mkdir -p "$HOME/.local/bin" "$HOME/.local/lib/poor-mans-tablet" "$HOME/.config/systemd/user"
install -m 755 "$SRC/src/poor-mans-tablet" "$HOME/.local/bin/poor-mans-tablet"
install -m 755 "$SRC/src/calib_overlay.py" "$HOME/.local/lib/poor-mans-tablet/calib_overlay.py"
rm -rf "$HOME/.local/lib/poor-mans-tablet/tt"
cp -r "$SRC/src/tt" "$HOME/.local/lib/poor-mans-tablet/tt"
find "$HOME/.local/lib/poor-mans-tablet/tt" -name __pycache__ -type d -prune -exec rm -rf {} +

# The version the installed code reports (`poor-mans-tablet version`). Written
# from the checkout, because the installed copy is not a git repo.
git -C "$SRC" describe --tags --always > "$HOME/.local/lib/poor-mans-tablet/tt/VERSION" 2>/dev/null \
  || echo unknown > "$HOME/.local/lib/poor-mans-tablet/tt/VERSION"

# `sg input` is the bridge while the user has not logged out/in again after the
# usermod. The binary path differs across distros, so resolve it instead of
# hardcoding /usr/bin/sg.
SG="$(command -v sg || true)"
if [ -n "$SG" ]; then
  EXEC_START="$SG input -c \"%h/.local/bin/poor-mans-tablet run\""
else
  echo "WARNING: 'sg' (shadow-utils) not found; the service starts the binary directly and only works once the input group is active in your login." >&2
  EXEC_START="%h/.local/bin/poor-mans-tablet run"
fi

cat > "$HOME/.config/systemd/user/poor-mans-tablet.service" <<EOF
[Unit]
Description=Poor Man's Tablet (touchpad as drawing tablet) hotkey daemon
PartOf=graphical-session.target
After=graphical-session.target

[Service]
Type=simple
ExecStart=$EXEC_START
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload
# enable --now alone would leave a running service on the old code: an update
# has to restart it, not just make sure it exists.
systemctl --user enable poor-mans-tablet
systemctl --user restart poor-mans-tablet

if ! id -nG "$USER" | grep -qw input; then
  echo "WARNING: run 'pkexec ./root_setup.sh' once and log out/in (input group)."
fi

# The unit restart does not touch the detached `serve` child: a tablet session
# that is ON keeps running the code it started with.
if "$HOME/.local/bin/poor-mans-tablet" status >/dev/null 2>&1; then
  echo "NOTE: the tablet is ON, and that session still runs the previous code."
  echo "      Toggle it off/on (Ctrl+Alt+Shift+T) or run 'poor-mans-tablet reselect'."
fi

echo "Installed. Shortcut: Ctrl+Alt+Shift+T  |  reset area: poor-mans-tablet calibrate"
