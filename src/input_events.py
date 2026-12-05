from evdev import ecodes as e


class InputNormalizer:

    HAT_AXES = {
        e.ABS_HAT0X: {
            -1: e.BTN_DPAD_LEFT,
             1: e.BTN_DPAD_RIGHT
        },
        e.ABS_HAT0Y: {
            -1: e.BTN_DPAD_UP,
             1: e.BTN_DPAD_DOWN
        }
    }

    def __init__(self):
        self.reset()

    def reset(self):
        self.axis_states = {
            e.ABS_HAT0X: 0,
            e.ABS_HAT0Y: 0
        }

    def normalize(self, event):

        if event.type == e.EV_KEY:
            yield event.code, event.value
            return

        if event.type != e.EV_ABS:
            return

        if event.code not in self.HAT_AXES:
            return

        if event.value not in (-1, 0, 1):
            return

        previous = self.axis_states[event.code]
        current = event.value

        if previous == current:
            return

        mapping = self.HAT_AXES[event.code]

        self.axis_states[event.code] = current

        if previous != 0:
            yield mapping[previous], 0

        if current != 0:
            yield mapping[current], 1
