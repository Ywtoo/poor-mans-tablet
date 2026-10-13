# touchpad-tablet

Transforma o touchpad (ELAN) em **mesa digitalizadora** no KDE Plasma 6 /
Wayland: uma área do pad (ou o pad inteiro) mapeia a tela inteira com
posicionamento absoluto — dá pra desenhar no Krita/GIMP com o dedo.

## Como funciona

- `Ctrl+Alt+Shift+T` liga/desliga (o daemon residente monitora o teclado via
  evdev e também expõe D-Bus `dev.gabriel.touchpadtablet` → método `Toggle`).
- Ao ligar sem calibração: sobreposição na tela pede **2 toques** no pad
  (canto sup-esq e inf-dir da área útil). A área fica salva em
  `~/.config/touchpad-tablet.json`.
- Enquanto ativo: borda ciano + minimapa do pad com a área e o dedo, via
  sobreposição gtk4-layer-shell (não rouba cliques).
- Internamente: o daemon captura os eventos MT do pad (EVIOCGRAB exclusivo) e
  recria uma caneta uinput (BTN_TOOL_PEN + ABS_X/Y/PRESSURE/DISTANCE com
  resolução) que o libinput classifica como *tablet* → KWin trata como mesa.
- **3 dedos no pad** = desliga imediatamente (saída de emergência).

## Instalação

```
sudo dnf install python3-evdev        # dependencia
pkexec ./root_setup.sh                # uma vez: grupo input + uinput (depois: logout/login)
./install.sh                          # copia p/ ~/.local/bin + serviço systemd do usuário
```

## Uso

```
touchpad-tablet toggle       # liga/desliga (ou o atalho)
touchpad-tablet status
touchpad-tablet calibrate    # força recalibração visual no próximo liga
```

## Config `~/.config/touchpad-tablet.json`

- `deviceName`: substring do nome do touchpad (minúsculas)
- `region`: frações 0..1 do pad `{x0,y0,x1,y1}` (pad inteiro = 0,0,1,1)
- `invertX` / `invertY`: espelhar eixos
- `calibrated`: pula a calibração visual se true

## Estrutura

```
src/touchpad-tablet    daemon/cli (run | serve | toggle | status | calibrate)
src/calib_overlay.py   sobreposição GTK4 + layer-shell
install.sh             instalação lado usuário
root_setup.sh          uma vez como root
```

## Notas

- Sem logout/login, o daemon usa `sg input` como ponte de permissão.
- A calibração é feita **com o mouse livre** p/ fechar apps; o toque no pad é
  lido direto pelo daemon (ele está com o pad grabado nessa fase).
