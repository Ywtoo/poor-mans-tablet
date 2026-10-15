#!/usr/bin/env bash
# Instala o touchpad-tablet (parte usuário). Root uma vez: ./root_setup.sh via pkexec.
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"

if ! python3 -c "import evdev" 2>/dev/null; then
  echo "faltando python3-evdev — instale:  sudo dnf install python3-evdev" >&2
  exit 1
fi

mkdir -p "$HOME/.local/bin" "$HOME/.local/lib/touchpad-tablet" "$HOME/.config/systemd/user"
install -m 755 "$SRC/src/touchpad-tablet" "$HOME/.local/bin/touchpad-tablet"
install -m 755 "$SRC/src/calib_overlay.py" "$HOME/.local/lib/touchpad-tablet/calib_overlay.py"
rm -rf "$HOME/.local/lib/touchpad-tablet/tt"
cp -r "$SRC/src/tt" "$HOME/.local/lib/touchpad-tablet/tt"

cat > "$HOME/.config/systemd/user/touchpad-tablet.service" <<'EOF'
[Unit]
Description=Touchpad tablet (mesa digitalizadora) hotkey daemon
PartOf=graphical-session.target
After=graphical-session.target

[Service]
Type=simple
ExecStart=/usr/bin/sg input -c "%h/.local/bin/touchpad-tablet run"
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload
systemctl --user enable --now touchpad-tablet

if ! id -nG "$USER" | grep -qw input; then
  echo "AVISO: rode './root_setup.sh' com pkexec uma vez e faça logout/login (grupo input)."
fi

echo "Instalado. Atalho: Ctrl+Alt+Shift+T  |  recalibrar: touchpad-tablet calibrate"
