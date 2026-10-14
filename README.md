# touchpad-tablet

Transforma o touchpad (ELAN) em **mesa digitalizadora** no KDE Plasma 6 /
Wayland: o pad inteiro mapeia um retângulo da tela com posição absoluta,
como uma caneta — dá pra desenhar no Krita/GIMP com o dedo.

## Como usar

- `Ctrl+Alt+Shift+T` liga/desliga (daemon residente lê os teclados via evdev;
  também há D-Bus `dev.gabriel.touchpadtablet` → `Toggle`).
- `Ctrl+Alt+Shift+R` re-seleciona a área.
- Primeira ligada: uma sobreposição pede pra **arrastar um retângulo na tela**
  com o mouse/touchpad normal. A área é salva (proporção física do pad
  travada) em `~/.config/touchpad-tablet.json`.

No modo mesa:

| Ação | Efeito |
|---|---|
| 1 dedo deslizando | mira/move a caneta (sem traço) |
| Segurar o **botão do pad** + dedo | desenha |
| **2 toques rápidos** e segurar o dedo no 2º | desenha enquanto o dedo ficar em cima |
| **CapsLock ligado** | qualquer toque desenha direto |
| Botão direito do pad | botão da caneta (BTN_STYLUS) |
| 2 dedos: **pinça** | redimensiona a área mapeada |
| 2 dedos: **arrastar juntos** | move a área mapeada |
| 2 dedos na **faixa de baixo** + linha horizontal | liga/desliga a mesa (funciona até com ela desligada) |
| 3 dedos | desliga (emergência) |

## Como funciona (gestos)

O protocolo MT do kernel (protocolo B) reporta cada dedo num "slot"
(`ABS_MT_SLOT` + `TRACKING_ID` + `POSITION_X/Y`). O libinput só entende
rolagem/tap etc. do que já é configurado; aqui o daemon lê os eventos crus e
calcula os gestos diretamente: pinça = variação da distância entre 2 dedos,
pan = movimento do centroide, swipe = centroide partindo da base e cruzando
55% da largura em <1,2 s. O pad é grabado exclusivamente (EVIOCGRAB) enquanto
a mesa está ON e os traços saem numa caneta virtual uinput
(BTN_TOOL_PEN + ABS_X/Y/PRESSURE/DISTANCE) que o KWin/libinput trata como
tablet.

## Instalação

```
sudo dnf install python3-evdev        # dependência
pkexec ./root_setup.sh                # uma vez: grupo input + uinput (depois logout/login)
./install.sh                          # copia p/ ~/.local/bin + serviço systemd do usuário
```

## Scripts

- `install.sh` — instala/atualiza os arquivos e o serviço `touchpad-tablet.service`
- `update.sh` — `git pull` (se houver remote) + `install.sh`
- `uninstall.sh` — remove serviço e binários (use `--purge` p/ apagar a config)
- `root_setup.sh` — parte root, roda uma vez

## CLI

```
touchpad-tablet toggle       # liga/desliga (ou o atalho)
touchpad-tablet status
touchpad-tablet calibrate    # força nova seleção de área no próximo liga
touchpad-tablet reselect     # desliga e já religa em modo de seleção
```

## Estrutura

```
src/touchpad-tablet    daemon/cli (run | serve | toggle | status | calibrate | reselect)
src/calib_overlay.py   sobreposição GTK3/X11 (seleção de área + guia da área ativa)
tests/gesturepad.py    pad falso com cenário completo p/ E2E
tests/fakepad.py       pad falso com stroke repetido
```

## Notas

- Sem logout/login, o daemon usa `sg input` como ponte de permissão.
- CapsLock é lido via `/sys/class/leds/input*::capslock/brightness`.
- Logs do daemon: `$XDG_RUNTIME_DIR/touchpad-tablet/daemon.log`.
