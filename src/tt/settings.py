"""Configuration defaults, persistence and application paths."""
import json
import math
import os
import sys
from copy import deepcopy
from pathlib import Path

CFG_PATH = Path.home() / ".config" / "poor-mans-tablet.json"
RUN_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", f"/tmp/ts-{os.getuid()}")) / "poor-mans-tablet"
PID_FILE = RUN_DIR / "tablet.pid"
CALIB_FILE = RUN_DIR / "calib.json"
LOG_FILE = RUN_DIR / "daemon.log"
OVERLAY = Path(__file__).resolve().parent.parent / "calib_overlay.py"
# install.sh writes this marker next to the package, from `git describe --tags`,
# so `poor-mans-tablet version` reports the code that is installed rather than
# whatever the checkout happens to say.
VERSION_FILE = Path(__file__).resolve().parent / "VERSION"

APP_ID = "io.github.ywtoo.PoorMansTablet"
DEBUG = bool(os.environ.get("TT_DEBUG"))

PHOTOSHOP_NAVIGATION = {
    "zoomModifier": "Alt",
    "scrollVerticalModifier": "",
    "scrollHorizontalModifier": "Ctrl",
    "scrollVerticalWheel": "vertical",
    "scrollHorizontalWheel": "vertical",
}

DEFAULT_CFG = {
    "language": "auto",
    # Empty = detect the touchpad from its capabilities. Set a substring of
    # the device name only if detection picks the wrong node.
    "deviceName": "",
    "screen": {"x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0},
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
    # Radial shortcut wheel: label + key chord per slot. The list grows as the
    # person adds items; empty = the wheel is off.
    "wheelSlots": [],
    "calibrated": False,
}
LEGACY_KEYS = ("region",)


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
    else:
        save_cfg(config)
    screen_area = config["screen"]
    screen_area["x0"], screen_area["x1"] = (
        min(screen_area["x0"], screen_area["x1"]),
        max(screen_area["x0"], screen_area["x1"]),
    )
    screen_area["y0"], screen_area["y1"] = (
        min(screen_area["y0"], screen_area["y1"]),
        max(screen_area["y0"], screen_area["y1"]),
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
    return config


def save_cfg(config):
    config = {config_key: config_value
              for config_key, config_value in config.items()
              if config_key not in LEGACY_KEYS}
    CFG_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = CFG_PATH.with_suffix(".tmp")
    temporary_path.write_text(json.dumps(config, indent=2) + "\n")
    temporary_path.replace(CFG_PATH)
