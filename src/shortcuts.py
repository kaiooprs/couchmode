import subprocess
from evdev import ecodes as e


class ShortcutManager:

    def __init__(self, modifier, bindings):
        self.modifier = modifier
        self.bindings = bindings
        self.modifier_pressed = False

    def reset(self):
        self.modifier_pressed = False

    def handle_event(self, event):

        if event.type != e.EV_KEY:
            return

        if event.code == self.modifier:
            self.modifier_pressed = event.value != 0
            return

        if not self.modifier_pressed or event.value != 1:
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
