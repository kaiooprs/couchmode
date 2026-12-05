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

def show_volume_osd(volume, muted):

    if muted or volume == 0:
        icon = "audio-volume-muted-symbolic"
    elif volume < 33:
        icon = "audio-volume-low-symbolic"
    elif volume < 67:
        icon = "audio-volume-medium-symbolic"
    else:
        icon = "audio-volume-high-symbolic"

    label = "Muted" if muted else f"{volume}%"
    level = 0 if muted else min(volume, 100)

    params = (
        "{"
        f"'icon': <'{icon}'>, "
        f"'level': <{level}>, "
        f"'label': <'{label}'>"
        "}"
    )

    subprocess.run(
        [
            "gdbus", "call",
            "--session",
            "--dest", "org.Cinnamon",
            "--object-path", "/org/Cinnamon",
            "--method", "org.Cinnamon.ShowOSD",
            params
        ],
        check=True
    )