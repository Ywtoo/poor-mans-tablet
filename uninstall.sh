#!/usr/bin/env bash
# Uninstalls touchpad-tablet (user side).
# ./uninstall.sh           keeps ~/.config/touchpad-tablet.json
# ./uninstall.sh --purge   deletes the config too
set -eu

systemctl --user disable --now touchpad-tablet 2>/dev/null || true
pkill -f "touchpad-tablet serve" 2>/dev/null || true
sleep 0.5

rm -f "$HOME/.config/systemd/user/touchpad-tablet.service"
rm -f "$HOME/.local/bin/touchpad-tablet"
rm -rf "$HOME/.local/lib/touchpad-tablet"
systemctl --user daemon-reload
systemctl --user reset-failed touchpad-tablet 2>/dev/null || true

RUN="${XDG_RUNTIME_DIR:-/tmp/ts-$(id -u)}/touchpad-tablet"
rm -rf "$RUN"

if [ "${1:-}" = "--purge" ]; then
  rm -f "$HOME/.config/touchpad-tablet.json"
  echo "Removed (config deleted)."
else
  echo "Removed. Config ~/.config/touchpad-tablet.json kept (use --purge to delete it)."
fi

echo "The ROOT part is not undone (it needs a password). To revert it:"
echo "  pkexec rm -f /etc/udev/rules.d/99-uinput-tablet.rules /etc/modules-load.d/touchpad-tablet.conf && pkexec udevadm control --reload-rules"
echo "  pkexec gpasswd -d \$USER input   (then log out and back in)"
