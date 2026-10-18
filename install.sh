#!/usr/bin/env bash
# Instala o touchpad-tablet (parte usuário). Root uma vez: ./root_setup.sh via pkexec.
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"

if ! python3 -c "import evdev" 2>/dev/null; then
  echo "faltando python3-evdev — instale:  sudo dnf install python3-evdev" >&2
  exit 1
fi

# Dependências que o código importa além do evdev: ausentes, o app roda pela
# metade (ponteiro desalinhado / sem serviço residente e sem overlay).
missing=""
python3 -c "import Xlib.display" 2>/dev/null || missing+=" python3-xlib"
python3 -c "import gi; gi.require_version('Gtk','3.0')" 2>/dev/null || missing+=" PyGObject+GTK3 (python3-gobject/gtk3)"
[ -n "$missing" ] && echo "AVISO: faltando:$missing — o mapeamento pode cair em 1920x1080 e o serviço 'run' (atalho + sobreposição) não sobe." >&2
command -v notify-send >/dev/null || echo "AVISO: notify-send ausente (pacote libnotify) — você não verá nenhuma mensagem de liga/desliga." >&2

mkdir -p "$HOME/.local/bin" "$HOME/.local/lib/touchpad-tablet" "$HOME/.config/systemd/user"
install -m 755 "$SRC/src/touchpad-tablet" "$HOME/.local/bin/touchpad-tablet"
install -m 755 "$SRC/src/calib_overlay.py" "$HOME/.local/lib/touchpad-tablet/calib_overlay.py"
rm -rf "$HOME/.local/lib/touchpad-tablet/tt"
cp -r "$SRC/src/tt" "$HOME/.local/lib/touchpad-tablet/tt"

# `sg input` é a ponte quando o usuário ainda não fez logout/login depois do
# usermod. A path do binário varia entre distros, então resolvemos em vez de
# chumbar /usr/bin/sg.
SG="$(command -v sg || true)"
if [ -n "$SG" ]; then
  EXEC_START="$SG input -c \"%h/.local/bin/touchpad-tablet run\""
else
  echo "AVISO: 'sg' (shadow-utils) não encontrado; o serviço parte direto no binário e só funciona com o grupo input já ativo no login." >&2
  EXEC_START="%h/.local/bin/touchpad-tablet run"
fi

cat > "$HOME/.config/systemd/user/touchpad-tablet.service" <<EOF
[Unit]
Description=Touchpad tablet (mesa digitalizadora) hotkey daemon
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
systemctl --user enable --now touchpad-tablet

if ! id -nG "$USER" | grep -qw input; then
  echo "AVISO: rode './root_setup.sh' com pkexec uma vez e faça logout/login (grupo input)."
fi

echo "Instalado. Atalho: Ctrl+Alt+Shift+T  |  recalibrar: touchpad-tablet calibrate"
