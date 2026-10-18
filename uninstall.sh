#!/usr/bin/env bash
# Uninstalls poor-mans-tablet (user side).
# ./uninstall.sh           keeps ~/.config/poor-mans-tablet.json
# ./uninstall.sh --purge   deletes the config too
set -eu

systemctl --user disable --now poor-mans-tablet 2>/dev/null || true
pkill -f "poor-mans-tablet serve" 2>/dev/null || true
sleep 0.5

rm -f "$HOME/.config/systemd/user/poor-mans-tablet.service"
rm -f "$HOME/.local/bin/poor-mans-tablet"
rm -rf "$HOME/.local/lib/poor-mans-tablet"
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
