# touchpad-tablet

Transforma o touchpad (ELAN) em **mesa digitalizadora** no KDE Plasma 6 /
Wayland: o pad inteiro mapeia um retângulo da tela com posição absoluta,
como uma caneta — dá pra desenhar no Krita/GIMP com o dedo.

## Como usar

- `Ctrl+Alt+Shift+T` liga/desliga (daemon residente lê os teclados via evdev;
  também há D-Bus `dev.gabriel.touchpadtablet` → `Toggle`).
- `Ctrl+Alt+Shift+R` reseta a área (volta ao tamanho máximo).
- Não existe mais "arrastar retângulo" pra escolher área: a área vem do
  config (`~/.config/touchpad-tablet.json`) e se ajusta **só pela pinça de
  2 dedos** (tamanho e posição, proporção física do pad travada).

No modo mesa:

| Ação | Efeito |
|---|---|
| 1 dedo deslizando | **move o ponteiro do mouse** (a caneta some; a mesa entra em modo cursor) |
| Segurar o **botão esquerdo do pad** + dedo | desenha |
| **2 toques rápidos** e segurar o dedo no 2º | desenha enquanto o dedo ficar em cima |
| **Segurar o Shift** do teclado (como pra fazer maiúscula) | enquanto segurado, qualquer toque desenha direto; soltou, para. **CapsLock ON** faz o mesmo em modo contínuo |
| **1 dedo parado + o outro dando 2 toques rápidos** | **alterna o MODO BORRACHA** (escrever ↔ apagar, persistente; notificação avisa). No modo borracha, tudo que você desenha apaga |
| Segurar o **botão direito do pad** + dedo | borracha **momentânea** (ponta de borracha BTN_TOOL_RUBBER — o Krita apaga direto; Photoshop não roda nativo no Linux, e a maioria dos apps de outro tipo ignora) |
| 2 dedos: **pinça** | redimensiona a área mapeada |
| 2 dedos: **arrastar juntos** | move a área mapeada |
| **1 dedo parado num canto + 2 dedos mexendo** | **rola a página** (navegador etc.) — o movimento dos 2 dedos vira roda vertical/horizontal; **pinçar** nesse modo = zoom (Ctrl+roda) |
| **Toque rápido com 3 dedos** | **desfazer** (envia Ctrl+Z pro app focado) |
| **2 dedos na mesma lateral (esq ou dir) + 3º descendo/subendo** | liga/desliga a mesa (funciona até com ela desligada; os 2 da lateral podem tremer) |
| 4 dedos | desliga (saída de emergência) |

## Como funciona (gestos)

O protocolo MT do kernel (protocolo B) reporta cada dedo num "slot" separado
(`ABS_MT_SLOT` + `TRACKING_ID` + `POSITION_X/Y`). O libinput só entende
rolagem/tap/etc. — o conjunto de gestos dele é fixo no código, não dá pra
adicionar gestos personalizados por fora; por isso o daemon lê os eventos
**crus** e calcula tudo diretamente: pinça = variação da distância entre 2
dedos, pan = movimento do centroide, liga/desliga = checagem a cada frame, sem
máquina de estados: com 3 dedos em contato, se 2 estão na banda lateral (35%
junto da esquerda OU da direita — podem tremer) e o terceiro varreu ≥35% da
altura a contar de onde encostou (em até 2,5 s), dispara — desde que nenhum
dedo esteja ancorado num canto (a âncora cancela o liga/desliga pra virar
rolagem). O pad é grabado exclusivamente (EVIOCGRAB) enquanto a mesa
está ON e os traços saem numa caneta virtual uinput
(BTN_TOOL_PEN/BTN_TOOL_RUBBER + ABS_X/Y/PRESSURE/DISTANCE) que o KWin/libinput
trata como tablet. A rolagem de página sai num segundo uinput só com os eixos
REL_WHEEL/REL_HWHEEL (+HI_RES), e o desfazer (toque de 3 dedos) e o zoom
(pinça com âncora) saem num terceiro uinput "teclado" que aperta Ctrl+Z /
Ctrl+roda — tudo dispositivo virtual, nada injetado por software externo.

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
- Shift segurado é lido pelo próprio serve (teclados abertos em modo leitura);
  CapsLock via `/sys/class/leds/input*::capslock/brightness`.
- Logs do daemon: `$XDG_RUNTIME_DIR/touchpad-tablet/daemon.log`.
