# Arquitetura touchpad-tablet

```
┌─────────────────────────────  usuário (systemd --user)  ─────────────────────────────┐
│                                                                                       │
│  touchpad-tablet run  (residente, serviço touchpad-tablet.service)                     │
│   ├─ keyboard_watch_loop: lê teclados via evdev (sem grab) → Ctrl+Alt+Shift+T = toggle  │
│   │                                    Ctrl+Alt+Shift+R = religa com a área resetada    │
│   ├─ pad_gesture_watch_loop: mesa OFF, 2 dedos na lateral + varredura vertical = liga    │
│   ├─ D-Bus dev.gabriel.touchpadtablet /Toggle /Status (alternativa p/ atalho do sistema)   │
│   └─ toggle(): mata OU inicia `... serve` (via sg input até o grupo valer)              │
│                                                                                       │
│  touchpad-tablet serve  (child enquanto ativo; PID em RUN_DIR/tablet.pid)             │
│   ├─ acha o pad pelas capacidades (ABS_MT X+Y + ferramentas de dedo; ignora tela      │
│   │   de toque/teclado/nodes "virtual"). deviceName do config é só override           │
│   ├─ EVIOCGRAB exclusivo no /dev/input/eventN do pad (o touchpad físico congela)      │
│   ├─ laço select([pad, teclados...], 1 s) → a cada SYN_REPORT decide pelos dedos vivos│
│   │    0-2 dedos → Drawing.frame (+ Scroll.frame se exatamente 2 e não em episódio   │
│   │                de borracha) · ResizeMoveArea.frame · Undo.on_finger_count          │
│   │    3 dedos   → Drawing.on_three_fingers, Scroll.reset, Undo, PowerToggle           │
│   │                (dispara | pendente → ResizeMoveArea.hold | senão frame)            │
│   │    4+ dedos  → desliga (saída de emergência)                                       │
│   ├─ ponteiro uinput "Touchpad-Tablet-Virtual": ABS_X/Y (0..32767, resolution 160)     │
│   │    + BTN_LEFT/RIGHT/MIDDLE. Desenhar = mover com BTN_LEFT; apagar momentâneo =     │
│   │    mover com BTN_RIGHT. Sem BTN_TOOL_PEN/RUBBER/MOUSE nem ABS_PRESSURE/DISTANCE.   │
│   ├─ roda uinput "Touchpad-Tablet-Scroll": REL_WHEEL/REL_HWHEEL (+_HI_RES, 120/detent) │
│   ├─ teclado uinput "Touchpad-Tablet-Keys": KEY_LEFTCTRL + KEY_Z (Ctrl+Z e Ctrl+roda)  │
│   └─ escreve RUN_DIR/calib.json ({mode, screen, live}) p/ a sobreposição               │
│                                                                                       │
│  calib_overlay.py  (child do serve, só no Wayland)                                     │
│   └─ GTK3 + GdkX11 + Xlib (extensão shape) — janela sem decorations, camada de         │
│      fundo, click-through pelo shape region; poll calib.json → borda da área ativa,    │
│      minimapa e ponto ao vivo. O modo "select" interativo ainda existe no arquivo,     │
│      mas nada escreve mode:"select", então hoje a área só se ajusta pelo gesto de       │
│      3 dedos. Em X11 o overlay nem é iniciado.                                        │
└───────────────────────────────────────────────────────────────────────────────────────┘
```

Cadeia de entrada: kernel evdev → libinput → KWin (Wayland) → qualquer app, como um
ponteiro absoluto comum. Não há pressão: os apps que só desenham com caneta precisam
estar configurados para desenhar com o mouse (Krita: desenhar com o ponteiro de seta;
GIMP: ferramenta pintar no clique).

Por que **não** é mais um device de caneta: com as ferramentas `BTN_TOOL_*` o daemon
precisa tirar a caneta de proximidade ao levantar o dedo, e o KWin só repinta o cursor
num novo evento de posição — na prática o sistema sumia com o cursor entre um traço e
outro. Um ponteiro absoluto que nunca sai de proximidade resolve isso; o custo é perder
pressão e os atalhos de borracha por ferramenta.

Por que a pinça espera ~35 ms antes da primeira roda: o cliente Wayland recebe o estado
de modificadores por `wl_keyboard.modifiers`, que é assíncrono. Mandando Ctrl+roda no
mesmo instante, o app ainda vê a roda como rolagem simples — em navegador/PDF isso é
zero zoom. O Ctrl fica segurado o gesto inteiro e é solto no `reset()`/`close()`.

Requisitos: `python3-evdev`, `python3-xlib` (resolução da tela), PyGObject + GTK3
(typelibs `Gtk-3.0`/`GdkX11-3.0`; serviço e sobreposição), `libnotify`/`notify-send`,
`sg` do shadow-utils (o `install.sh` resolve pelo PATH, não chumba a path), e o grupo
`input` + acesso a `/dev/uinput`. O `root_setup.sh` faz a parte root uma vez:
`modprobe uinput` + `/etc/modules-load.d/touchpad-tablet.conf` (sem o módulo carregado
não existe device virtual nenhum), `usermod -aG input` e a rule
`99-uinput-tablet.rules`. O `install.sh` confere `evdev` e avisa dos outros; nada disso
é empacotado (sem venv: usa o Python do sistema).

Direção da rolagem: `_natural_scroll()` lê o `NaturalScroll` **da seção do próprio pad**
em `kcminputrc` (formato `[Libinput][bustype][vendor][product]Nome`), ignorando a seção
dos nossos nodes virtuais; se o KDE não respondeu, tenta `gsettings`
(GNOME/Cinnamon); se nada respondeu, natural. O `SyntheticInput` recebe o nome do pad
escolhido exatamente para essa consulta.
