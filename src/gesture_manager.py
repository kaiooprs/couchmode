import time
from evdev import ecodes as e


class GestureManager:

    def __init__(self, tap_threshold=0.5):
        self.tap_threshold = tap_threshold
        self.reset()

    def reset(self):
        self.pressed_at = None
        self.combo_used = False

    @property
    def ps_pressed(self):
        return self.pressed_at is not None

    def handle_button(self, code, value):

        if code == e.BTN_MODE:

            if value == 1 and not self.ps_pressed:
                self.pressed_at = time.monotonic()
                self.combo_used = False

            elif value == 0 and self.ps_pressed:
                duration = time.monotonic() - self.pressed_at

                is_tap = (
                    duration <= self.tap_threshold
                    and not self.combo_used
                )

                self.reset()

                return is_tap

        elif self.ps_pressed and value == 1:
            self.combo_used = True

        return False
