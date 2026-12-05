import time

from evdev import ecodes as e


class NavigationController:

    DPAD = {
        e.BTN_DPAD_LEFT: (-1, 0),
        e.BTN_DPAD_RIGHT: (1, 0),
        e.BTN_DPAD_UP: (0, -1),
        e.BTN_DPAD_DOWN: (0, 1)
    }

    def __init__(
        self,
        device,
        on_move,
        press_threshold=0.55,
        release_threshold=0.35,
        initial_delay=0.350,
        repeat_interval=0.105
    ):

        self.on_move = on_move

        self.press_threshold = press_threshold
        self.release_threshold = release_threshold

        self.initial_delay = initial_delay
        self.repeat_interval = repeat_interval

        self.axes = {}
        self.stick = [0.0, 0.0]
        self.hat = [0, 0]

        self.dpad_pressed = set()

        self.analog_direction = (0, 0)
        self.direction = (0, 0)

        self.next_repeat = 0.0

        capabilities = device.capabilities(
            absinfo=False
        )

        for axis in (e.ABS_X, e.ABS_Y):

            if axis in capabilities.get(e.EV_ABS, []):

                info = device.absinfo(axis)

                if info is not None:
                    self.axes[axis] = info

    def normalize_axis(self, axis, value):

        info = self.axes.get(axis)

        if info is None:
            return 0.0

        center = (info.min + info.max) / 2
        radius = (info.max - info.min) / 2

        if radius <= 0:
            return 0.0

        return max(
            -1.0,
            min(1.0, (value - center) / radius)
        )

    def get_analog_direction(self):

        x, y = self.stick

        old_x, old_y = self.analog_direction

        # Preserve direction near diagonal boundaries.
        if old_x:

            if (
                x * old_x >= self.release_threshold
                and abs(y) <= abs(x) + 0.15
            ):
                return old_x, 0

        if old_y:

            if (
                y * old_y >= self.release_threshold
                and abs(x) <= abs(y) + 0.15
            ):
                return 0, old_y

        if max(abs(x), abs(y)) < self.press_threshold:
            return 0, 0

        if abs(x) >= abs(y):
            return (1 if x > 0 else -1), 0

        return 0, (1 if y > 0 else -1)

    def get_dpad_direction(self):

        x, y = self.hat

        if self.dpad_pressed:

            x = sum(
                self.DPAD[code][0]
                for code in self.dpad_pressed
            )

            y = sum(
                self.DPAD[code][1]
                for code in self.dpad_pressed
            )

        # Only one navigation axis at a time.
        if x and y:

            if self.direction == (0, y):
                return 0, y

            return x, 0

        return x, y

    def handle_event(self, event):

        if event.type == e.EV_KEY:

            if event.code in self.DPAD:

                if event.value == 1:
                    self.dpad_pressed.add(event.code)

                elif event.value == 0:
                    self.dpad_pressed.discard(event.code)

                return True

        elif event.type == e.EV_ABS:

            if event.code == e.ABS_X:

                self.stick[0] = self.normalize_axis(
                    event.code, event.value
                )

                return True

            if event.code == e.ABS_Y:

                self.stick[1] = self.normalize_axis(
                    event.code, event.value
                )

                return True

            if event.code == e.ABS_HAT0X:

                self.hat[0] = event.value
                return True

            if event.code == e.ABS_HAT0Y:

                self.hat[1] = event.value
                return True

        elif event.type == e.EV_SYN:

            if event.code == e.SYN_REPORT:
                self.update_direction()

        return False

    def update_direction(self):

        self.analog_direction = (
            self.get_analog_direction()
        )

        dpad = self.get_dpad_direction()

        # D-pad takes priority over the analog stick.
        if dpad != (0, 0):
            direction = dpad

        else:
            direction = self.analog_direction

        if direction == self.direction:
            return

        self.direction = direction

        if direction == (0, 0):

            self.next_repeat = 0.0
            return

        self.on_move(*direction)

        self.next_repeat = (
            time.monotonic() + self.initial_delay
        )

    def tick(self):

        if self.direction == (0, 0):
            return

        now = time.monotonic()

        if now >= self.next_repeat:

            self.on_move(*self.direction)

            self.next_repeat = (
                now + self.repeat_interval
            )

    def reset(self):

        self.stick = [0.0, 0.0]
        self.hat = [0, 0]

        self.dpad_pressed.clear()

        self.analog_direction = (0, 0)
        self.direction = (0, 0)

        self.next_repeat = 0.0  