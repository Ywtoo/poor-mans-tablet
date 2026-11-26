"""Configuration defaults, persistence and application paths."""
import json
import math
import os
import sys
from copy import deepcopy
from pathlib import Path

from .paths import CFG_PATH

APP_ID = "io.github.ywtoo.PoorMansTablet"
DEBUG = os.environ.get("TT_DEBUG") not in (None, "", "0")

FULL_SCREEN_AREA = {"x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0}

PHOTOSHOP_NAVIGATION = {
    "zoomModifier": "Alt",
    "scrollVerticalModifier": "",
    "scrollHorizontalModifier": "Ctrl",
    "scrollVerticalWheel": "vertical",
    "scrollHorizontalWheel": "horizontal",
}

_PHOTOSHOP_WHEEL_EN = [
    ("Swap colors", "X"), ("Eraser", "E"), ("Brush", "B"),
    ("Eyedropper", "I"), ("Crop", "C"), ("Lasso", "L"),
    ("Marquee", "M"),
]
_PHOTOSHOP_WHEEL_PT = [
    ("Trocar cores", "X"), ("Borracha", "E"), ("Pincel", "B"),
    ("Conta-gotas", "I"), ("Recortar", "C"), ("Laço", "L"),
    ("Área de seleção", "M"),
]


def photoshop_wheel_slots(language="auto", environ=None):
    """Return editable Photoshop-style wheel defaults in the selected language."""
    environment = os.environ if environ is None else environ
    locale = language
    if not locale or locale == "auto":
        locale = (environment.get("LC_ALL") or environment.get("LC_MESSAGES")
                  or environment.get("LANG") or "en")
    defaults = _PHOTOSHOP_WHEEL_PT if locale.lower().startswith("pt") else _PHOTOSHOP_WHEEL_EN
    return [{"label": label, "shortcut": shortcut} for label, shortcut in defaults]

DEFAULT_CFG = {
    "language": "auto",
    # Empty = detect the touchpad from its capabilities. Set a substring of
    # the device name only if detection picks the wrong node.
    "deviceName": "",
    "screen": dict(FULL_SCREEN_AREA),
    "fitAspect": True,
    "invertX": False,
    "invertY": False,
    "drawKey": "Shift",
    "undoShortcut": "Ctrl+Z",
    **PHOTOSHOP_NAVIGATION,
    "scrollVerticalSensitivity": 1.0,
    "scrollHorizontalSensitivity": 1.0,
    "toggleShortcut": "Ctrl+Alt+Shift+T",
    "resetShortcut": "Ctrl+Alt+Shift+R",
    # Radial shortcut wheel: editable Photoshop-style starting items.
    "wheelSlots": photoshop_wheel_slots(),
    "calibrated": False,
}
LEGACY_KEYS = ("region",)


def reset_area(config):
    """Back to the full screen, without forcing the pad aspect."""
    config["screen"] = dict(FULL_SCREEN_AREA)
    config["fitAspect"] = False
    config["calibrated"] = False


def normalize_scroll_sensitivity(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 1.0
    return min(2.0, max(0.1, value)) if math.isfinite(value) else 1.0


def normalize_wheel_slots(value):
    """The wheel has as many slots as the person adds — each a label and a key
    chord. The sectors divide the full circle, so the ring scales with the list."""
    slots = []
    for slot in value if isinstance(value, list) else []:
        if not isinstance(slot, dict):
            continue
        label, shortcut = slot.get("label", ""), slot.get("shortcut", "")
        slots.append({"label": label if isinstance(label, str) else "",
                      "shortcut": shortcut if isinstance(shortcut, str) else ""})
    return slots


def load_cfg():
    config = deepcopy(DEFAULT_CFG)
    user_config = {}
    if CFG_PATH.exists():
        try:
            user_config = json.loads(CFG_PATH.read_text())
            for config_key in config:
                if config_key == "screen":
                    config["screen"].update(user_config.get("screen", {}))
                elif config_key in user_config:
                    config[config_key] = user_config[config_key]
        except Exception as error:
            print(f"invalid config: {error}", file=sys.stderr)
    if "wheelSlots" not in user_config:
        config["wheelSlots"] = photoshop_wheel_slots(
            config.get("language", "auto"))
    screen_area = config["screen"]
    for start, end in (("x0", "x1"), ("y0", "y1")):
        screen_area[start], screen_area[end] = (
            min(screen_area[start], screen_area[end]),
            max(screen_area[start], screen_area[end]),
        )
    for name in ("scrollVerticalSensitivity", "scrollHorizontalSensitivity"):
        config[name] = normalize_scroll_sensitivity(config[name])
    # Existing, explicitly saved horizontal bindings used the native horizontal
    # wheel before output-axis selection was introduced. Preserve those choices.
    if ("scrollHorizontalModifier" in user_config
            and "scrollHorizontalWheel" not in user_config):
        config["scrollHorizontalWheel"] = "horizontal"
    for name in ("scrollVerticalWheel", "scrollHorizontalWheel"):
        if config[name] not in ("vertical", "horizontal"):
            config[name] = PHOTOSHOP_NAVIGATION[name]
    config["wheelSlots"] = normalize_wheel_slots(config.get("wheelSlots"))
    if not CFG_PATH.exists():
        save_cfg(config)
    return config


def save_cfg(config):
    config = {config_key: config_value
              for config_key, config_value in config.items()
              if config_key not in LEGACY_KEYS}
    CFG_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = CFG_PATH.with_suffix(".tmp")
    temporary_path.write_text(json.dumps(config, indent=2) + "\n")
    temporary_path.replace(CFG_PATH)
