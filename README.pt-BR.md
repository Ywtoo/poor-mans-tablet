# poor-mans-tablet — versão em português

Versão em inglês (para publicação): [README.md](README.md)

Uma Wacom de pobre, feita com o touchpad que você já tem. Um atalho liga e o
touchpad do notebook vira **mesa digitalizadora**: o pad inteiro mapeia um
retângulo da tela com **posição absoluta**, apresentado ao sistema como um
ponteiro com botões de mouse. Desenhar, apagar, rolar, dar zoom de pinça e
desfazer sem tirar a mão do pad.

*Sem qualquer vínculo ou endosso da Wacom. Wacom é marca registrada da Wacom
Co., Ltd. — aqui o nome é sobre a ideia, não sobre a marca.*

É um daemon de userspace — sem módulo de kernel, sem patch no compositor, sem
fork do libinput. Suas configurações de `deviceName`/`NaturalScroll` são
respeitadas.

## Como usar

- `Ctrl+Alt+Shift+T` liga/desliga (daemon residente lê os teclados via evdev;
  também há D-Bus `dev.gabriel.poormans` → `Toggle` se preferir atalho do
  sistema).
- `Ctrl+Alt+Shift+R` reseta a área mapeada (volta ao tamanho máximo).
- Não existe "arrastar retângulo" para escolher a área: ela vem de
  `~/.config/poor-mans-tablet.json` e se ajusta **pelo gesto de 3 dedos com
  âncora no canto** do pad (tamanho e posição, proporção física do pad travada).
- Com a mesa ON o touchpad físico para de responder: o daemon segura o pad em
  modo exclusivo (`EVIOCGRAB`) para o libinput não brigar com os gestos.
- A guia azul da área é uma janela X11 comum: aparece numa sessão X11 e no
  Wayland via XWayland. Numa sessão sem servidor X nenhum não há guia (o daemon
  desiste depois de 3 quedas e a mesa continua funcionando).

No modo mesa:

| Ação | Efeito |
|---|---|
| 1 dedo deslizando | **move o ponteiro do mouse** (o cursor nunca some, nem no meio do traço) |
| **botão esquerdo do pad** + dedo | **clique-arraste normal** (janela, seleção de texto) — NÃO desenha |
| **2 toques rápidos** e segurar o dedo no 2º | desenha enquanto o dedo ficar em cima |
| segurar o **Shift** (como para fazer maiúscula) | enquanto segurado, qualquer toque desenha direto; soltou, para. **CapsLock ON** faz o mesmo em modo contínuo |
| **1 dedo parado + o outro dando 2 toques rápidos** | alterna o **MODO BORRACHA** (escrever ↔ apagar, persistente; notificação avisa). No modo borracha, tudo que você desenha apaga |
| **botão direito do pad** + dedo | **apagar momentâneo**: arraste com o botão direito = borracha enquanto o dedo estiver em cima (só em app que apaga com botão direito; Krita/GIMP no modo lápis ignoram) |
| **2 dedos arrastando juntos** | **rola a página** (mesma direção do sistema: dedo descendo = página pra baixo; vertical e horizontal) |
| **2 dedos afastando/juntando** | **zoom** — o próprio daemon aperta o Ctrl, sua mão nunca sai do pad. Dá zoom onde Ctrl+roda dá zoom (navegador, PDF, Krita) |
| 3 dedos: **1 parado num dos 4 cantos + os outros 2 afastando/juntando** | redimensiona a área mapeada (o dedo do canto só habilita o gesto; quem manda são os 2 que se movem) |
| 3 dedos: **âncora no canto + os outros 2 deslizando juntos** | move a área mapeada |
| **toque rápido com 3 dedos** | **desfazer** (envia Ctrl+Z pro app focado) |
| **2 dedos na mesma lateral (esq. ou dir.) + 3º descendo/subendo** | liga/desliga a mesa (funciona até com ela desligada; os 2 da lateral podem tremer) |
| 4 dedos | desliga (saída de emergência) |

## Compatibilidade e requisitos

Uma máquina só rodou isso até hoje: **KDE Plasma 6 / Wayland**, uma tela,
touchpad ELAN I2C (`Elan Touchpad`), Nobara/Fedora. A lista separa o que o código
faz do que ninguém olhou ainda.

**Do que o projeto não depende:**

- **Touchpad**: qualquer pad com protocolo B que reporte ferramentas de dedo é
  achado automaticamente — sem editar config. Telas de toque, teclados e os
  nodes virtuais do próprio app são ignorados. Se a detecção escolher o node
  errado, ponha `deviceName` com uma parte do nome (o log lista o que foi visto).
- **Apps de desenho**: é um ponteiro comum, então aceita o que aceita mouse. Não
  envia pressão/distância, então curvas de pressão do Krita/Inkscape precisam
  ignorar "caneta" ou usar pincel tamanho mouse.
- **Desktop**: atalho, gestos e roda independem do DE — falam com o kernel, não
  com o compositor. A guia azul é uma janela X11 comum (GTK3 + extensão SHAPE):
  aparece em sessão X11 e no Wayland via XWayland. Sem servidor X não há guia, e
  o daemon para de tentar depois de 3 quedas.
- **Direção da rolagem** vem da sua configuração: `NaturalScroll` por device do
  KDE (`kcminputrc`), senão GNOME/GSettings
  (`org.gnome.desktop.peripherals.touchpad natural-scroll`), senão natural.

**O que não foi testado em lugar nenhum além desta máquina:**

- **Multi-monitor**: nunca tentado. A área é fração de UMA tela e o tamanho vem
  da janela raiz do X11 — o código não trata um segundo monitor.
- **Outros compositores/DEs**: a leitura de rolagem do GNOME/Cinnamon está
  escrita mas nunca foi vista rodando; desktops wlroots e o comportamento
  "sempre no topo" da guia em outro gerenciador de janelas não são verificados.
- **Outro hardware de pad**: a detecção é por capacidade e os pads falsos de
  `tests/` exercitam o parser, mas nenhum segundo touchpad físico rodou isto.

- Pacotes: `python3-evdev` (obrigatório — lê o pad e cria os devices uinput),
  `python3-xlib` (tamanho da tela; sem ele o mapeamento cai no chute 1920x1080 e
  o cursor fica desalinhado), PyGObject + GTK3 (os typelibs
  `Gtk-3.0`/`GdkX11-3.0`: serviço `run` residente e sobreposição), `libnotify`
  (`notify-send`; sem ele você não vê nenhuma mensagem). Veja `requirements.txt`
  para os equivalentes via pip.

## Instalação

```
git clone <URL deste repositório> && cd poor-mans-tablet

# Fedora / Nobara
sudo dnf install python3-evdev python3-xlib python3-gobject gtk3 libnotify
# Debian / Ubuntu
sudo apt install python3-evdev python3-xlib python3-gi gir1.2-gtk-3.0 libnotify-bin
# Arch
sudo pacman -S python-evdev python-xlib python-gobject gtk3 libnotify

pkexec ./root_setup.sh      # uma vez: módulo uinput + grupo input + /dev/uinput
./install.sh                # pacote em ~/.local/lib, shim em ~/.local/bin, serviço
```

`root_setup.sh` carrega e persiste o módulo `uinput`, te coloca no grupo `input`
e libera `/dev/uinput`. O grupo só vale no próximo login — até lá o `install.sh`
liga o serviço por `sg input`, então funciona imediatamente. O `install.sh` avisa
qual dependência falta em vez de instalar pela metade.

Depois: `poor-mans-tablet toggle`, ou `Ctrl+Alt+Shift+T` com o serviço de usuário
rodando (`systemctl --user status poor-mans-tablet`).

Para remover: `./uninstall.sh` (`--purge` apaga a config também). Ele de propósito
não desfaz a parte root — imprime como desfazer.

## Como funciona (gestos + módulos)

O protocolo MT do kernel (protocolo B) reporta cada dedo num "slot" separado
(`ABS_MT_SLOT` + `TRACKING_ID` + `POSITION_X/Y`). O libinput só entende
rolagem/tap/etc. — o conjunto de gestos dele é fixo no código, não dá para
adicionar gestos personalizados por fora; por isso o daemon lê os eventos
**crus** e calcula tudo diretamente: rolagem = movimento do centroide de 2 dedos;
redimensionar/mover a área = com 3 dedos, o dedo parado dentro da zona de um dos
4 cantos funciona como âncora (só habilita o gesto) e os **2 dedos que se movem**
ditam tudo: a distância entre eles escala a área e o ponto médio deles desloca a
área. Liga/desliga = checagem a cada frame, sem máquina de estados: com 3 dedos
em contato, se 2 estão na banda lateral (35% junto da esquerda OU da direita —
podem tremer) e o terceiro varreu ≥35% da altura a contar de onde encostou (em
até 2,5 s), dispara.

A saída são três dispositivos virtuais uinput:

- **`PoorMans-Tablet-Virtual`** — o ponteiro absoluto: `ABS_X/Y` (0..32767,
  `resolution=160`) + `BTN_LEFT/BTN_RIGHT/BTN_MIDDLE`. Desenhar é mover com
  `BTN_LEFT` pressionado; apagar momentâneo é mover com `BTN_RIGHT`. **Não** usa
  mais as ferramentas de caneta (`BTN_TOOL_PEN/RUBBER/MOUSE`,
  `ABS_PRESSURE/DISTANCE`): sair e re-entrar em proximidade dessas ferramentas
  era o que fazia o KWin apagar o cursor visível no meio do traço.
- **`PoorMans-Tablet-Scroll`** — só `REL_WHEEL`/`REL_HWHEEL` (+`_HI_RES`, 120
  unidades por clique) para rolagem e para a pinça.
- **`PoorMans-Tablet-Keys`** — um teclado que aperta Ctrl+Z no toque de 3 dedos e
  segura o **Ctrl** durante a pinça.

Tudo dispositivo virtual: nada é injetado em processo de outro app.

A pinça é Ctrl+roda **sintetizado pelo daemon** — suas mãos não saem do pad, você
nunca aperta nada. O Ctrl é travado antes da primeira roda, fica segurado o gesto
inteiro e é solto em `reset()`/`close()`; a pausa de ~35 ms entre travar o Ctrl e a
primeira roda existe porque o cliente Wayland recebe o estado dos modificadores por um
evento assíncrono (`wl_keyboard.modifiers`), e na máquina onde isto foi escrito uma
roda mandada no mesmo instante ainda era lida como rolagem comum. O limite honesto é o
mecanismo: o zoom acontece onde Ctrl+roda dá zoom, e só ali.

Pinça e rolagem são os mesmos 2 dedos, então o classificador decide **a cada
frame** com janelas curtas que decaem: fluxo líquido com sinal do spread
dominando → zoom; movimento do centroide dominando → rolagem. A decisão usa uma
cópia passa-baixa dos sinais (o treme-treme se cancela porque a janela do spread
é assinada); a saída da rolagem continua com os deltas crus, então o travel de
rolagem ajustado não muda por acidente.

O código é modular (pacote `tt`): `devices/` é tudo que fala com o kernel,
`gestures/` é tudo que decide o que um quadro de dedos significa, e a raiz é tudo
que é processo.

- `tt/cli.py` — os comandos: ligar/desligar, resetar a área, iniciar o filho `serve`
- `tt/service.py` — o serviço residente: atalhos de teclado, o vigia do pad quando a
  mesa está OFF e a interface D-Bus
- `tt/tablet.py` — o laço `serve`: grab do pad e entrega de cada quadro de dedos aos
  módulos de gesto
- `tt/settings.py` — settings, caminhos, notify, pid/calib, CapsLock
- `tt/geometry.py` — matemática da área com a proporção física do pad
- `tt/devices/detect.py` — acha o touchpad pelas capacidades (com `deviceName` de
  override), as faixas dos eixos, o tamanho da tela e o tipo de sessão
- `tt/devices/fingers.py` — parser do protocolo B (slot/tracking id/posição) que gera
  os quadros de dedos ao vivo (serve e watcher)
- `tt/devices/pointer.py` — o que move na tela: uinput de ponteiro absoluto;
  `draw_frame()` é mover com o botão esquerdo pressionado, `cursor_frame()` é mover
  sozinho ou arrastar como clique
- `tt/devices/wheel_keys.py` — uinput de roda (rolagem + zoom da pinça) e de teclado
  (Ctrl+Z), e a leitura da direção de rolagem do sistema
- `tt/gestures/draw.py` — toque/traço/botões/modo borracha (1–2 dedos)
- `tt/gestures/scroll.py` — rolagem de 2 dedos **e** pinça de zoom
- `tt/gestures/resize_area.py` — redimensiona/move a área: 1 âncora no canto + 2 que
  se movem
- `tt/gestures/undo.py` — toque rápido de 3 dedos = Ctrl+Z
- `tt/gestures/power_toggle.py` — banda lateral + varredura vertical = liga/desliga
- `tt/ui/overlay.py` — o processo da guia de área (spawn + política de reinício)

## Testes

```
python3 -m unittest discover -s tests -t tests -v
```

`unittest` puro, 83 testes, sem pytest, sem hardware, sem `/dev/uinput` — cada
módulo de gesto é coberto por decisões, não por capturas de tela:

- `tests/test_gestures_scroll.py` — pinça vs rolagem em formas reais de traço, os
  sinais emitidos no wheel (inclusive `REL_HWHEEL`, que conta ao contrário no ABI
  do kernel), a ordem do Ctrl travado, detecção do touchpad com devices falsos e
  a origem da direção de rolagem.
- `tests/test_gestures_draw.py` — toque puro e botão puro continuam apontando/
  clicando, a janela do "2 toques e segura", Shift e CapsLock como gatilhos de
  desenho, a borracha momentânea do botão direito e o episódio dedo-parado +
  2 toques que liga o modo borracha.
- `tests/test_gestures_three_finger.py` — a porta da âncora (sem canto, sem
  redimensionamento), os 2 que se movem aumentando a área com a proporção do pad
  intacta, deslizando = área movida, âncora que anda sem arrastar nada, o piso de
  tamanho mínimo, o re-baseline depois de trocar tracking id, um commit por
  gesto; o toque de desfazer (rápido dispara, segurado ou varrido não); o
  liga/desliga (dispara, fica indeciso, ou é rejeitado quando os 2 dedos estão em
  laterais opostas).
- `tests/test_devices_and_overlay.py` — mapeamento pad → tela, clamp, inversão de
  eixo, as bordas de botão e os eventos de posição por frame do ponteiro, o
  parsing dos slots do protocolo B, a matemática da área e o spawn da guia em X11
  tanto quanto no Wayland, com reinício limitado.

Limites conhecidos estão escritos como teste (`test_documented_limitation_*`).
Nada disso pode afirmar o que o KWin, o GTK ou um app fazem com os eventos — essa
parte é o que `tests/fakepad.py` e `tests/gesturepad.py` fazem, à mão, num
compositor real.

## CLI

```
poor-mans-tablet toggle       # liga/desliga (ou o atalho)
poor-mans-tablet status
poor-mans-tablet calibrate    # desliga e volta a área pro tamanho máximo (ajuste depois com 3 dedos)
poor-mans-tablet reselect     # idem, mas já religa a mesa
```

Não existe mais "selecionar área arrastando" — a área só se ajusta pelo gesto de
3 dedos (a fase interativa do overlay ficou no código, `calib_overlay.py`, mas
nada mais escreve `mode: "select"`). `status` sai com código 1 quando a mesa está
desligada, igual a `systemctl is-active`.

## Scripts

- `install.sh` — instala/atualiza os arquivos e o serviço `poor-mans-tablet.service`
- `update.sh` — `git pull` (se houver remote) + `install.sh`
- `uninstall.sh` — remove serviço e binários (use `--purge` p/ apagar a config)
- `root_setup.sh` — parte root, roda uma vez

## Estrutura

```
src/poor-mans-tablet              launcher fino (acha o pacote tt/ e chama tt.cli.main)
src/calib_overlay.py              guia GTK3/X11 da área ativa
src/tt/cli.py                     comandos: liga/desliga, reset de área, spawn do serve
src/tt/service.py                 serviço residente: atalhos, vigia com mesa OFF, D-Bus
src/tt/tablet.py                  o laço serve: quadros de dedos -> módulos de gesto
src/tt/settings.py                config, caminhos, notify
src/tt/geometry.py                matemática da área
src/tt/devices/                   o que fala com o kernel: detect, fingers, pointer, wheel_keys
src/tt/gestures/                  as decisões: draw, scroll, resize_area, undo, power_toggle
src/tt/ui/overlay.py              processo da guia (spawn + política de reinício)
tests/test_gestures_scroll.py     rolagem de 2 dedos e pinça de zoom
tests/test_gestures_draw.py       decisões de 1-2 dedos: apontar / clicar / desenhar / apagar
tests/test_gestures_three_finger.py  redimensionar+movimento da área, desfazer, on/off
tests/test_devices_and_overlay.py mapeamento, botões, parser MT, detecção do pad, guia
tests/gesturepad.py               pad falso com cenário completo p/ E2E manual
tests/fakepad.py                  pad falso com stroke repetido p/ E2E manual
requirements.txt                  dependências de Python
docs/ARCHITECTURE.md              notas de arquitetura (inglês)
```

Instalado: `~/.local/lib/poor-mans-tablet/{tt/, calib_overlay.py}` +
shim `~/.local/bin/poor-mans-tablet`.

## Notas

- Sem logout/login, o daemon usa `sg input` como ponte de permissão.
- Shift segurado é lido pelo próprio serve (teclados abertos em modo leitura);
  CapsLock via `/sys/class/leds/input*::capslock/brightness`.
- Logs do daemon: `$XDG_RUNTIME_DIR/poor-mans-tablet/daemon.log` (e
  `overlay.log`). `TT_DEBUG=1` liga o despejo de eventos crus.
- `install.sh` **copia** `src/tt` para `~/.local/lib` — mudar o repo sem rodar
  `install.sh` de novo não muda nada no app que está rodando.
- A área mapeada fica no config (`screen`), então sobrevive ao reboot e dá para
  editar na mão.

## Licença

MIT — veja [LICENSE](LICENSE). Copyright (c) 2026 Gabriel Nascimento.
