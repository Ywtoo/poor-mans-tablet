# 🚀 poor-mans-tablet

Transforma o **touchpad** de um notebook Linux em uma **mesa digitalizadora**:
posição absoluta sobre um retângulo da tela, com rolagem de 2 dedos, zoom de
pinça, traço desenhado à mão e desfazer — no **Wayland ou no X11**, sem comprar
uma mesa.

<p align="center">
  <a href="https://github.com/Ywtoo/poor-mans-tablet/releases"><img src="https://img.shields.io/github/v/release/Ywtoo/poor-mans-tablet?style=flat-square" alt="Release"></a>
  <img src="https://img.shields.io/badge/status-beta-orange?style=flat-square" alt="Status: beta">
  <img src="https://img.shields.io/github/license/Ywtoo/poor-mans-tablet?style=flat-square" alt="Licença">
  <img src="https://img.shields.io/badge/python-3-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3">
  <img src="https://img.shields.io/badge/platform-Linux%20(Wayland%20%2B%20X11)-blue?style=flat-square" alt="Linux">
</p>

<p align="center">🇺🇸 Read in English → <a href="README.md">README.md</a></p>

## Por que isto existe

Eu estudava pelo notebook e queria fazer anotações à mão, mas o mouse é péssimo
para isso. Olhando para o touchpad, fui procurar a posição absoluta crua do dedo.
No Windows, não consegui acessar isso sem escrever um driver; no Linux, o kernel
já expõe esses dados pelo evdev. Mudei de sistema e fiz isto — uma Wacom de
pobre, com o touchpad que já está embaixo das suas mãos.

**Beta.** Os gestos estão todos prontos e isto é meu uso diário, mas só rodou em
uma máquina: o que falta agora são testadores com outros touchpads e outros
desktops.

*Sem qualquer vínculo ou endosso da Wacom. Wacom é marca registrada da Wacom Co.,
Ltd. — o nome é sobre a ideia, não sobre a marca.*

## Os gestos

Um atalho troca o pad entre touchpad normal e mesa. No modo mesa:

| Prévia | Gesto | Ação / atalho |
|---|---|---|
| <img src="docs/assets/gestures/animated/draw.gif" width="84" height="48" alt="Um dedo desenhando um traço livre"> | **1 dedo** + tecla de desenho, **CapsLock ON** ou **2 toques** (segurando o segundo) | Desenhar; a tecla é configurável. O botão esquerdo continua sendo um clique-arraste normal. |
| <img src="docs/assets/gestures/animated/scroll-vertical.gif" width="84" height="48" alt="Dois dedos deslizando para cima e para baixo"> | **2 dedos deslizando na vertical** | Rolagem vertical. O gesto simula a tecla escolhida automaticamente; a sensibilidade tem seu próprio slider. |
| <img src="docs/assets/gestures/animated/scroll-horizontal.gif" width="84" height="48" alt="Dois dedos deslizando para os lados"> | **2 dedos deslizando na horizontal** | Rolagem horizontal. O gesto simula a tecla escolhida automaticamente; a sensibilidade tem seu próprio slider. |
| <img src="docs/assets/gestures/animated/zoom.gif" width="84" height="48" alt="Dois dedos aproximando e afastando"> | **2 dedos afastando / juntando** | Zoom; modificador + roda configuráveis. |
| <img src="docs/assets/gestures/animated/undo.gif" width="84" height="48" alt="Toque rápido com três dedos"> | **Toque rápido com 3 dedos** | Desfazer; Ctrl+Z por padrão. |
| <img src="docs/assets/gestures/animated/wheel.gif" width="84" height="48" alt="Um dedo fixo no canto enquanto outro se move pelos setores da roda"> | **1 dedo parado no canto + outro dedo no centro** | Roda de atalhos: deslize o dedo do centro até um setor e levante-o para enviar a tecla dele. Levantar o dedo do canto primeiro cancela. Só teclas — a roda nunca rola. Adicione quantos itens quiser nas configurações: os setores se dividem sozinhos. |
| <img src="docs/assets/gestures/animated/resize.gif" width="84" height="48" alt="Dedo fixo no canto do touchpad enquanto dois dedos afastam"> | **1 dedo fixo no canto do touchpad + 2 afastando** | Redimensionar a área mapeada. |
| <img src="docs/assets/gestures/animated/move.gif" width="84" height="48" alt="Dedo fixo no canto do touchpad enquanto dois dedos deslizam"> | **1 dedo fixo no canto do touchpad + 2 deslizando juntos** | Mover a área mapeada. |
| <img src="docs/assets/gestures/animated/power.gif" width="84" height="48" alt="Dois dedos fixos em uma lateral e um terceiro deslizando"> | **2 dedos fixos na mesma lateral + o terceiro deslizando na vertical** | Ligar/desligar, inclusive com a mesa desligada; Ctrl+Alt+Shift+T por padrão. |
| <img src="docs/assets/gestures/animated/exit.gif" width="84" height="48" alt="Quatro dedos encostando juntos"> | **4 dedos encostando juntos** | Desligar de emergência: encerrar a sessão da mesa. |
| <img src="docs/assets/gestures/animated/reset.gif" width="84" height="48" alt="Restaurar a área para a tela toda"> | **Botão de reset ou atalho do teclado** | Restaurar a área para a tela toda; Ctrl+Alt+Shift+R por padrão. |

O **botão direito do pad** também permite o uso momentâneo da borracha/botão
direito durante o desenho, conforme o aplicativo em foco.

Durante um traço, o dedo que iniciou a escrita é acompanhado e os contatos extras
são ignorados para evitar que a palma inicie rolagem ou zoom. Isso também vale
para o desenho iniciado por dois toques. Com CapsLock ou toque duplo, os outros
contatos voltam a ser reconhecidos assim que o dedo que desenha levanta.

Com o **CapsLock ativo**, um dedo desenha até levantar; o CapsLock continua ligado
até ser desativado. A tecla de desenho configurada (Shift por padrão) é
momentânea: segure-a com um dedo no touchpad para desenhar e solte-a para voltar
a mover o ponteiro, mesmo que o dedo continue apoiado. Depois de um traço com
Shift, os contatos continuam ignorados até todos os dedos levantarem.

O gesto de 4 dedos é tratado dentro da sessão da mesa; ele não consegue responder
se esse processo parar de ler as entradas.

Por padrão, `Ctrl+Alt+Shift+T` liga/desliga e `Ctrl+Alt+Shift+R` restaura a área;
os dois atalhos podem ser alterados nas configurações. A área se ajusta só pelo
gesto de 3 dedos acima: não há seletor de área
arrastando um retângulo. Com a mesa ON o touchpad físico para de responder,
porque o daemon o segura em modo exclusivo (`EVIOCGRAB`) para o libinput não
brigar com os gestos. Com a mesa ligada, gestos do GNOME/Plasma, outros
gerenciadores e aplicativos que dependem do multitouch direto do pad não recebem
esses toques. A rolagem e o zoom deste app continuam via roda e teclas simuladas;
os gestos nativos voltam quando a mesa está desligada. O overlay transparente
mostra a borda discreta da área e todos os contatos ativos no minimapa, sem texto
nem tonalidade sobre o aplicativo.

## Como funciona

O kernel reporta a posição crua de cada dedo (evdev, protocolo B), e o libinput
não aceita gestos novos por fora — então o daemon lê o pad diretamente e comanda
três dispositivos uinput virtuais: um ponteiro absoluto, uma roda para a rolagem
e o zoom, e um teclado que fornece o Ctrl. Tudo userspace: sem módulo de kernel,
sem patch de compositor, sem fork do libinput.

Como cada gesto é decidido, o tempo do Ctrl na pinça, o modelo de processos e os
módulos: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (em inglês).

## Instalação

Baixe `poor-mans-tablet-<versão>.tar.gz` na
[página de releases](https://github.com/Ywtoo/poor-mans-tablet/releases) e rode:

```
tar -xzf poor-mans-tablet-*.tar.gz
cd poor-mans-tablet-*

# Fedora / Nobara
sudo dnf install python3-evdev python3-xlib python3-gobject gtk3 libnotify
# Debian / Ubuntu
sudo apt install python3-evdev python3-xlib python3-gi gir1.2-gtk-3.0 libnotify-bin
# Arch
sudo pacman -S python-evdev python-xlib python-gobject gtk3 libnotify

./scripts/setup.sh                  # pede a senha de root uma vez
```

Isso é a instalação inteira: o script confere as dependências, carrega e persiste
o módulo `uinput`, coloca você no grupo `input`, libera `/dev/uinput`, copia o
pacote para `~/.local/lib/poor-mans-tablet`, cria os comandos, a entrada no menu
e o serviço de usuário. O grupo `input` só vale a partir de um novo login; até lá
o `scripts/install.sh` encaminha o serviço por `sg input`, então a mesa funciona na hora.
`python3-evdev` é a única dependência sem a qual o instalador não segue; ele diz
qual outra falta em vez de instalar pela metade.

Depois: `poor-mans-tablet toggle`, ou `Ctrl+Alt+Shift+T` com o serviço de usuário
rodando (`systemctl --user status poor-mans-tablet`).

### A partir do repositório git

```
git clone https://github.com/Ywtoo/poor-mans-tablet.git
cd poor-mans-tablet
make setup                          # ou ./scripts/setup.sh
```

O instalador também cria o app **Poor Man's Tablet** no menu de aplicativos e o
comando `poor-mans-tablet-config`. A janela mostra os gestos, o touchpad e a
resolução detectados; permite editar as teclas e combinações, inverter os eixos,
ligar/desligar e resetar a área para a tela toda. O CapsLock segue como opção de
desenho contínuo, sem aparecer na lista editável.

As configurações ficam em quatro abas — **Gestos e atalhos**, **Roda de atalhos**,
**Tela e dispositivo** e **Sobre** — para a lista de gestos não se misturar com
os itens da roda. O botão de ligar/desligar e o seletor de idioma ficam no topo,
e **Salvar e aplicar atalhos** ocupa a barra de baixo em todas as abas. A aba
**Sobre** mostra a versão instalada e procura atualizações nas releases do GitHub.

As linhas de rolagem vertical e horizontal têm **sliders de sensibilidade**
independentes e seletores de tecla opcional. CapsLock aparece junto das alternativas
de desenho.
A interface tem um seletor **Português / English** e lembra o idioma escolhido.
O padrão de navegação inicial usa os atalhos de roda no estilo Photoshop: roda
normal na vertical, **Ctrl + roda** na horizontal e **Alt + roda** no zoom. O
eixo da roda enviada ao app é selecionável; **Padrão Photoshop** restaura essas
teclas sem alterar a sensibilidade da rolagem.

### Mantenedor: gerar o pacote

```
make package                        # dist/poor-mans-tablet-v0.1.0.tar.gz + .sha256
```

O pacote contém o código, as imagens e os scripts, então a outra máquina não
precisa de git nem compilador. Publique como GitHub Release com o asset nomeado
exatamente `poor-mans-tablet-<tag>.tar.gz`; o `poor-mans-tablet update` confere o
SHA-256 que o GitHub informa para o asset.

É um pacote Python normal, não um binário PyInstaller: GTK, PyGObject, evdev e
Xlib continuam vindo dos pacotes da distro. Empacotar tudo isso não eliminaria o
passo root (uinput e o grupo `input` não têm como ser instalados em espaço de
usuário).

## Uso

```
poor-mans-tablet toggle       # liga/desliga (ou o atalho)
poor-mans-tablet reselect     # reseta a área e já religa a mesa
poor-mans-tablet version      # a versão do código instalado
poor-mans-tablet update       # baixa e instala a release mais nova
poor-mans-tablet update --check   # só pergunta se há release mais nova
```

A config é `~/.config/poor-mans-tablet.json` — a área mapeada é a chave `screen`,
em frações da tela, então sobrevive ao reboot e dá para editar na mão. Os logs
ficam em `$XDG_RUNTIME_DIR/poor-mans-tablet/`. `./scripts/update.sh` puxa e reinstala,
`./scripts/update.sh --check` só diz quantos commits atrás você está, e `./scripts/uninstall.sh`
remove tudo (`--purge` apaga a config também).

Uma instalação por pacote se atualiza pelas releases do GitHub:
`poor-mans-tablet update` baixa `poor-mans-tablet-<tag>.tar.gz`, confere o
SHA-256 publicado com a release e roda o instalador dela. Em Configurações →
**Sobre** aparecem a versão instalada e os botões **Verificar atualizações** e
**Baixar e instalar atualização**. Um checkout git continua usando
`./scripts/update.sh`, que puxa e reinstala. A checagem exige o repositório
público e ao menos uma release publicada.

O serviço residente, a interface D-Bus (`Toggle`/`Status`), a ponte de permissão e
as regras de reinício: [docs/OPERATIONS.md](docs/OPERATIONS.md) (em inglês).

## Limites e compatibilidade

Testado em exatamente uma máquina: **KDE Plasma 6 no Wayland**, monitor único,
touchpad ELAN I2C, Nobara/Fedora.

**Do que o design não depende:**

- Qualquer pad multitouch do Protocolo B que reporte ferramentas de dedo é achado
  automaticamente; se a detecção escolher o node errado, `deviceName` aceita uma
  parte do nome. Telas de toque, teclados e os próprios nodes virtuais do app são
  ignorados.
- Qualquer app de desenho, porque o dispositivo é um ponteiro comum — o que aceita
  desenho com mouse aceita isto.
- Atalhos, gestos e roda independem do desktop: falam com o kernel, não com um
  compositor. A direção da rolagem vem da sua configuração (`NaturalScroll` por
  device no KDE, senão GNOME/GSettings, senão natural).

**Nunca tentado, então trate como não verificado:** multi-monitor (a área é fração
de UMA tela, e um segundo monitor não é tratado pelo código de forma alguma),
outros compositores e gerenciadores de janelas, o "sempre no topo" da guia fora do
KDE, e qualquer segundo touchpad físico.

**Limites do próprio mecanismo:**

- **Sem pressão.** Um touchpad sente dedos, então não há pressão para enviar: apps
  que só aceitam caneta precisam ser configurados para desenhar com o ponteiro
  (Krita: "desenhar com o cursor de seta"; GIMP: "pintar ao clicar").
- **O zoom envia o modificador configurado + roda** (Alt por padrão); ajuste
  essa combinação nas configurações conforme o aplicativo em foco.
- **A guia precisa de uma conexão X** (X11 ou XWayland). Sem servidor X não há
  guia: o daemon para de tentar depois de três quedas e a mesa segue funcionando.

**O que vem depois**, na ordem em que ajudaria mais: testes em outros touchpads e
desktops (é para isso que serve o rótulo beta), mapeamento por tela para
multi-monitor e pacotes oficiais `.deb`/`.rpm` quando o beta assentar.

## Segurança

- **Um passo root, uma vez.** `scripts/root_setup.sh` carrega e persiste o módulo `uinput`,
  coloca seu usuário no grupo `input` e instala a regra udev de `/dev/uinput`. O
  `scripts/uninstall.sh` de propósito não desfaz a parte root e imprime como fazer isso.
- **O grupo `input` é amplo.** Qualquer processo rodando como você passa a ler
  todos os dispositivos de entrada — todos os teclados, inclusive tudo que você
  digita fora deste app. É o jeito padrão de usar evdev sem root; entenda o que
  está concedendo.
- **Grab exclusivo do pad enquanto ON** (`EVIOCGRAB`): nada mais, nem o libinput,
  vê o touchpad até a mesa desligar.
- **Manda teclas para o app focado** — o atalho configurado no desfazer e os
  modificadores de zoom segurados durante a pinça. Não é efeito colateral: é assim que rolagem,
  zoom e desfazer funcionam sem tirar as mãos do pad.
- **Lê suas próprias configurações e estado:** a direção de rolagem do sistema e
  `/sys/class/leds/input*::capslock/brightness` para o CapsLock.
- **Sem segredos, sem rede, sem telemetria.** Tudo é local: config em
  `~/.config/poor-mans-tablet.json`, logs sob `$XDG_RUNTIME_DIR`.

## Projetos relacionados

Outras abordagens para expor o touchpad como um dispositivo utilizável: o
**abstouch-nux** (dispositivos de entrada absolutos no Wayland) e os drivers de
mesa do próprio kernel (`wacom_uart`, `hid-wacom`) para hardware real. Este projeto
não copia nada deles — a camada de gestos é a parte específica —, mas vale ler
antes de decidir o que você precisa.

## Testes

```
python3 -m unittest discover -s tests -t tests -v
```

`unittest` puro, sem pytest, sem hardware e sem `/dev/uinput`: os módulos de gesto
são cobertos por decisões, não por capturas de tela, e os limites conhecidos estão
escritos como teste. O inventário por arquivo e os pads falsos usados na passada
manual de ponta a ponta estão em [docs/TESTING.md](docs/TESTING.md) (em inglês).

O teste gráfico do overlay é separado e exige uma sessão X11 ou XWayland:

```sh
python3 tests/test_overlay_input.py --x11
```

Ele verifica se o guia continua deixando os cliques passarem depois de aparecer.

## Para ler mais

- [docs/LEITURA-DO-CODIGO.md](docs/LEITURA-DO-CODIGO.md) — por onde começar e onde alterar cada comportamento
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — modelo de processos, módulos, estrutura, requisitos
- [docs/OPERATIONS.md](docs/OPERATIONS.md) — serviço, D-Bus, permissões, logs, atualização e desinstalação
- [docs/TESTING.md](docs/TESTING.md) — inventário de testes e ferramentas manuais
- [CHANGELOG.md](CHANGELOG.md) — o que há em cada release
- [media/README.md](media/README.md) — os clipes de demonstração, quando gravados

## Apoio

O projeto é de graça e continua de graça. Se ele te poupou de comprar uma mesa,
dá para pagar um café em [ko-fi.com/ywtoo](https://ko-fi.com/ywtoo) — nada fica
bloqueado por trás disso.

## Autor

Gabriel Nascimento.

## Licença

MIT — [LICENSE](LICENSE). Copyright (c) 2026 Gabriel Nascimento.
