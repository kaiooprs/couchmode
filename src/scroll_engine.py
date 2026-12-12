"""Controller-independent discrete wheel scrolling with axis hysteresis."""
import math


class ScrollEngine:
    def __init__(self, scroll, deadzone=0.20, max_rate=12.0, axis_margin=0.12):
        if not (0 <= deadzone < 1 and math.isfinite(max_rate) and 0 < max_rate <= 60
                and 0 <= axis_margin < 1):
            raise ValueError('Invalid scroll settings')
        self.scroll = scroll
        self.deadzone = deadzone
        self.max_rate = max_rate
        self.axis_margin = axis_margin
        self.reset()

    def reset(self):
        self.axis = None
        self.direction = 0
        self.remainder = 0.0

    def neutral(self, x, y):
        return max(abs(x), abs(y)) <= self.deadzone

    def tick(self, x, y, dt):
        x, y = max(-1., min(1., x)), max(-1., min(1., y))
        if self.neutral(x, y):
            self.reset()
            return
        dt = min(0.05, max(0., dt))
        if not dt:
            return
        # Choose one axis at a time, preferring vertical on a tie.
        axis = self.axis
        if axis is None:
            axis = 'x' if abs(x) > abs(y) else 'y'
        elif axis == 'x' and (abs(x) <= self.deadzone or abs(y) > abs(x) + self.axis_margin):
            axis = 'y'
        elif axis == 'y' and (abs(y) <= self.deadzone or abs(x) > abs(y) + self.axis_margin):
            axis = 'x'
        value = x if axis == 'x' else y
        direction = 1 if value > 0 else -1
        strength = max(0., (abs(value) - self.deadzone) / (1 - self.deadzone))
        if axis != self.axis or direction != self.direction:
            self.remainder = 0.
            self.axis, self.direction = axis, direction
            # Emit one step on entry or direction change. Do not charge the
            # preceding tick's elapsed time to the newly chosen direction.
            self.scroll(direction if axis == 'x' else 0,
                        direction if axis == 'y' else 0)
            return
        # Subsequent steps retain the original proportional rate.
        self.remainder += strength * self.max_rate * dt
        steps = int(self.remainder + 1e-9)
        if steps:
            self.remainder = max(0., self.remainder - steps)
            self.scroll(direction * steps if axis == 'x' else 0,
                        direction * steps if axis == 'y' else 0)
