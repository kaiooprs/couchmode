import subprocess
from evdev import ecodes as e


class ShortcutManager:

    def __init__(self, bindings):
        self.bindings = bindings
        self.ps_pressed = False

    def reset(self):
        self.ps_pressed = False

    def handle_event(self, event):
        if event.type != e.EV_KEY:
            return

        if event.code == e.BTN_MODE:
            self.ps_pressed = event.value != 0
            return

        if not self.ps_pressed or event.value != 1:
            return

        action = self.bindings.get(event.code)

        if action is not None:
            try:
                action()

            except (
                OSError,
                RuntimeError,
                subprocess.CalledProcessError
            ) as error:
                print(f"Action failed: {error}", flush=True)