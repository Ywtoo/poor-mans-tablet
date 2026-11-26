# 🚀 poor-mans-tablet

Transforma o **touchpad** de um notebook Linux em uma **mesa digitalizadora**:
posição absoluta sobre um retângulo da tela, com rolagem de 2 dedos, zoom de
pinça, traço desenhado à mão e desfazer — no **Wayland ou no X11**, sem comprar
uma mesa.

<p align="center">
  <a href="https://github.com/Ywtoo/poor-mans-tablet/releases"><img src="https://img.shields.io/github/v/release/Ywtoo/poor-mans-tablet?style=for-the-badge" alt="Release"></a>
  <img src="https://img.shields.io/badge/status-beta-orange?style=for-the-badge" alt="Status: beta">
  <img src="https://img.shields.io/github/license/Ywtoo/poor-mans-tablet?style=for-the-badge" alt="Licença">
  <img src="https://img.shields.io/badge/python-3-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3">
  <img src="https://img.shields.io/badge/platform-Linux%20(Wayland%20%2B%20X11)-blue?style=for-the-badge" alt="Linux">
</p>

<p align="center">🇺🇸 Read in English → <a href="README.md">README.md</a></p>

## Veja em ação

Desenhe no PhotoCraft usando o touchpad. O resultado no aplicativo e o gesto da
mão aparecem lado a lado.

<table><tr><th>Tela no PhotoCraft</th><th>Gesto no touchpad</th></tr><tr>
<td><img src="media/demos/screen-draw.gif" width="360" alt="Traço desenhado no PhotoCraft"></td>
<td><img src="media/demos/gesture-draw.gif" width="360" alt="Mão desenhando pelo touchpad"></td>
</tr></table>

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

## Instalação

Baixe a versão mais recente de `poor-mans-tablet-<versão>.tar.gz` na
[página de releases](https://github.com/Ywtoo/poor-mans-tablet/releases), extraia
o arquivo e rode:

```sh
tar -xzf poor-mans-tablet-*.tar.gz
cd poor-mans-tablet-*
./scripts/setup.sh
```

Ou instale a partir de um checkout:

```sh
git clone https://github.com/Ywtoo/poor-mans-tablet.git
cd poor-mans-tablet
make setup
```

O setup pede sua senha somente se precisar configurar `uinput` e o grupo `input`.
Ele verifica as dependências e oferece instalar os pacotes ausentes; no Wayland,
também oferece instalar o XWayland se necessário. Depois, abra
`poor-mans-tablet-config`; `Ctrl+Alt+Shift+T` liga e desliga a mesa. Veja
[docs/USAGE.md](docs/USAGE.md) para alternativas de dependências e detalhes das
configurações.

## Configuração e demonstrações

<p align="center"><img src="media/config.png" width="720" alt="Tela de configurações em tema escuro"></p>

Os exemplos abaixo mostram a gravação do PhotoCraft ao lado da mão no touchpad.
Os vídeos da mão mantêm o enquadramento original; a gravação da tela mostra o
resultado do gesto.

### Mover e redimensionar a área

O gesto de três dedos move e ajusta o tamanho da área mapeada.

<table><tr><th>Tela no PhotoCraft</th><th>Gesto no touchpad</th></tr><tr>
<td><img src="media/demos/screen-area.gif" width="360" alt="Área mapeada sendo redimensionada"></td>
<td><img src="media/demos/gesture-area.gif" width="360" alt="Mão movendo e redimensionando a área no touchpad"></td>
</tr></table>

### Ligar e desligar

O gesto alterna entre o modo mesa e o touchpad normal.

<table><tr><th>Tela no PhotoCraft</th><th>Gesto no touchpad</th></tr><tr>
<td><img src="media/demos/screen-power.gif" width="360" alt="Modo mesa sendo ligado e desligado"></td>
<td><img src="media/demos/gesture-power.gif" width="360" alt="Gesto de ligar e desligar no touchpad"></td>
</tr></table>

### Rolagem e zoom

Dois dedos controlam a navegação e o zoom no aplicativo.

<table><tr><th>Tela no PhotoCraft</th><th>Gesto no touchpad</th></tr><tr>
<td><img src="media/demos/screen-navigation.gif" width="360" alt="Desenho ampliado e navegado no PhotoCraft"></td>
<td><img src="media/demos/gesture-navigation.gif" width="360" alt="Gesto de navegação com dois dedos no touchpad"></td>
</tr></table>

### Roda de atalhos

Segure um dedo no canto, escolha uma ferramenta com o outro e solte para enviar
o atalho configurado.

<table><tr><th>Tela no PhotoCraft</th><th>Gesto no touchpad</th></tr><tr>
<td><img src="media/demos/screen-wheel.gif" width="360" alt="Roda de atalhos aberta no PhotoCraft"></td>
<td><img src="media/demos/gesture-wheel.gif" width="360" alt="Mão selecionando um setor da roda no touchpad"></td>
</tr></table>

Para detalhes dos gestos, tratamento de palmas, botões, configurações e permissões
do serviço, veja o [guia de uso](docs/USAGE.md).

## Como funciona

O kernel reporta a posição crua de cada dedo (evdev, protocolo B), e o libinput
não aceita gestos novos por fora — então o daemon lê o pad diretamente e comanda
três dispositivos uinput virtuais: um ponteiro absoluto, uma roda para a rolagem
e o zoom, e um teclado que fornece o Ctrl. Tudo userspace: sem módulo de kernel,
sem patch de compositor, sem fork do libinput.

Como cada gesto é decidido, o tempo do Ctrl na pinça, o modelo de processos e os
módulos: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (em inglês).

## Uso

```
poor-mans-tablet toggle       # liga/desliga (ou o atalho)
poor-mans-tablet reselect     # reseta a área e já religa a mesa
poor-mans-tablet version      # a versão do código instalado
poor-mans-tablet update       # baixa e instala a release mais nova
poor-mans-tablet update --check   # só pergunta se há release mais nova
```

Uma instalação por release pode ser atualizada pelo terminal ou pela aba
**Sobre**. Para um checkout do código, use `./scripts/update.sh`. Configuração,
logs e instruções para remover estão no [guia de uso](docs/USAGE.md).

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
- **A guia precisa de uma conexão com servidor X.** Sessões gráficas Linux
  normalmente usam X11 ou Wayland; uma instalação sem interface gráfica pode não
  usar nenhum. No Wayland, a guia depende do XWayland, um servidor de compatibilidade
  X11 que o compositor costuma iniciar. XWayland não é outra sessão e pode estar
  ausente ou desativado. Sem conexão X, a guia não aparece, mas a mesa funciona.

## Sugestões e relatos de bugs

Encontrou um bug, quer sugerir uma funcionalidade ou uma mudança que considera
necessária? Abra uma [issue no GitHub](https://github.com/Ywtoo/poor-mans-tablet/issues).
Inclua sua distribuição Linux, ambiente gráfico e sessão (X11 ou Wayland), modelo
do touchpad, passos para reproduzir o problema e o resultado esperado.

## Segurança

A configuração inicial altera permissões de dispositivos de entrada. O app
processa tudo localmente e envia os atalhos configurados ao aplicativo em foco;
não usa rede nem telemetria. Os detalhes de permissões e acesso aos dispositivos
estão no [guia de uso](docs/USAGE.md) (em inglês).

## Testes

```
python3 -m unittest discover -s tests -t tests -v
```

`unittest` puro, sem pytest, sem hardware e sem `/dev/uinput`: os módulos de gesto
são cobertos por decisões, não por capturas de tela, e os limites conhecidos estão
escritos como teste. O inventário por arquivo e os pads falsos usados na passada
manual de ponta a ponta estão em [docs/TESTING.md](docs/TESTING.md) (em inglês).

O teste gráfico do overlay é separado e exige uma sessão X11 ou Wayland com
XWayland disponível:

```sh
python3 tests/test_overlay_input.py --x11
```

Ele verifica se o guia continua deixando os cliques passarem depois de aparecer.

## Para ler mais

- [docs/LEITURA-DO-CODIGO.md](docs/LEITURA-DO-CODIGO.md) — por onde começar e onde alterar cada comportamento
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — modelo de processos, módulos, estrutura, requisitos
- [docs/OPERATIONS.md](docs/OPERATIONS.md) — serviço, D-Bus, permissões, logs, atualização e desinstalação
- [docs/USAGE.md](docs/USAGE.md) — detalhes dos gestos, configurações, dependências e permissões (em inglês)
- [docs/MAINTAINING.md](docs/MAINTAINING.md) — empacotar e publicar uma release (em inglês)
- [docs/TESTING.md](docs/TESTING.md) — inventário de testes e ferramentas manuais
- [CHANGELOG.md](CHANGELOG.md) — o que há em cada release
- [media/README.md](media/README.md) — os clipes de demonstração, quando gravados

## Apoio

Quer ajudar a manter meus projetos, corrigir bugs e adicionar novas funções?
Você pode me pagar um lanche:

<p><a href="https://ko-fi.com/ywtoo"><img src="https://img.shields.io/badge/Me%20pague%20um-lanche-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white" alt="Me pague um lanche no Ko-fi"></a></p>

O projeto continua gratuito e nenhuma função fica bloqueada por apoio. Para
relatar bugs ou sugerir funções, abra uma
[issue](https://github.com/Ywtoo/poor-mans-tablet/issues).

## Autor

Gabriel Nascimento.

## Licença

MIT — [LICENSE](LICENSE). Copyright (c) 2026 Gabriel Nascimento.
