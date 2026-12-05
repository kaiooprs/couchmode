import subprocess


def execute_action(action):

    try:
        action()

    except (
        OSError,
        RuntimeError,
        subprocess.CalledProcessError
    ) as error:
        print(f"Action failed: {error}", flush=True)


class ShortcutManager:

    def __init__(self, modifier, bindings):
        self.modifier = modifier
        self.bindings = bindings
        self.reset()

    def reset(self):
        self.modifier_pressed = False

    def handle_button(self, code, value):

        if code == self.modifier:
            self.modifier_pressed = value != 0
            return

        if not self.modifier_pressed or value != 1:
            return

        action = self.bindings.get(code)

        if action is not None:
            execute_action(action)
