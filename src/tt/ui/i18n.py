"""Small Portuguese/English catalog for the settings interface."""
import os


ENGLISH = {
    "Enviar roda vertical": "Send vertical wheel",
    "Enviar roda horizontal": "Send horizontal wheel",
    "Escolha o eixo da roda enviado ao aplicativo.": "Choose the wheel axis sent to the application.",
    "Padrão Photoshop": "Photoshop defaults",
    "Rolagem vertical: roda; horizontal: Ctrl + roda; zoom: Alt + roda.":
        "Vertical scroll: wheel; horizontal: Ctrl + wheel; zoom: Alt + wheel.",
    "Padrão Photoshop preparado. Salve para aplicar.": "Photoshop defaults ready. Save to apply.",
    "Desenhar": "Draw",
    "1 dedo + botão esquerdo, tecla ou CapsLock. Tecla/CapsLock trava os extras até levantar; 2 toques seguem normais.":
        "1 finger + left button, drawing key or CapsLock. The key/CapsLock locks out extra contacts until lift; double-tap stays unchanged.",
    "Rolar na vertical": "Vertical scroll",
    "2 dedos para cima/baixo. Escolha a tecla simulada pelo gesto; não precisa apertá-la.":
        "2 fingers up/down. Choose the key the gesture will simulate; you do not need to press it.",
    "Rolar na horizontal": "Horizontal scroll",
    "2 dedos para os lados. Escolha a tecla simulada pelo gesto; não precisa apertá-la.":
        "2 fingers sideways. Choose the key the gesture will simulate; you do not need to press it.",
    "Zoom": "Zoom",
    "Junte ou afaste 2 dedos, sem botão. O app recebe a tecla + roda.":
        "Pinch or spread 2 fingers, without pressing a button. The app receives the key + wheel.",
    "Desfazer": "Undo",
    "Dê um toque rápido com 3 dedos.": "Tap once with 3 fingers.",
    "Alternar borracha": "Toggle eraser",
    "Mantenha 1 dedo parado e dê 2 toques com o outro.":
        "Keep 1 finger still and tap twice with the other.",
    "Redimensionar área": "Resize area",
    "Mantenha 1 dedo no canto do touchpad e afaste os outros 2.":
        "Keep 1 finger at the touchpad corner and spread the other 2.",
    "Mover área": "Move area",
    "Mantenha 1 dedo no canto do touchpad e deslize os outros 2 juntos.":
        "Keep 1 finger at the touchpad corner and slide the other 2 together.",
    "Ligar / desligar": "Power on / off",
    "2 dedos fixos em qualquer lateral + o terceiro deslizando. Funciona dos dois lados.":
        "2 fingers anchored on either side + a third finger sliding. Works on both sides.",
    "Desligar de emergência": "Emergency stop",
    "Encoste 4 dedos ao mesmo tempo para desligar a mesa.":
        "Touch with 4 fingers together to turn the tablet off.",
    "Restaurar a área": "Reset area",
    "Use o atalho ou o botão de reset para ocupar a tela toda.":
        "Use the shortcut or reset button to map the full screen.",
    "Sem tecla": "No key",
    "Ligar mesa": "Turn tablet on",
    "Desligar mesa": "Turn tablet off",
    "● Mesa ligada": "● Tablet on",
    "○ Mesa desligada": "○ Tablet off",
    "Atualizar": "Refresh",
    "Resetar área para a tela toda": "Reset area to full screen",
    "Gestos e atalhos · Clique na tecla à direita para alterar.":
        "Gestures and shortcuts · Click a key on the right to change it.",
    "Sensibilidade": "Sensitivity",
    "Abaixo de 1×, o mesmo gesto move menos a página.":
        "Below 1×, the same gesture scrolls a shorter distance.",
    "Escolha a tecla que o gesto vai simular automaticamente; não é necessário segurá-la.":
        "Choose the key this gesture will simulate automatically; you do not need to hold it.",
    "Pressione a tecla com exatamente um dedo no touchpad; esse dedo mantém a escrita até levantar e bloqueia os contatos extras.":
        "Press the key with exactly one finger on the touchpad; that finger keeps drawing active until lifted and locks out other contacts.",
    "Com CapsLock ativo, um dedo inicia o desenho e bloqueia contatos extras até levantar.":
        "With CapsLock on, one finger starts drawing and locks out extra contacts until it lifts.",
    "Não simular tecla extra": "Do not simulate an extra key",
    "Inverter eixo horizontal": "Invert horizontal axis",
    "Inverter eixo vertical": "Invert vertical axis",
    "Salvar e aplicar atalhos": "Save and apply shortcuts",
    "Escolher tecla": "Choose a key",
    "Sem atalho": "No shortcut",
    "{keys} + roda": "{keys} + wheel",
    "Pressione a tecla ou combinação desejada… (Esc cancela)":
        "Press the desired key or combination… (Esc cancels)",
    "Aguardando tecla…": "Waiting for a key…",
    "Tecla extra removida. Salve para aplicar.": "Extra key removed. Save to apply.",
    "Alteração cancelada.": "Change cancelled.",
    "CapsLock fica reservado para desenho e não é reconfigurável.":
        "CapsLock is reserved for drawing and cannot be reassigned.",
    "Segure os modificadores e pressione a tecla do atalho.":
        "Hold the modifiers and press the shortcut key.",
    "Escolha uma tecla para o desenho contínuo.": "Choose a key for continuous drawing.",
    "Para zoom, escolha modificadores: Ctrl, Alt, Shift ou Super.":
        "For zoom, choose modifiers: Ctrl, Alt, Shift or Super.",
    "Atalho alterado. Salve e aplique para ativar.": "Shortcut changed. Save and apply to activate it.",
    "Zoom aceita combinações de Ctrl, Alt, Shift ou Super.":
        "Zoom accepts combinations of Ctrl, Alt, Shift or Super.",
    "Os atalhos de ligar e resetar precisam ser diferentes.":
        "Power and reset shortcuts must be different.",
    "Área restaurada para a tela toda; mesa reiniciada.":
        "Full-screen area restored; tablet restarted.",
    "Área restaurada. Será usada ao ligar a mesa.":
        "Area reset. It will be used when you turn the tablet on.",
    "Não foi possível reiniciar o serviço.": "Could not restart the service.",
    "Ajustes salvos. Reinicie o serviço para aplicar: {error}":
        "Settings saved. Restart the service to apply: {error}",
    "Atalhos salvos e aplicados.": "Shortcuts saved and applied.",
    "Touchpad: não detectado · Tela: {width} × {height} ({session})":
        "Touchpad: not detected · Screen: {width} × {height} ({session})",
    "Touchpad: {name} ({path}) · área sensível {pad_width} × {pad_height} · Tela: {width} × {height} ({session})":
        "Touchpad: {name} ({path}) · Sensor range: {pad_width} × {pad_height} · Screen: {width} × {height} ({session})",
    "Touchpad: sem acesso ({error}) · Tela: {width} × {height} ({session})":
        "Touchpad: access unavailable ({error}) · Screen: {width} × {height} ({session})",
    "Área: tela inteira": "Area: full screen",
    "Área atual: {width}% × {height}% da tela": "Current area: {width}% × {height}% of the screen",
    "Não encontrei o executável poor-mans-tablet.": "Could not find the poor-mans-tablet executable.",
    "Escolha uma tecla": "Choose a key",
    "A combinação precisa incluir uma tecla além dos modificadores":
        "The shortcut must include a key in addition to modifiers",
    "Tecla desconhecida: {key}": "Unknown key: {key}",
    "Não foi possível abrir as configurações. Detalhes: {log}":
        "Could not open settings. Details: {log}",
}


def resolve_language(preference="auto", environ=None):
    environment = os.environ if environ is None else environ
    locale = preference
    if not preference or preference == "auto":
        locale = (environment.get("LC_ALL") or environment.get("LC_MESSAGES")
                  or environment.get("LANG") or "en")
    return "pt_BR" if locale.lower().startswith("pt") else "en"


def translate(message, language):
    if language == "pt_BR":
        return message
    if message.startswith("Tecla desconhecida: "):
        return ENGLISH["Tecla desconhecida: {key}"].format(key=message.split(": ", 1)[1])
    return ENGLISH.get(message, message)
