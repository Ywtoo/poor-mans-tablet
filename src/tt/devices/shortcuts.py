"""Parse readable key chords into Linux input key codes."""
from evdev import ecodes


ALIASES = {
    "CTRL": "LEFTCTRL", "CONTROL": "LEFTCTRL", "CTRL_L": "LEFTCTRL",
    "CTRL_R": "RIGHTCTRL", "ALT": "LEFTALT", "ALT_L": "LEFTALT",
    "ALT_R": "RIGHTALT", "SHIFT": "LEFTSHIFT", "SHIFT_L": "LEFTSHIFT",
    "SHIFT_R": "RIGHTSHIFT", "SUPER": "LEFTMETA", "META": "LEFTMETA",
    "SPACE": "SPACE", "ENTER": "ENTER", "ESC": "ESC", "TAB": "TAB",
    "BACKSPACE": "BACKSPACE", "DELETE": "DELETE",
    "PAGE_UP": "PAGEUP", "PAGE_DOWN": "PAGEDOWN",
    "SCROLL_LOCK": "SCROLLLOCK", "NUM_LOCK": "NUMLOCK",
    "KP_ENTER": "KPENTER",
    # GTK names the numeric keypad KP_1..KP_9; evdev calls the same keys KP1..KP9.
    **{f"KP_{digit}": f"KP{digit}" for digit in range(10)},
    "KP_ADD": "KPPLUS", "KP_PLUS": "KPPLUS",
    "KP_SUBTRACT": "KPMINUS", "KP_MINUS": "KPMINUS",
    "KP_MULTIPLY": "KPASTERISK", "KP_TIMES": "KPASTERISK",
    "KP_DIVIDE": "KPSLASH",
    "KP_DECIMAL": "KPDOT", "KP_DOT": "KPDOT",
    "KP_SEPARATOR": "KPCOMMA", "KP_EQUAL": "KPEQUAL",
}
MODIFIER_KEYS = {
    ecodes.KEY_LEFTCTRL, ecodes.KEY_RIGHTCTRL,
    ecodes.KEY_LEFTALT, ecodes.KEY_RIGHTALT,
    ecodes.KEY_LEFTSHIFT, ecodes.KEY_RIGHTSHIFT,
    ecodes.KEY_LEFTMETA, ecodes.KEY_RIGHTMETA,
}
MODIFIER_VARIANTS = {
    ecodes.KEY_LEFTCTRL: {ecodes.KEY_LEFTCTRL, ecodes.KEY_RIGHTCTRL},
    ecodes.KEY_RIGHTCTRL: {ecodes.KEY_LEFTCTRL, ecodes.KEY_RIGHTCTRL},
    ecodes.KEY_LEFTALT: {ecodes.KEY_LEFTALT, ecodes.KEY_RIGHTALT},
    ecodes.KEY_RIGHTALT: {ecodes.KEY_LEFTALT, ecodes.KEY_RIGHTALT},
    ecodes.KEY_LEFTSHIFT: {ecodes.KEY_LEFTSHIFT, ecodes.KEY_RIGHTSHIFT},
    ecodes.KEY_RIGHTSHIFT: {ecodes.KEY_LEFTSHIFT, ecodes.KEY_RIGHTSHIFT},
    ecodes.KEY_LEFTMETA: {ecodes.KEY_LEFTMETA, ecodes.KEY_RIGHTMETA},
    ecodes.KEY_RIGHTMETA: {ecodes.KEY_LEFTMETA, ecodes.KEY_RIGHTMETA},
}


def parse_shortcut(shortcut, require_action_key=False):
    """Return unique evdev codes from e.g. ``Ctrl+Shift+Z`` or ``Shift``."""
    if not shortcut:
        if require_action_key:
            raise ValueError("Escolha uma tecla")
        return ()
    codes = []
    for token in shortcut.upper().replace(" ", "").split("+"):
        if not token:
            continue
        name = ALIASES.get(token, token)
        if not name.startswith("KEY_"):
            name = "KEY_" + name
        code = ecodes.ecodes.get(name)
        if code is None:
            # Last resort for numpad spellings: KEY_KP_1 is KEY_KP1 in evdev.
            code = ecodes.ecodes.get(name.replace("KEY_KP_", "KEY_KP"))
        if code is None:
            raise ValueError(f"Tecla desconhecida: {token}")
        codes.append(code)
    result = tuple(dict.fromkeys(codes))
    if not result:
        raise ValueError("Escolha uma tecla")
    if require_action_key and all(code in MODIFIER_KEYS for code in result):
        raise ValueError("A combinação precisa incluir uma tecla além dos modificadores")
    return result


def shortcut_matches(held_keys, shortcut):
    return bool(shortcut) and all(
        bool(held_keys & MODIFIER_VARIANTS[code]) if code in MODIFIER_VARIANTS
        else code in held_keys
        for code in shortcut)
