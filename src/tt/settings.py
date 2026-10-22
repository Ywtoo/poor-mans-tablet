"""Configuration defaults, persistence and application paths."""
import json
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

DEFAULT_CFG = {
    # Empty = detect the touchpad from its capabilities. Set a substring of
    # the device name only if detection picks the wrong node.
    "deviceName": "",
    "screen": {"x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0},
    "invertX": False,
    "invertY": False,
    "calibrated": False,
}
LEGACY_KEYS = ("region",)


def load_cfg():
    config = deepcopy(DEFAULT_CFG)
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
    return config


def save_cfg(config):
    config = {config_key: config_value
              for config_key, config_value in config.items()
              if config_key not in LEGACY_KEYS}
    CFG_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = CFG_PATH.with_suffix(".tmp")
    temporary_path.write_text(json.dumps(config, indent=2) + "\n")
    temporary_path.replace(CFG_PATH)
