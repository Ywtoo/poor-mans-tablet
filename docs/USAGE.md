# Usage guide

This guide contains the gesture, settings and permission details kept out of the
short README. The guide is bilingual; start with the section for your language.

## English

### Controls and gestures

- `Ctrl+Alt+Shift+T` toggles tablet mode by default. `Ctrl+Alt+Shift+R` restores
  the mapped area to the full screen. Both shortcuts can be changed in Settings.
- **Drawing:** hold the configured drawing key (Shift by default) while touching
  the pad, use CapsLock for continuous drawing, or tap twice and keep the second
  touch down. The left pad button remains a normal click-drag. During a stroke,
  extra contacts are ignored so a palm cannot start scrolling or zooming.
- **Right button while drawing:** holding the pad's right button sends `BTN_RIGHT`
  to the focused app. The app decides whether that erases or performs another
  right-button action. The old still-finger-plus-two-taps eraser gesture no
  longer exists; add the app's eraser key to the shortcut wheel if needed.
- **Scroll and zoom:** two fingers scroll vertically or horizontally. Each axis
  has its own sensitivity and optional key. The default Photoshop preset sends
  the vertical gesture to a vertical wheel and the horizontal gesture to a
  horizontal wheel with Ctrl. Pinch zoom sends Alt plus the wheel by default.
  Set the modifier and output axis to match the focused app.
- **Undo:** a quick three-finger tap sends Ctrl+Z by default.
- **Shortcut wheel:** hold one finger still in a touchpad corner and touch the
  centre with another. Slide the centre finger to a sector and lift it to send
  that item's shortcut. Lifting the corner finger first cancels. The wheel sends
  keys, not scroll events. Labels, shortcuts and order are editable; the default
  Photoshop preset includes X (swap colors), E (eraser), B (brush), I
  (eyedropper), C (crop), L (lasso) and M (marquee).
- **Move and resize the area:** keep one finger anchored in a corner. Spread or
  close the other two to resize; slide them together to move the mapped area.
  There is no drag-a-rectangle picker.
- **Tablet on/off:** keep two fingers fixed on one side of the pad and sweep a
  third vertically. The gesture works while tablet mode is off as well.
- **Emergency stop:** four fingers touching together end the tablet session.
  This gesture cannot respond if the session process has stopped reading input.

When drawing starts with Shift, contacts remain suppressed until all fingers are
lifted. With CapsLock or double-tap drawing, other contacts become available when
the drawing finger lifts.

### Settings window

The window has four tabs: **Gestures and shortcuts**, **Shortcut wheel**,
**Screen and device** and **About**. The power toggle and language selector stay
in the header, and **Save and apply** is available below every tab.

- **Gestures and shortcuts** edits the drawing, undo, zoom and power/reset
  shortcuts. The vertical and horizontal scroll controls have independent
  sensitivity sliders and output-axis selectors.
- **Shortcut wheel** edits each label and key. Use the up/down buttons to change
  sector order. The wheel starts with editable Photoshop-style shortcuts; the
  **Photoshop defaults** button restores the navigation bindings and wheel list.
- **Screen and device** shows the detected touchpad and screen. It lets you choose
  the device when auto-detection needs help and adjust the mapped screen area.
- **About** shows the installed version and checks GitHub Releases for updates.

CapsLock is reserved for continuous drawing; it is not a reassignable shortcut.
The language selector supports Portuguese and English and remembers the choice.

### Installing dependencies manually

`./scripts/setup.sh` checks runtime dependencies and offers to install missing
packages on supported Fedora/RHEL, Debian/Ubuntu and Arch systems. If you install
them yourself, use the matching command:

```sh
# Fedora / Nobara
sudo dnf install python3-evdev python3-xlib python3-gobject gtk3 libnotify python3-cairo
# Debian / Ubuntu
sudo apt install python3-evdev python3-xlib python3-gi gir1.2-gtk-3.0 python3-cairo python3-gi-cairo libnotify-bin
# Arch
sudo pacman -S python-evdev python-xlib python-gobject gtk3 python-cairo libnotify
```

In a Wayland session, setup checks for XWayland and offers to install it if it is
missing. It is not needed in an X11 session. Other distributions may need their
own package names and manual installation.

### Permissions, device access and files

The first setup runs `scripts/root_setup.sh` through `pkexec` if the user is not
already in the `input` group. That one-time root step enables and persists
`uinput`, adds the user to `input`, and sets access to `/dev/uinput`.
`scripts/setup.sh` is the wrapper: after the root step, it runs the user-side
`scripts/install.sh`. The `input` group grants programs running as that user
access to all input devices, including keyboards.

While tablet mode is on, the daemon exclusively grabs the physical pad with
`EVIOCGRAB`. Other desktop gestures and apps do not receive its multitouch
contacts until tablet mode is off. The app sends configured shortcuts to the
focused app, reads the system scroll direction and CapsLock state, and keeps its
settings in `~/.config/poor-mans-tablet.json`. Logs are under
`$XDG_RUNTIME_DIR/poor-mans-tablet/`. It uses no network or telemetry.

The transparent area guide needs an X server connection. On Wayland it uses
XWayland; without an X connection, the guide is unavailable but the tablet can
still run.

Use `poor-mans-tablet update` for a release install, or `./scripts/update.sh` for
a git checkout. `./scripts/uninstall.sh` removes the app and service;
`./scripts/uninstall.sh --purge` also removes the configuration. The uninstall
script leaves the one-time root setup in place and explains how to undo it.

## Português

### Atalhos e gestos

- Por padrão, `Ctrl+Alt+Shift+T` liga ou desliga a mesa. `Ctrl+Alt+Shift+R`
  restaura a área mapeada para a tela toda. Os dois atalhos podem ser alterados.
- **Desenho:** segure a tecla configurada (Shift por padrão) enquanto toca no
  pad, use CapsLock para desenhar continuamente ou dê dois toques e mantenha o
  segundo encostado. O botão esquerdo do pad continua sendo um clique-arraste
  normal. Durante o traço, contatos extras são ignorados para a palma não iniciar
  rolagem ou zoom.
- **Botão direito durante o desenho:** segurar o botão direito do pad envia
  `BTN_RIGHT` ao aplicativo em foco. O aplicativo decide se apaga ou executa outra
  ação de botão direito. O antigo gesto de um dedo parado mais dois toques para
  alternar a borracha não existe mais; se quiser, adicione a tecla da borracha à
  roda de atalhos.
- **Rolagem e zoom:** dois dedos rolam na vertical ou na horizontal. Cada eixo
  tem sensibilidade própria e tecla opcional. O padrão Photoshop envia o gesto
  vertical para a roda vertical e o gesto horizontal para a roda horizontal com
  Ctrl. A pinça envia Alt mais roda por padrão. Ajuste o modificador e o eixo de
  saída conforme o aplicativo em foco.
- **Desfazer:** um toque rápido com três dedos envia Ctrl+Z por padrão.
- **Roda de atalhos:** mantenha um dedo parado em um canto do touchpad e encoste
  outro no centro. Deslize o dedo do centro até um setor e levante-o para enviar
  aquele atalho. Se levantar primeiro o dedo do canto, a seleção é cancelada. A
  roda envia teclas, não eventos de rolagem. Rótulos, atalhos e ordem são
  editáveis; o padrão Photoshop inclui X (trocar cores), E (borracha), B
  (pincel), I (conta-gotas), C (recortar), L (laço) e M (área de seleção).
- **Mover e redimensionar a área:** mantenha um dedo preso em um canto. Afaste ou
  aproxime os outros dois para redimensionar; deslize-os juntos para mover a área
  mapeada. Não existe seletor que desenha um retângulo.
- **Ligar/desligar a mesa:** mantenha dois dedos fixos em uma lateral do pad e
  deslize um terceiro na vertical. O gesto também funciona com a mesa desligada.
- **Desligamento de emergência:** quatro dedos encostando juntos encerram a
  sessão da mesa. O gesto não responde se o processo da sessão parar de ler as
  entradas.

Quando o desenho começa com Shift, os contatos ficam bloqueados até todos os
dedos levantarem. Com CapsLock ou desenho por dois toques, os outros contatos
voltam a ser reconhecidos assim que o dedo que desenha levanta.

### Janela de configurações

A janela tem quatro abas: **Gestos e atalhos**, **Roda de atalhos**, **Tela e
dispositivo** e **Sobre**. O botão de ligar/desligar e o seletor de idioma ficam
no topo; **Salvar e aplicar** aparece abaixo de todas as abas.

- **Gestos e atalhos** edita as teclas de desenho, desfazer, zoom e ligar/resetar.
  Os controles de rolagem vertical e horizontal têm sliders de sensibilidade e
  seletores de eixo independentes.
- **Roda de atalhos** permite editar rótulos e teclas. Use as setas para mudar a
  ordem dos setores. A roda começa com atalhos editáveis no estilo Photoshop; o
  botão **Padrão Photoshop** restaura as teclas de navegação e a lista da roda.
- **Tela e dispositivo** mostra o touchpad e a tela detectados. Permite escolher
  o dispositivo se a detecção automática precisar de ajuda e ajustar a área
  mapeada.
- **Sobre** mostra a versão instalada e verifica atualizações nas releases do
  GitHub.

CapsLock fica reservado para desenho contínuo e não pode ser reconfigurado. O
seletor de idioma oferece português e inglês e lembra a escolha.

### Instalar dependências manualmente

`./scripts/setup.sh` verifica as dependências e oferece instalar pacotes ausentes
nas distribuições Fedora/RHEL, Debian/Ubuntu e Arch. Se preferir instalá-los
manualmente, use o comando correspondente:

```sh
# Fedora / Nobara
sudo dnf install python3-evdev python3-xlib python3-gobject gtk3 libnotify python3-cairo
# Debian / Ubuntu
sudo apt install python3-evdev python3-xlib python3-gi gir1.2-gtk-3.0 python3-cairo python3-gi-cairo libnotify-bin
# Arch
sudo pacman -S python-evdev python-xlib python-gobject gtk3 python-cairo libnotify
```

Em uma sessão Wayland, o setup verifica se há XWayland e oferece instalá-lo caso
esteja faltando. Ele não é necessário em uma sessão X11. Outras distribuições
podem usar nomes de pacotes diferentes e exigir instalação manual.

### Permissões, acesso ao dispositivo e arquivos

Na primeira instalação, se o usuário ainda não estiver no grupo `input`, o setup
executa `scripts/root_setup.sh` via `pkexec`. Esse passo único de root ativa e
persiste o `uinput`, adiciona o usuário ao grupo `input` e libera o acesso a
`/dev/uinput`. O `scripts/setup.sh` é o atalho que chama esse passo e depois
executa o `scripts/install.sh` como usuário. O grupo `input` permite que programas
rodando como esse usuário acessem todos os dispositivos de entrada, inclusive os
teclados.

Com a mesa ligada, o daemon segura o pad físico em modo exclusivo com
`EVIOCGRAB`. Gestos do desktop e outros aplicativos não recebem os contatos
multitouch até a mesa desligar. O app envia os atalhos configurados ao aplicativo
em foco, lê a direção de rolagem do sistema e o estado do CapsLock, e guarda as
configurações em `~/.config/poor-mans-tablet.json`. Os logs ficam em
`$XDG_RUNTIME_DIR/poor-mans-tablet/`. O app não usa rede nem telemetria.

A guia transparente de área precisa de uma conexão com servidor X. No Wayland,
ela usa o XWayland; sem conexão X, a guia não aparece, mas a mesa ainda funciona.

Use `poor-mans-tablet update` para uma instalação por release ou
`./scripts/update.sh` para um checkout git. O `./scripts/uninstall.sh` remove o
app e o serviço; `./scripts/uninstall.sh --purge` também apaga as configurações.
O desinstalador mantém a configuração root inicial e explica como desfazê-la.
