#!/usr/bin/env bash
# Installs poor-mans-tablet (user side). Root once: pkexec ./scripts/root_setup.sh
set -eu
SRC="$(cd "$(dirname "$0")/.." && pwd)"
APP_INSTALL_DIR="$HOME/.local/lib/poor-mans-tablet"
BIN_DIR="$HOME/.local/bin"
APP_ID="io.github.ywtoo.PoorMansTablet.Config"
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"
DESKTOP_DIR="$HOME/.local/share/applications"

detect_session_type() {
  local session="${XDG_SESSION_TYPE:-}"
  if [ -z "$session" ]; then
    if [ -n "${WAYLAND_DISPLAY:-}" ]; then
      session=wayland
    elif [ -n "${DISPLAY:-}" ]; then
      session=x11
    fi
  fi
  printf '%s' "${session,,}"
}

. /etc/os-release
DISTRO_NAME="${PRETTY_NAME:-${ID:-Linux}}"
SESSION_TYPE="$(detect_session_type)"
PACKAGE_MANAGER=""
XWAYLAND_PACKAGE=""
RUNTIME_PACKAGES=()
case " ${ID:-} ${ID_LIKE:-} " in
  *fedora*|*rhel*)
    PACKAGE_MANAGER=dnf
    XWAYLAND_PACKAGE=xorg-x11-server-Xwayland
    RUNTIME_PACKAGES=(python3-evdev python3-xlib python3-gobject gtk3 libnotify python3-cairo)
    ;;
  *debian*|*ubuntu*)
    PACKAGE_MANAGER=apt
    XWAYLAND_PACKAGE=xwayland
    RUNTIME_PACKAGES=(python3-evdev python3-xlib python3-gi gir1.2-gtk-3.0 python3-cairo python3-gi-cairo libnotify-bin)
    ;;
  *arch*)
    PACKAGE_MANAGER=pacman
    XWAYLAND_PACKAGE=xorg-xwayland
    RUNTIME_PACKAGES=(python-evdev python-xlib python-gobject gtk3 python-cairo libnotify)
    ;;
esac
echo "Detected system: $DISTRO_NAME (${SESSION_TYPE:-session not detected})."

ask_to_install() {
  local what answer
  what="$1"
  if [ ! -r /dev/tty ]; then
    echo "No terminal available to ask; you can install $what later."
    return 1
  fi
  printf 'Install %s now? [y/N] ' "$what" >/dev/tty
  if ! read -r answer </dev/tty; then
    return 1
  fi
  case "${answer,,}" in
    y|yes|s|sim) return 0 ;;
    *) return 1 ;;
  esac
}

install_system_packages() {
  local -a install_command
  case "$PACKAGE_MANAGER" in
    dnf) install_command=(dnf install "$@") ;;
    apt) install_command=(apt install "$@") ;;
    pacman) install_command=(pacman -S --needed "$@") ;;
    *)
      echo "No automatic package command is configured for this distribution."
      return 1
      ;;
  esac
  if [ "$(id -u)" -ne 0 ]; then
    if ! command -v sudo >/dev/null 2>&1; then
      echo "sudo is unavailable; install these packages manually: $*"
      return 1
    fi
    install_command=(sudo "${install_command[@]}")
  fi
  "${install_command[@]}"
}

check_python_dependencies() {
  local missing
  missing=""
  python3 -c "import evdev" 2>/dev/null || missing+=" python3-evdev"
  python3 -c "import Xlib.display" 2>/dev/null || missing+=" python3-xlib"
  python3 -c "import gi; gi.require_version('Gtk','3.0'); gi.require_version('Gdk','3.0'); gi.require_version('GdkPixbuf','2.0'); from gi.repository import Gtk, Gdk, GdkPixbuf" 2>/dev/null || missing+=" PyGObject+GTK3"
  python3 -c "import cairo" 2>/dev/null || missing+=" pycairo"
  command -v notify-send >/dev/null 2>&1 || missing+=" libnotify"

  if [ -n "$missing" ]; then
    echo "Missing Python/runtime dependencies:$missing"
    if [ -z "$PACKAGE_MANAGER" ]; then
      echo "Install the matching packages listed in requirements.txt, then rerun setup."
    elif ask_to_install "the Python/runtime dependencies"; then
      if ! install_system_packages "${RUNTIME_PACKAGES[@]}"; then
        echo "Package installation failed; you can install the dependencies manually."
      fi
    else
      echo "Skipping Python/runtime dependency installation."
    fi
  fi

  if ! python3 -c "import evdev" 2>/dev/null; then
    echo "ERROR: python3-evdev is required; install it and rerun setup." >&2
    exit 1
  fi
  python3 -c "import Xlib.display" 2>/dev/null || echo "WARNING: python3-xlib missing — screen mapping may fall back to 1920x1080." >&2
  python3 -c "import gi; gi.require_version('Gtk','3.0'); gi.require_version('Gdk','3.0'); gi.require_version('GdkPixbuf','2.0'); from gi.repository import Gtk, Gdk, GdkPixbuf" 2>/dev/null || echo "WARNING: PyGObject/GTK3 missing — the service and settings window will not start." >&2
  python3 -c "import cairo" 2>/dev/null || echo "WARNING: pycairo missing — the click-through area guide will not start." >&2
  command -v notify-send >/dev/null || echo "WARNING: libnotify missing — you will not see any on/off message." >&2
}

check_xwayland() {
  if [ "$SESSION_TYPE" = x11 ]; then
    echo "X11 session detected; XWayland is not needed."
    return
  fi
  if [ "$SESSION_TYPE" != wayland ]; then
    echo "Could not confirm a Wayland session; skipping the optional XWayland check."
    return
  fi
  if command -v Xwayland >/dev/null 2>&1; then
    echo "Wayland session detected; XWayland is already installed."
    return
  fi
  echo "Wayland session detected, but XWayland is missing; the visual area guide will not appear."
  if [ -z "$XWAYLAND_PACKAGE" ]; then
    echo "Install the XWayland package through your distribution's package manager if you want the guide."
    return
  fi
  if ask_to_install "XWayland ($XWAYLAND_PACKAGE)"; then
    if install_system_packages "$XWAYLAND_PACKAGE"; then
      if command -v Xwayland >/dev/null 2>&1; then
        echo "XWayland installed. If the guide does not appear, sign out and back in."
      else
        echo "Package command completed, but Xwayland is still not on PATH."
      fi
    else
      echo "XWayland was not installed; the tablet can still run without the guide."
    fi
  else
    echo "Skipping XWayland installation; the tablet can still run without the guide."
  fi
}

check_python_dependencies
check_xwayland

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
