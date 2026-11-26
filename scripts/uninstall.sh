#!/usr/bin/env bash
# Uninstalls poor-mans-tablet (user side).
# ./scripts/uninstall.sh           keeps ~/.config/poor-mans-tablet.json
# ./scripts/uninstall.sh --purge   deletes the config too
set -eu

systemctl --user disable --now poor-mans-tablet 2>/dev/null || true
pkill -f "poor-mans-tablet serve" 2>/dev/null || true
sleep 0.5

rm -f "$HOME/.config/systemd/user/poor-mans-tablet.service"
rm -f "$HOME/.local/bin/poor-mans-tablet"
rm -f "$HOME/.local/bin/poor-mans-tablet-config"
rm -f "$HOME/.local/share/applications/poor-mans-tablet-config.desktop"
rm -f "$HOME/.local/share/applications/io.github.ywtoo.PoorMansTablet.Config.desktop"
rm -f "$HOME/.local/share/icons/hicolor/scalable/apps/poor-mans-tablet.svg"
command -v update-desktop-database >/dev/null \
  && update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null \
  && gtk-update-icon-cache -f "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1 || true
# Only delete the directory if it is this project's: never `rm -rf` a path a
# user (or another tool) put something else in.
if [ -d "$HOME/.local/lib/poor-mans-tablet" ]; then
  if [ -f "$HOME/.local/lib/poor-mans-tablet/poor_mans_tablet/__init__.py" ]; then
    rm -rf "$HOME/.local/lib/poor-mans-tablet"
  else
    echo "WARNING: ~/.local/lib/poor-mans-tablet does not look like this install; left it alone." >&2
  fi
fi
systemctl --user daemon-reload
systemctl --user reset-failed poor-mans-tablet 2>/dev/null || true

RUN="${XDG_RUNTIME_DIR:-/tmp/ts-$(id -u)}/poor-mans-tablet"
rm -rf "$RUN"

if [ "${1:-}" = "--purge" ]; then
  rm -f "$HOME/.config/poor-mans-tablet.json"
  echo "Removed (config deleted)."
else
  echo "Removed. Config ~/.config/poor-mans-tablet.json kept (use --purge to delete it)."
fi

echo "The ROOT part is not undone (it needs a password). To revert it:"
echo "  pkexec rm -f /etc/udev/rules.d/99-uinput-tablet.rules /etc/modules-load.d/poor-mans-tablet.conf && pkexec udevadm control --reload-rules"
echo "  pkexec gpasswd -d \$USER input   (then log out and back in)"
