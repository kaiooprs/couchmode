import os
import re
import subprocess


TOUCHPAD_NAME = "DualSense Wireless Controller Touchpad"


def notify(message):
    subprocess.run(
        ["notify-send", "CouchMode", message],
        check=False
    )


def _run_touchpad(*args):
    try:
        return subprocess.run(
            ["xinput", *args], capture_output=True, text=True, timeout=2,
            env={**os.environ, "LC_ALL": "C"},
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("Touchpad command timed out.") from error


def _touchpad_properties():
    # Query the device directly, just as the original working toggle did.
    # A failed X server connection is NOT the same as a missing touchpad.
    result = _run_touchpad("list-props", TOUCHPAD_NAME)
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()
        if re.search(r"unable to find device|no device found", detail, re.I):
            return None
        raise RuntimeError(f"Touchpad query failed: {detail or result.returncode}")
    return result.stdout


def get_touchpad_enabled():
    properties = _touchpad_properties()
    if properties is None:
        return None
    match = re.search(r"^\s*Device Enabled\s*\(\d+\):\s*([01])\s*$",
                      properties, re.M)
    if match is None:
        raise RuntimeError("Unable to determine touchpad state (Device Enabled missing).")
    return match.group(1) == "1"


def set_touchpad_enabled(enabled):
    current = get_touchpad_enabled()
    if current is None:
        raise RuntimeError(f"Touchpad is unavailable: {TOUCHPAD_NAME}")
    if current != enabled:
        result = _run_touchpad("enable" if enabled else "disable", TOUCHPAD_NAME)
        if result.returncode:
            raise RuntimeError(f"Touchpad change failed: {result.stderr.strip() or result.returncode}")
        if get_touchpad_enabled() != enabled:
            raise RuntimeError("Touchpad did not confirm requested state.")
    print(f"Touchpad: {'enabled' if enabled else 'disabled'}", flush=True)


def toggle_touchpad():
    enabled = get_touchpad_enabled()
    if enabled is None:
        raise RuntimeError("Touchpad is unavailable.")
    set_touchpad_enabled(not enabled)
    notify("Touchpad disabled." if enabled else "Touchpad enabled.")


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


def _spawn_feedback(args):
    # GTK already depends on Gio; do not wait for D-Bus in the input loop.
    from gi.repository import Gio
    process = Gio.Subprocess.new(args, Gio.SubprocessFlags.STDOUT_SILENCE |
                                 Gio.SubprocessFlags.STDERR_SILENCE)

    def finished(proc, result):
        try:
            proc.wait_check_finish(result)
        except Exception as error:
            print(f"Desktop feedback command failed: {error}", flush=True)

    process.wait_check_async(None, finished)


def show_desktop_feedback(event, percent):
    if event == "enabled":
        args = ["notify-send", "-a", "CouchMode", "-t", "1600", "-i",
                "input-mouse", "CouchMode", f"Desktop Mode enabled · {percent}%"]
    elif event == "disabled":
        args = ["notify-send", "-a", "CouchMode", "-t", "1600", "-i",
                "input-gaming", "CouchMode", "Desktop Mode disabled"]
    elif event == "sensitivity":
        percent = int(percent)
        # Cinnamon's OSD bar is 0–100; the speed multiplier is 25–250%.
        level = max(0, min(100, round(percent / 250 * 100)))
        params = ("{" "'icon': <'input-mouse-symbolic'>, "
                  f"'level': <{level}>, "
                  f"'label': <'Cursor sensitivity: {percent}%'>" "}")
        args = ["gdbus", "call", "--session", "--dest", "org.Cinnamon",
                "--object-path", "/org/Cinnamon", "--method",
                "org.Cinnamon.ShowOSD", params]
    else:
        raise ValueError(f"Unknown desktop feedback event: {event}")
    _spawn_feedback(args)
