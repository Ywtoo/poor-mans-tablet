#!/bin/sh
# Setup unico como root: modulo uinput, grupo input e /dev/uinput acessivel.
# Rodar uma vez:  pkexec ./root_setup.sh  (ajuste o usuario se necessario)
set -eu
user="${1:-$SUDO_USER}"
[ -n "$user" ] || { echo "informe o usuario: ./root_setup.sh gabri" >&2; exit 1; }

# uinput nem sempre esta carregado (sem ele nao existe dispositivo virtual).
if [ ! -e /sys/module/uinput ]; then
  modprobe uinput || {
    echo "ERRO: o kernel nao tem o modulo uinput — nada vai funcionar." >&2
    exit 1
  }
fi
if [ -d /etc/modules-load.d ]; then
  printf 'uinput\n' > /etc/modules-load.d/touchpad-tablet.conf
else
  echo "AVISO: /etc/modules-load.d ausente; faca um 'modprobe uinput' no boot." >&2
fi

usermod -aG input "$user"
printf 'KERNEL=="uinput", GROUP="input", MODE="0660"\n' > /etc/udev/rules.d/99-uinput-tablet.rules
if command -v udevadm >/dev/null; then
  udevadm control --reload-rules
  udevadm trigger --sysname-match=uinput
else
  echo "AVISO: udevadm ausente; recarregue as regras de udev a sua maneira." >&2
fi
setfacl -m "u:$user:rw" /dev/uinput 2>/dev/null || true
echo "OK: uinput carregado e persistido, $user no grupo input (vale no proximo"
echo "    login) e /dev/uinput liberado para uso sem senha."
