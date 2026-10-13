# Arquitetura touchpad-tablet

```
┌─────────────────────────────  usuário (systemd --user)  ─────────────────────────────┐
│                                                                                       │
│  touchpad-tablet run  (residente, serviço touchpad-tablet.service)                     │
│   ├─ keyboard_watch_loop: lê teclados via evdev (sem grab) → Ctrl+Alt+Shift+T = toggle │
│   ├─ D-Bus dev.gabriel.touchpadtablet /Toggle (alternativa p/ atalho do sistema)         │
│   └─ toggle(): mata OU inicia `... serve` (via sg input até o grupo valer)             │
│                                                                                       │
│  touchpad-tablet serve  (child enquanto ativo)                                        │
│   ├─ acha o pad pelo deviceName (ABS_MT_POSITION_X presente)                          │
│   ├─ EVIOCGRAB exclusivo no /dev/input/eventN do pad (cursor normal congela)          │
│   ├─ fase calib: 2 toques → region (frações 0..1) salva no config                     │
│   ├─ fase tablet: eventos MT → uinput caneta "Touchpad-Tablet-Virtual"                │
│   │    (BTN_TOOL_PEN/TOUCH/STYLUS + ABS_X/Y/PRESSURE/DISTANCE, resolução>0!)          │
│   └─ escreve RUN_DIR/calib.json p/ a sobreposição                                     │
│                                                                                       │
│  calib_overlay.py  (child do serve)                                                   │
│   └─ GTK4 + gtk4-layer-shell (namespace Gtk4LayerShell), camada OVERLAY,              │
│      keyboard-mode NONE, can_target False → nunca rouba cliques                       │
│      poll calib.json: modo calib (cruz + cantos) | modo tablet (borda + minimapa)     │
└───────────────────────────────────────────────────────────────────────────────────────┘

Cadeia de entrada: kernel evdev → libinput → KWin Wayland (tablet-v2) → qualquer app
(como uma mesa digitalizadora real; apps de desenho usam pressão, os demais só posição).

Por que uinput precisa de resolução != 0 nos eixos: o libinput classifica como "tablet"
apenas dispositivos ABS_X/Y com BTN_TOOL_PEN e resolução válida; com resolution=0 ele
imprime "missing tablet capabilities: resolution. Ignoring this device." e o KWin nem vê
a caneta (bug que travava tudo antes).

Requisitos: python3-evdev, gtk4 + gir typelib Gtk4LayerShell, grupo input (+ regra udev
p/ /dev/uinput) — root_setup.sh faz a parte root uma vez.
```
