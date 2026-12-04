import os
import re
import subprocess


TOUCHPAD_NAME = "DualSense Wireless Controller Touchpad"


def notify(message):
    subprocess.run(
        ["notify-send", "CouchMode", message],
        check=False
    )


def toggle_touchpad():
    result = subprocess.run(
        ["xinput", "list-props", TOUCHPAD_NAME],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "LC_ALL": "C"}
    )

    match = re.search(
        r"Device Enabled \(\d+\):\s*([01])",
        result.stdout
    )

    if match is None:
        raise RuntimeError("Unable to determine touchpad state.")

    enabled = match.group(1) == "1"

    if enabled:
        subprocess.run(
            ["xinput", "disable", TOUCHPAD_NAME],
            check=True
        )

        notify("Gaming mode enabled.")

    else:
        subprocess.run(
            ["xinput", "enable", TOUCHPAD_NAME],
            check=True
        )

        notify("Desktop mode enabled.")


def toggle_keyboard():
    subprocess.run(
        ["cinnamon-dbus-command", "ToggleKeyboard"],
        check=True
    )