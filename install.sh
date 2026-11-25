#!/usr/bin/env bash
# Installs poor-mans-tablet (user side). Root once: pkexec ./root_setup.sh
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"
APP_INSTALL_DIR="$HOME/.local/lib/poor-mans-tablet"
APP_ID="io.github.ywtoo.PoorMansTablet.Config"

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

mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications" \
  "$HOME/.local/share/icons/hicolor/scalable/apps" \
  "$HOME/.config/systemd/user"
rm -rf "$APP_INSTALL_DIR"
mkdir -p "$APP_INSTALL_DIR"
install -m 755 "$SRC/src/poor-mans-tablet" "$HOME/.local/bin/poor-mans-tablet"
install -m 755 "$SRC/src/poor-mans-tablet-config" "$HOME/.local/bin/poor-mans-tablet-config"
install -m 755 "$SRC/src/calib_overlay.py" "$HOME/.local/lib/poor-mans-tablet/calib_overlay.py"
install -m 644 "$SRC/src/config_app.py" "$HOME/.local/lib/poor-mans-tablet/config_app.py"
install -m 644 "$SRC/docs/assets/gesture-atlas.svg" "$HOME/.local/lib/poor-mans-tablet/gesture-atlas.svg"
mkdir -p "$HOME/.local/lib/poor-mans-tablet/gestures"
install -m 644 "$SRC"/docs/assets/gestures/*.svg "$HOME/.local/lib/poor-mans-tablet/gestures/"
mkdir -p "$HOME/.local/lib/poor-mans-tablet/gestures/animated"
install -m 644 "$SRC"/docs/assets/gestures/animated/*.gif \
  "$HOME/.local/lib/poor-mans-tablet/gestures/animated/"
install -m 644 "$SRC/docs/assets/tablet-icon.svg" \
  "$HOME/.local/share/icons/hicolor/scalable/apps/poor-mans-tablet.svg"
cp -r "$SRC/src/tt" "$APP_INSTALL_DIR/tt"
find "$APP_INSTALL_DIR/tt" -name __pycache__ -type d -prune -exec rm -rf {} +

# The version the installed code reports (`poor-mans-tablet version`). Written
# from the checkout, because the installed copy is not a git repo.
git -C "$SRC" describe --tags --always --dirty > "$APP_INSTALL_DIR/tt/VERSION" 2>/dev/null \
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

for desktop_id in poor-mans-tablet-config "$APP_ID"; do
cat > "$HOME/.local/share/applications/$desktop_id.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Poor Man's Tablet — Settings
Name[pt]=Poor Man's Tablet — Configurações
Name[pt_BR]=Poor Man's Tablet — Configurações
Comment=Configure gestures, shortcuts and scrolling
Comment[pt]=Configurar gestos, atalhos e rolagem
Comment[pt_BR]=Configurar gestos, atalhos e rolagem
Exec=$HOME/.local/bin/poor-mans-tablet-config
Icon=$HOME/.local/share/icons/hicolor/scalable/apps/poor-mans-tablet.svg
StartupWMClass=$APP_ID
StartupNotify=true
Terminal=false
Categories=Utility;Graphics;
EOF
done
command -v update-desktop-database >/dev/null \
  && update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null \
  && gtk-update-icon-cache -f "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1 || true

if ! id -nG "$USER" | grep -qw input; then
  echo "WARNING: run 'pkexec ./root_setup.sh' once and log out/in (input group)."
fi

echo "Installed. Open settings: poor-mans-tablet-config  |  shortcut: Ctrl+Alt+Shift+T"
