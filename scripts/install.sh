#!/usr/bin/env bash
# Installs poor-mans-tablet (user side). Root once: pkexec ./scripts/root_setup.sh
set -eu
SRC="$(cd "$(dirname "$0")/.." && pwd)"
APP_INSTALL_DIR="$HOME/.local/lib/poor-mans-tablet"
BIN_DIR="$HOME/.local/bin"
APP_ID="io.github.ywtoo.PoorMansTablet.Config"
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"
DESKTOP_DIR="$HOME/.local/share/applications"

if ! python3 -c "import evdev" 2>/dev/null; then
  echo "missing python3-evdev — install it first (see requirements.txt)" >&2
  exit 1
fi

# Dependencies the code imports beyond evdev: without them the app only half
# works (misaligned pointer / no resident service and no overlay).
missing=""
python3 -c "import Xlib.display" 2>/dev/null || missing+=" python3-xlib"
python3 -c "import gi; gi.require_version('Gtk','3.0'); gi.require_version('Gdk','3.0'); gi.require_version('GdkPixbuf','2.0'); from gi.repository import Gtk, Gdk, GdkPixbuf" 2>/dev/null || missing+=" PyGObject+GTK3 (python3-gobject/gtk3)"
python3 -c "import cairo" 2>/dev/null || missing+=" pycairo (python3-cairo/python-cairo)"
[ -n "$missing" ] && echo "WARNING: missing:$missing — mapping may fall back to 1920x1080 and the 'run' service (hotkey + overlay) will not start." >&2
command -v notify-send >/dev/null || echo "WARNING: notify-send missing (libnotify) — you will not see any on/off message." >&2

# Only overwrite launchers this project owns. The hyphen spelling also matches
# launchers from before the `tt` -> `poor_mans_tablet` rename, so upgrading from
# an older install keeps working.
for target in "$BIN_DIR/poor-mans-tablet" "$BIN_DIR/poor-mans-tablet-config"; do
  if [ -e "$target" ] && ! grep -qsE "poor_mans_tablet|poor-mans-tablet" "$target"; then
    echo "refusing to overwrite $target: it was not installed by this script." >&2
    exit 1
  fi
done

# Build the new install beside the old one, validate it, then swap. A copy that
# fails halfway (disk full, missing file) leaves the working install untouched.
STAGE="$APP_INSTALL_DIR.new.$$"
trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$STAGE/gestures/animated"
install -m 644 "$SRC/docs/assets/gesture-atlas.svg" "$STAGE/gesture-atlas.svg"
install -m 644 "$SRC/docs/assets/tablet-icon.svg" "$STAGE/tablet-icon.svg"
install -m 644 "$SRC"/docs/assets/gestures/*.svg "$STAGE/gestures/"
install -m 644 "$SRC"/docs/assets/gestures/animated/*.gif "$STAGE/gestures/animated/"
cp -r "$SRC/src/poor_mans_tablet" "$STAGE/poor_mans_tablet"
find "$STAGE/poor_mans_tablet" -name __pycache__ -type d -prune -exec rm -rf {} +

# The version the installed code reports (`poor-mans-tablet version`). A release
# archive carries its own VERSION file; a checkout falls back to git describe.
if [ -f "$SRC/VERSION" ]; then
  install -m 644 "$SRC/VERSION" "$STAGE/poor_mans_tablet/VERSION"
else
  git -C "$SRC" describe --tags --always --dirty > "$STAGE/poor_mans_tablet/VERSION" 2>/dev/null \
    || echo unknown > "$STAGE/poor_mans_tablet/VERSION"
fi

# Same idea as Playnux validating its binary before installing: prove the copied
# package imports, not just that the files exist.
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$STAGE" python3 -c "import poor_mans_tablet.core.config, poor_mans_tablet.core.paths" \
  || { echo "the copied package does not import; install aborted." >&2; exit 1; }

rm -rf "$APP_INSTALL_DIR"
mv "$STAGE" "$APP_INSTALL_DIR"
trap - EXIT

mkdir -p "$BIN_DIR" "$DESKTOP_DIR" "$ICON_DIR" "$HOME/.config/systemd/user"
install -m 755 "$SRC/src/bin/poor-mans-tablet" "$BIN_DIR/poor-mans-tablet"
install -m 755 "$SRC/src/bin/poor-mans-tablet-config" "$BIN_DIR/poor-mans-tablet-config"
install -m 644 "$SRC/docs/assets/tablet-icon.svg" "$ICON_DIR/poor-mans-tablet.svg"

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
# has to restart it, not just make sure it exists. A tablet that is ON is a
# detached `serve` child that systemd does not own, so restart alone would keep
# the old daemon holding the pad.
pkill -f "poor-mans-tablet serve" 2>/dev/null || true
sleep 0.3
systemctl --user enable poor-mans-tablet
systemctl --user restart poor-mans-tablet

# Escape the path the way the desktop entry parser expects: backslash, quote,
# dollar/backtick and `%` (field codes) need protection.
CONFIG_EXEC=$(python3 -c '
import sys
path = sys.argv[1]
print("\"" + path.replace("\\", "\\\\").replace("\"", "\\\"")
      .replace("$", "\\$").replace("`", "\\`").replace("%", "%%") + "\"", end="")
' "$BIN_DIR/poor-mans-tablet-config")

cat > "$DESKTOP_DIR/$APP_ID.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Poor Man's Tablet — Settings
Name[pt]=Poor Man's Tablet — Configurações
Name[pt_BR]=Poor Man's Tablet — Configurações
Comment=Configure gestures, shortcuts and scrolling
Comment[pt]=Configurar gestos, atalhos e rolagem
Comment[pt_BR]=Configurar gestos, atalhos e rolagem
Exec=$CONFIG_EXEC
Icon=poor-mans-tablet
StartupWMClass=$APP_ID
StartupNotify=true
Terminal=false
Categories=Utility;Graphics;
EOF
command -v update-desktop-database >/dev/null \
  && update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null \
  && gtk-update-icon-cache -f "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1 || true

if ! id -nG "$USER" | grep -qw input; then
  echo "WARNING: run 'pkexec ./scripts/root_setup.sh' once and log out/in (input group)."
fi

echo "Installed. Open settings: poor-mans-tablet-config  |  shortcut: Ctrl+Alt+Shift+T"
