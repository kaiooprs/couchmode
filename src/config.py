import os
import json
from pathlib import Path
from evdev import ecodes as e


PROJECT_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_CONFIG = PROJECT_ROOT / "config" / "bindings.json"

CONFIG_HOME = Path(
    os.environ.get(
        "XDG_CONFIG_HOME",
        str(Path.home() / ".config")
    )
)

USER_CONFIG = CONFIG_HOME / "couchmode" / "bindings.json"


BUTTONS = {
    "PS": e.BTN_MODE,
    "TRIANGLE": e.BTN_NORTH,
    "SQUARE": e.BTN_WEST,
    "CROSS": e.BTN_SOUTH,
    "CIRCLE": e.BTN_EAST,
    "L1": e.BTN_TL,
    "R1": e.BTN_TR,
    "L3": e.BTN_THUMBL,
    "R3": e.BTN_THUMBR,
    "OPTIONS": e.BTN_START,
    "CREATE": e.BTN_SELECT,
    "DPAD_UP": e.BTN_DPAD_UP,
    "DPAD_DOWN": e.BTN_DPAD_DOWN,
    "DPAD_LEFT": e.BTN_DPAD_LEFT,
    "DPAD_RIGHT": e.BTN_DPAD_RIGHT
}


def load_config(actions):
    path = (
        USER_CONFIG
        if USER_CONFIG.exists()
        else DEFAULT_CONFIG
    )

    try:
        with path.open(encoding="utf-8") as file:
            config = json.load(file)

    except (OSError, ValueError) as error:
        raise RuntimeError(
            f"Unable to load configuration: {error}"
        ) from error

    if not isinstance(config, dict):
        raise RuntimeError("Invalid configuration format.")

    modifier = config.get("modifier")

    if not isinstance(modifier, str) or modifier not in BUTTONS:
        raise RuntimeError(f"Invalid modifier: {modifier}")

    raw_bindings = config.get("bindings")

    if not isinstance(raw_bindings, dict):
        raise RuntimeError("Invalid bindings configuration.")

    bindings = {}

    for button, action in raw_bindings.items():

        if button not in BUTTONS:
            raise RuntimeError(f"Unknown button: {button}")

        if not isinstance(action, str) or action not in actions:
            raise RuntimeError(f"Unknown action: {action}")

        if button == modifier:
            raise RuntimeError(
                "A binding cannot use the modifier itself."
            )

        bindings[BUTTONS[button]] = actions[action]

    print(f"Configuration loaded: {path}", flush=True)

    return BUTTONS[modifier], bindings
