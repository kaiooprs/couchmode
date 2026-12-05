import subprocess


def run_xdotool(*args):

    result = subprocess.run(
        ["xdotool", *args],
        capture_output=True,
        text=True,
        check=True,
        timeout=2
    )

    return result.stdout.strip()


def get_active_window():

    return int(
        run_xdotool("getactivewindow")
    )


class KeyboardTarget:

    def __init__(self):
        self.window_id = None

    def capture(self):

        self.window_id = get_active_window()

        if self.window_id <= 0:
            raise RuntimeError("Invalid target window.")

        return self.window_id

    def is_active(self):

        return (
            self.window_id is not None
            and get_active_window() == self.window_id
        )

    def ensure_active(self):

        if not self.is_active():
            raise RuntimeError(
                "Target window is no longer active."
            )

    def type_text(self, text):

        if not text:
            return

        self.ensure_active()

        run_xdotool(
            "type",
            "--clearmodifiers",
            "--",
            text
        )

    def press_key(self, key):

        self.ensure_active()

        run_xdotool(
            "key",
            "--clearmodifiers",
            key
        )

    def clear(self):

        self.window_id = None

def activate_window(window_id):
    if not isinstance(window_id, int) or window_id <= 0:
        raise RuntimeError("Invalid target window.")
    try:
        active = get_active_window()
    except (OSError, ValueError, subprocess.SubprocessError):
        active = None
    if active != window_id:
        run_xdotool("windowactivate", "--sync", str(window_id))
    if get_active_window() != window_id:
        raise RuntimeError("Unable to restore target window focus.")
