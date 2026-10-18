# touchpad-tablet

Transforma o touchpad (ELAN) em **mesa digitalizadora** no KDE Plasma 6 /
Wayland: o pad inteiro mapeia um retângulo da tela com **posição absoluta**,
apresentado ao sistema como um ponteiro com botões de mouse (não como caneta
uinput — foi isso que parou o cursor de sumir no meio do traço).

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
| 1 dedo deslizando | **move o ponteiro do mouse** (o cursor nunca some, nem durante o traço) |
| Segurar o **botão esquerdo do pad** + dedo | **clique-arraste normal** (janela, seleção de texto) — NÃO desenha |
| **2 toques rápidos** e segurar o dedo no 2º | desenha enquanto o dedo ficar em cima |
| **Segurar o Shift** do teclado (como pra fazer maiúscula) | enquanto segurado, qualquer toque desenha direto; soltou, para. **CapsLock ON** faz o mesmo em modo contínuo |
| **1 dedo parado + o outro dando 2 toques rápidos** | **alterna o MODO BORRACHA** (escrever ↔ apagar, persistente; notificação avisa). No modo borracha, tudo que você desenha apaga |
| Segurar o **botão direito do pad** + dedo | **apagar momentâneo**: arraste com o botão direito = borracha enquanto o dedo estiver em cima (só funciona em app que apaga com botão direito; Krita/GIMP no modo lápis de seta ignoram) |
| **2 dedos arrastando juntos** | **rola a página** (igual ao toque de 2 dedos do sistema: dedo descendo = página pra baixo; vertical e horizontal) |
| **2 dedos afastando/juntando** | **zoom** (pinça: envia Ctrl+roda pro app focado — navegador, PDF, Krita) |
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
mesa está ON — por isso o touchpad físico para de responder — e os traços saem
num ponteiro virtual uinput **absoluto** (`ABS_X/Y` com `resolution=160` +
`BTN_LEFT/BTN_RIGHT/BTN_MIDDLE`, nome `Touchpad-Tablet-Virtual`): desenhar é
mover com `BTN_LEFT` pressionado, apagar momentâneo é mover com `BTN_RIGHT`.
Ele **não** usa mais as ferramentas de caneta (`BTN_TOOL_PEN/RUBBER/MOUSE`,
`ABS_PRESSURE/DISTANCE`): sair e re-entrar em proximidade dessas ferramentas era
o que fazia o KWin apagar o cursor visível no meio do traço. A rolagem sai num segundo uinput só com eixos
REL_WHEEL/REL_HWHEEL (+HI_RES), e o desfazer (toque de 3 dedos) sai num terceiro
uinput "teclado" que aperta Ctrl+Z — tudo dispositivo virtual, nada injetado por
software externo. A pinça (zoom) usa o mesmo teclado: o Ctrl fica **segurado**
durante o gesto inteiro e espera ~35 ms antes da primeira roda, porque o cliente
Wayland recebe o estado dos modificadores por um evento assíncrono — sem essa
pausa a roda é lida como rolagem comum e o navegador não dá zoom no PDF.

O código é modular (pacote `tt`), cada parte independente:

- `tt/config.py` — settings, caminhos, notify, pid/calib, CapsLock
- `tt/device_detection.py` — identificação: acha o touchpad e suas dimensões,
  lê o tamanho da tela, detecção Wayland (só no Wayland mostra a área azul),
  retângulo com proporção do pad
- `tt/multitouch.py` — parser do protocolo B (slot/tracking id/posição) que
  gera os quadros de dedos ao vivo (usado pelo serve e pelo watcher)
- `tt/virtual_tablet.py` — o que move na tela: uinput de ponteiro absoluto
  (`ABS_X/Y` + botões de mouse); `draw_frame()` é mover com o botão esquerdo
  pressionado, `cursor_frame()` é mover sozinho ou arrastando como clique
- `tt/synthetic_input.py` — sintetizadores de roda (rolagem + zoom da pinça via
  Ctrl+roda) e teclado (Ctrl+Z)
- `tt/gesture_draw.py` — toque/traço/botões/modo borracha (1–2 dedos)
- `tt/gesture_scroll.py` — rolagem de 2 dedos **e** pinça de zoom (mesmo gesto,
  decidido por quadro: spread líquido com sinal domina → zoom, centroide domina
  → rolagem)
- `tt/gesture_resize_move_area.py` — redimensiona/move a área: 1 dedo âncora num canto do pad + 2 dedos que se movem mandam
- `tt/gesture_undo.py` — toque rápido de 3 dedos = Ctrl+Z
- `tt/gesture_power_toggle.py` — lateral + varredura vertical = liga/desliga
- `tt/tablet_daemon.py` — ligar/desligar, serviço, CLI, laço de despacho dos
  gestos

## Instalação

```
# Fedora/Nobara — as três dependências de Python são obrigatórias
sudo dnf install python3-evdev python3-xlib python3-gtk pygobject3 libnotify
pkexec ./root_setup.sh                # uma vez: grupo input + uinput (depois logout/login)
./install.sh                          # pacote em ~/.local/lib/touchpad-tablet + shim em ~/.local/bin + serviço systemd
```

- `evdev` — lê o pad/teclados e cria os devices uinput (sem ele nada funciona).
- `Xlib` (`python3-xlib`) — `screen_size()` descobre a resolução; sem ele o
  mapeamento cai no chute 1920x1080 e o cursor fica desalinhado em outra tela.
- `gi`/PyGObject + GTK3 — o serviço `run` (atalho + D-Bus) e a sobreposição azul.
  Sem isso o serviço não sobe e você só consegue ligar por `touchpad-tablet toggle`.
- `notify-send` (libnotify) — sem ele você não vê nenhuma mensagem de liga/desliga.

Veja `requirements.txt` para o equivalente via pip (numa distro sem os pacotes
de sistema; `PyGObject` por pip precisa de headers de gobject-introspection).

## Scripts

- `install.sh` — instala/atualiza os arquivos e o serviço `touchpad-tablet.service`
- `update.sh` — `git pull` (se houver remote) + `install.sh`
- `uninstall.sh` — remove serviço e binários (use `--purge` p/ apagar a config)
- `root_setup.sh` — parte root, roda uma vez

## Testes

```
python3 -m unittest discover -s tests -t tests -v
```

São `unittest` puro (sem pytest, sem hardware, sem `/dev/uinput`): cobrem a
classificação pinça vs rolagem, os sinais emitidos no wheel (inclusive o
`REL_HWHEEL` de sinal invertido) e o Ctrl travado durante a pinça. Os limites
conhecidos estão escritos como teste (`test_documented_limitation_*`).
`tests/fakepad.py` e `tests/gesturepad.py` continuam para rodar de ponta a
ponta no compositor real — o que o KWin faz com os eventos não é testável aqui.

## CLI

```
touchpad-tablet toggle       # liga/desliga (ou o atalho)
touchpad-tablet status
touchpad-tablet calibrate    # desliga e volta a área pro tamanho máximo (ajuste depois com 3 dedos)
touchpad-tablet reselect     # idem, mas já religa a mesa
```

Não existe mais "selecionar área arrastando" — a área só se ajusta pelo gesto de
3 dedos (a fase interativa do overlay ficou no código, `calib_overlay.py`, mas
nada mais escreve `mode: "select"`).

## Estrutura

```
src/touchpad-tablet          launcher fino (acha o pacote tt/ e chama
                             tt.tablet_daemon.main)
src/tt/*.py                  módulos (ver lista acima)
src/touchpad-tablet.old-backup  monolito antigo (backup, não é usado)
src/calib_overlay.py         sobreposição GTK3/X11 (guia da área ativa; só Wayland)
tests/test_gesture_scroll.py testes de verdade (sem hardware): pinça vs rolagem
tests/gesturepad.py          pad falso com cenário completo p/ E2E manual
tests/fakepad.py             pad falso com stroke repetido p/ E2E manual
requirements.txt             dependências de Python
```

Instalado: `~/.local/lib/touchpad-tablet/{tt/, calib_overlay.py}` +
shim `~/.local/bin/touchpad-tablet`.

## Notas

- Sem logout/login, o daemon usa `sg input` como ponte de permissão.
- Shift segurado é lido pelo próprio serve (teclados abertos em modo leitura);
  CapsLock via `/sys/class/leds/input*::capslock/brightness`.
- Logs do daemon: `$XDG_RUNTIME_DIR/touchpad-tablet/daemon.log` (e
  `overlay.log`). `TT_DEBUG=1` liga o despejo de eventos crus.
- **Outro touchpad** (não ELAN): edite `deviceName` em
  `~/.config/touchpad-tablet.json` com uma parte do nome do device (o `evdev`
  lista os nomes; o daemon ignora qualquer nome com "virtual"). Rodar
  `install.sh` **copia** `src/tt` para `~/.local/lib` — mudar o repo sem rodar
  `install.sh` de novo não muda nada no app que está rodando.
- Direção da rolagem vem do `NaturalScroll` do **KDE** (`kcminputrc`). Em
  GNOME e outros DE esse arquivo não existe: assume natural.
- Uma tela por vez: sem suporte a multi-monitor (a área é fração do retângulo
  do compositor). Em X11 o app funciona, só não mostra a sobreposição azul.
