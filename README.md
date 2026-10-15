# touchpad-tablet

Transforma o touchpad (ELAN) em **mesa digitalizadora** no KDE Plasma 6 /
Wayland: o pad inteiro mapeia um retângulo da tela com posição absoluta,
como uma caneta — dá pra desenhar no Krita/GIMP com o dedo.

## Como usar

- `Ctrl+Alt+Shift+T` liga/desliga (daemon residente lê os teclados via evdev;
  também há D-Bus `dev.gabriel.touchpadtablet` → `Toggle`).
- `Ctrl+Alt+Shift+R` reseta a área (volta ao tamanho máximo).
- Não existe mais "arrastar retângulo" pra escolher área: a área vem do
  config (`~/.config/touchpad-tablet.json`) e se ajusta **só pelo gesto de
  3 dedos com âncora no canto** (tamanho e posição, proporção física do pad
  travada).
- A área azul na tela (overlay) só aparece no **Wayland**; em X11 ela é
  ignorada (não dá pra desenhar por cima do compositor).

No modo mesa:

| Ação | Efeito |
|---|---|
| 1 dedo deslizando | **move o ponteiro do mouse** (a caneta some; a mesa entra em modo cursor) |
| Segurar o **botão esquerdo do pad** + dedo | desenha |
| **2 toques rápidos** e segurar o dedo no 2º | desenha enquanto o dedo ficar em cima |
| **Segurar o Shift** do teclado (como pra fazer maiúscula) | enquanto segurado, qualquer toque desenha direto; soltou, para. **CapsLock ON** faz o mesmo em modo contínuo |
| **1 dedo parado + o outro dando 2 toques rápidos** | **alterna o MODO BORRACHA** (escrever ↔ apagar, persistente; notificação avisa). No modo borracha, tudo que você desenha apaga |
| Segurar o **botão direito do pad** + dedo | borracha **momentânea** (ponta de borracha BTN_TOOL_RUBBER — o Krita apaga direto; Photoshop não roda nativo no Linux, e a maioria dos apps de outro tipo ignora) |
| **2 dedos arrastando juntos** | **rola a página** (igual ao toque de 2 dedos do sistema: dedo descendo = página pra baixo; vertical e horizontal) |
| 3 dedos: **1 parado num dos 4 cantos do pad + os outros 2 afastando/juntando** | redimensiona a área mapeada (o dedo do canto só indica que o gesto está ativo; quem manda são os 2 que se movem) |
| 3 dedos: **âncora no canto + os outros 2 deslizando juntos** | move a área mapeada |
| **Toque rápido com 3 dedos** | **desfazer** (envia Ctrl+Z pro app focado) |
| **2 dedos na mesma lateral (esq ou dir) + 3º descendo/subendo** | liga/desliga a mesa (funciona até com ela desligada; os 2 da lateral podem tremer) |
| 4 dedos | desliga (saída de emergência) |

## Como funciona (gestos + módulos)

O protocolo MT do kernel (protocolo B) reporta cada dedo num "slot" separado
(`ABS_MT_SLOT` + `TRACKING_ID` + `POSITION_X/Y`). O libinput só entende
rolagem/tap/etc. — o conjunto de gestos dele é fixo no código, não dá pra
adicionar gestos personalizados por fora; por isso o daemon lê os eventos
**crus** e calcula tudo diretamente: rolagem = movimento do centroide de 2
dedos; redimensionar/mover a área = com 3 dedos, um deles parado dentro da
zona de um dos 4 cantos do pad funciona como âncora (só habilita o gesto) e
os **2 dedos que se movem** ditam tudo: a distância entre eles escala a área
e o ponto médio deles desloca a área,
liga/desliga = checagem a cada frame, sem máquina de estados: com 3 dedos em
contato, se 2 estão na banda lateral (35% junto da esquerda OU da direita —
podem tremer) e o terceiro varreu ≥35% da altura a contar de onde encostou
(em até 2,5 s), dispara. O pad é grabado exclusivamente (EVIOCGRAB) enquanto a
mesa está ON e os traços saem numa caneta virtual uinput
(BTN_TOOL_PEN/BTN_TOOL_RUBBER/BTN_TOOL_MOUSE + ABS_X/Y/PRESSURE/DISTANCE) que o
KWin/libinput trata como tablet — o modo cursor (BTN_TOOL_MOUSE) é o que move o
ponteiro de verdade no Wayland. A rolagem sai num segundo uinput só com eixos
REL_WHEEL/REL_HWHEEL (+HI_RES), e o desfazer (toque de 3 dedos) sai num terceiro
uinput "teclado" que aperta Ctrl+Z — tudo dispositivo virtual, nada injetado por
software externo.

O código é modular (pacote `tt`), cada parte independente:

- `tt/config.py` — settings, caminhos, notify, pid/calib, CapsLock
- `tt/device_detection.py` — identificação: acha o touchpad e suas dimensões,
  lê o tamanho da tela, detecção Wayland (só no Wayland mostra a área azul),
  retângulo com proporção do pad
- `tt/multitouch.py` — parser do protocolo B (slot/tracking id/posição) que
  gera os quadros de dedos ao vivo (usado pelo serve e pelo watcher)
- `tt/virtual_tablet.py` — o que desenha na tela: uinput da caneta
  (pen/rubber/mouse)
- `tt/synthetic_input.py` — sintetizadores de roda (rolagem) e teclado (Ctrl+Z)
- `tt/gesture_draw.py` — toque/traço/botões/modo borracha (1–2 dedos)
- `tt/gesture_scroll.py` — rolagem de 2 dedos
- `tt/gesture_resize_move_area.py` — redimensiona/move a área: 1 dedo âncora num canto do pad + 2 dedos que se movem mandam
- `tt/gesture_undo.py` — toque rápido de 3 dedos = Ctrl+Z
- `tt/gesture_power_toggle.py` — lateral + varredura vertical = liga/desliga
- `tt/tablet_daemon.py` — ligar/desligar, serviço, CLI, laço de despacho dos
  gestos

## Instalação

```
sudo dnf install python3-evdev        # dependência
pkexec ./root_setup.sh                # uma vez: grupo input + uinput (depois logout/login)
./install.sh                          # pacote em ~/.local/lib/touchpad-tablet + shim em ~/.local/bin + serviço systemd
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
src/touchpad-tablet          launcher fino (acha o pacote tt/ e chama
                             tt.tablet_daemon.main)
src/tt/*.py                  módulos (ver lista acima)
src/touchpad-tablet.old-backup  monolito antigo (backup, não é usado)
src/calib_overlay.py         sobreposição GTK3/X11 (guia da área ativa; só Wayland)
tests/gesturepad.py          pad falso com cenário completo p/ E2E
tests/fakepad.py             pad falso com stroke repetido
```

Instalado: `~/.local/lib/touchpad-tablet/{tt/, calib_overlay.py}` +
shim `~/.local/bin/touchpad-tablet`.

## Notas

- Sem logout/login, o daemon usa `sg input` como ponte de permissão.
- Shift segurado é lido pelo próprio serve (teclados abertos em modo leitura);
  CapsLock via `/sys/class/leds/input*::capslock/brightness`.
- Logs do daemon: `$XDG_RUNTIME_DIR/touchpad-tablet/daemon.log`.
