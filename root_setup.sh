#!/bin/sh
# Setup unico como root: grupo input + uinput acessivel.
# Rodar uma vez:  pkexec ./root_setup.sh  (ajuste o usuario se necessario)
set -eu
user="${1:-$SUDO_USER}"
[ -n "$user" ] || { echo "informe o usuario: ./root_setup.sh gabri" >&2; exit 1; }
usermod -aG input "$user"
printf 'KERNEL=="uinput", GROUP="input", MODE="0660"\n' > /etc/udev/rules.d/99-uinput-tablet.rules
udevadm control --reload-rules
udevadm trigger --sysname-match=uinput
setfacl -m "u:$user:rw" /dev/uinput 2>/dev/null || true
echo "OK: $user no grupo input (vale no proximo login) e /dev/uinput liberado"
