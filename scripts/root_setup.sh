#!/bin/sh
# One-time root setup: uinput module, input group, accessible /dev/uinput.
# Run once:  pkexec ./scripts/root_setup.sh   (or pass the username: ./root_setup.sh bob)
set -eu
user="${1:-${SUDO_USER:-}}"
# pkexec does not set SUDO_USER; it exports the invoking uid instead.
if [ -z "$user" ] && [ -n "${PKEXEC_UID:-}" ]; then
  user=$(id -un "$PKEXEC_UID" 2>/dev/null || true)
fi
[ -n "$user" ] || { echo "give me a username: ./root_setup.sh bob" >&2; exit 1; }
id -un "$user" >/dev/null 2>&1 || { echo "no such user: $user" >&2; exit 1; }

# uinput is not always loaded, and without it there is no virtual device.
if [ ! -e /sys/module/uinput ]; then
  modprobe uinput || {
    echo "ERROR: this kernel has no uinput module — nothing will work." >&2
    exit 1
  }
fi
if [ -d /etc/modules-load.d ]; then
  printf 'uinput\n' > /etc/modules-load.d/poor-mans-tablet.conf
else
  echo "WARNING: no /etc/modules-load.d; run 'modprobe uinput' at boot yourself." >&2
fi

if ! getent group input >/dev/null; then
  # Systemd normally ships this group; a bare container does not, and both the
  # udev rule below and the `sg input` bridge need it to exist.
  groupadd -r input || { echo "ERROR: no 'input' group and I could not create it." >&2; exit 1; }
fi
usermod -aG input "$user"
printf 'KERNEL=="uinput", GROUP="input", MODE="0660"\n' > /etc/udev/rules.d/99-uinput-tablet.rules
if command -v udevadm >/dev/null; then
  udevadm control --reload-rules
  udevadm trigger --sysname-match=uinput
else
  echo "WARNING: no udevadm; reload the udev rules your own way." >&2
fi
setfacl -m "u:$user:rw" /dev/uinput 2>/dev/null || true
echo "OK: uinput loaded and persisted, $user added to the input group (takes"
echo "    effect on the next login) and /dev/uinput opened for unprivileged use."
