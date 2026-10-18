#!/usr/bin/env bash
# Desinstala o touchpad-tablet lado usuário.
# ./uninstall.sh           mantém ~/.config/touchpad-tablet.json
# ./uninstall.sh --purge   apaga a config também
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
  echo "Removido (config apagada)."
else
  echo "Removido. Config ~/.config/touchpad-tablet.json mantida (use --purge p/ apagar)."
fi

echo "A parte ROOT não é desfeita (precisa de senha): se quiser reverter,"
echo "  pkexec rm -f /etc/udev/rules.d/99-uinput-tablet.rules && pkexec udevadm control --reload-rules"
echo "  pkexec gpasswd -d \$USER input   (e faça logout/login)"
