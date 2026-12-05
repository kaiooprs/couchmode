import subprocess


DEFAULT_SINK = "@DEFAULT_AUDIO_SINK@"
VOLUME_STEP = "5%"


def volume_up():
    subprocess.run(
        [
            "wpctl", "set-volume",
            "-l", "1.0",
            DEFAULT_SINK,
            VOLUME_STEP + "+"
        ],
        check=True
    )


def volume_down():
    subprocess.run(
        [
            "wpctl", "set-volume",
            DEFAULT_SINK,
            VOLUME_STEP + "-"
        ],
        check=True
    )


def toggle_mute():
    subprocess.run(
        [
            "wpctl", "set-mute",
            DEFAULT_SINK,
            "toggle"
        ],
        check=True
    )

def get_volume():
    result = subprocess.run(
        ["wpctl", "get-volume", DEFAULT_SINK],
        capture_output=True,
        text=True,
        check=True
    )

    output = result.stdout.strip()

    try:
        volume = float(output.split()[1])
    except (IndexError, ValueError) as error:
        raise RuntimeError(
            "Unable to determine audio volume."
        ) from error

    muted = "[MUTED]" in output

    return round(volume * 100), muted