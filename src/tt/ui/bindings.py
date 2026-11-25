"""The settings vocabulary: default bindings, gesture rows and readable key names.

Kept out of the window itself so `config_app.py` only builds the interface,
and so the same names can be reused by anything that shows or validates a
shortcut.
"""
from ..settings import PHOTOSHOP_NAVIGATION

DEFAULT_BINDINGS = {
    "drawKey": "Shift",
    "undoShortcut": "Ctrl+Z",
    "zoomModifier": PHOTOSHOP_NAVIGATION["zoomModifier"],
    "scrollVerticalModifier": "",
    "scrollHorizontalModifier": PHOTOSHOP_NAVIGATION["scrollHorizontalModifier"],
    "toggleShortcut": "Ctrl+Alt+Shift+T",
    "resetShortcut": "Ctrl+Alt+Shift+R",
}

# (art name, label, description, binding name or None, fixed action text)
GESTURE_ROWS = (
    ("draw", "Desenhar", "Tecla: segure e solte; CapsLock: liga/desliga; 2 toques: segure o segundo. O traço ignora palmas.", "drawKey", None),
    ("scroll-vertical", "Rolar na vertical", "2 dedos para cima/baixo. Escolha a tecla simulada pelo gesto; não precisa apertá-la.", "scrollVerticalModifier", None),
    ("scroll-horizontal", "Rolar na horizontal", "2 dedos para os lados. Escolha a tecla simulada pelo gesto; não precisa apertá-la.", "scrollHorizontalModifier", None),
    ("zoom", "Zoom", "Junte ou afaste 2 dedos, sem botão. O app recebe a tecla + roda.", "zoomModifier", None),
    ("undo", "Desfazer", "Dê um toque rápido com 3 dedos.", "undoShortcut", None),
    ("wheel", "Roda de atalhos", "Mantenha 1 dedo num canto e toque com outro no centro. Espere a roda, deslize até um item e solte.", None, "Configure na aba Roda de atalhos"),
    ("resize", "Redimensionar área", "Mantenha 1 dedo no canto do touchpad e afaste os outros 2.", None, "Sem tecla"),
    ("move", "Mover área", "Mantenha 1 dedo no canto do touchpad e deslize os outros 2 juntos.", None, "Sem tecla"),
    ("power", "Ligar / desligar", "2 dedos fixos em qualquer lateral + o terceiro deslizando. Funciona dos dois lados.", "toggleShortcut", None),
    ("exit", "Desligar de emergência", "Encoste 4 dedos ao mesmo tempo para desligar a mesa.", None, "Sem tecla"),
    ("reset", "Restaurar a área", "Use o atalho ou o botão de reset para ocupar a tela toda.", "resetShortcut", None),
)

SCROLL_BINDINGS = frozenset({"scrollVerticalModifier", "scrollHorizontalModifier"})
OPTIONAL_BINDINGS = SCROLL_BINDINGS
HELD_BINDINGS = SCROLL_BINDINGS | {"drawKey", "zoomModifier"}

# GTK reports keys by their symbols; these are the few whose symbol differs
# from what the settings window and the parser call them.
KEY_NAME_ALIASES = {
    "Control_L": "Ctrl", "Control_R": "Ctrl",
    "Shift_L": "Shift", "Shift_R": "Shift",
    "Alt_L": "Alt", "Alt_R": "Alt", "Meta_L": "Super",
    "Meta_R": "Super", "Super_L": "Super", "Super_R": "Super",
    "ISO_Left_Tab": "Tab", "Page_Up": "PageUp", "Page_Down": "PageDown",
}


def readable_key_name(key_name):
    """The name a person sees for a key symbol from GTK."""
    if key_name in KEY_NAME_ALIASES:
        return KEY_NAME_ALIASES[key_name]
    return key_name.replace("_L", "").replace("_R", "").upper()
