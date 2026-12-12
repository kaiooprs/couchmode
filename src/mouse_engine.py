"""Controller-independent cursor movement with bounded temporal acceleration."""
import math


def normalize_axis(value, minimum, maximum):
    if maximum <= minimum:
        raise ValueError('Invalid analog axis range')
    center = (minimum + maximum) / 2
    return max(-1.0, min(1.0, (value - center) / ((maximum - minimum) / 2)))


class MouseEngine:
    def __init__(self, move, deadzone=0.15, max_speed=700.0,
                 ramp_time=0.7, start_ratio=0.5):
        if not (0 <= deadzone < 1 and math.isfinite(max_speed) and max_speed > 0
                and math.isfinite(ramp_time) and ramp_time >= 0
                and 0 < start_ratio <= 1):
            raise ValueError('Invalid mouse settings')
        self.move = move
        self.deadzone = deadzone
        self.max_speed = max_speed
        self.ramp_time = ramp_time
        self.start_ratio = start_ratio
        self.reset()

    def reset(self):
        self.remainder_x = self.remainder_y = 0.0
        self.held_time = 0.0
        self.direction = None

    def velocity(self, x, y):
        """Steady-state velocity for this tilt; tick applies temporal gain."""
        magnitude = math.hypot(x, y)
        if magnitude <= self.deadzone:
            return 0.0, 0.0
        strength = (min(1.0, magnitude) - self.deadzone) / (1 - self.deadzone)
        speed = self.max_speed * strength ** 2
        return x / magnitude * speed, y / magnitude * speed

    def gain(self, held):
        if self.ramp_time == 0:
            return 1.0
        u = min(1.0, max(0.0, held / self.ramp_time))
        return self.start_ratio + (1 - self.start_ratio) * u*u*(3 - 2*u)

    def tick(self, x, y, dt):
        vx, vy = self.velocity(x, y)
        if not (vx or vy):
            self.reset()
            return
        dt = min(0.05, max(0.0, dt))
        if not dt:
            return
        magnitude = math.hypot(x, y)
        direction = (x / magnitude, y / magnitude)
        # A sharp turn (over 60 degrees) starts a new precision movement.
        if self.direction is not None and sum(a*b for a, b in zip(direction, self.direction)) < 0.5:
            self.reset()
        self.direction = direction
        # Midpoint sampling keeps the ramp practically independent of tick rate.
        gain = self.gain(self.held_time + dt / 2)
        self.held_time = min(self.ramp_time, self.held_time + dt)
        self.remainder_x += vx * gain * dt
        self.remainder_y += vy * gain * dt
        dx, dy = int(self.remainder_x), int(self.remainder_y)
        self.remainder_x -= dx
        self.remainder_y -= dy
        if dx or dy:
            self.move(dx, dy)


class CursorSensitivity:
    """Session-local cursor speed multiplier, independent of controller codes."""
    MIN_PERCENT = 25
    MAX_PERCENT = 250
    STEP = 25

    def __init__(self, engine, held_directions=()):
        self.engine = engine
        self.base_speed = engine.max_speed
        self.percent = 100
        self.held = set(held_directions)

    def update(self, direction, value):
        """Return True only when a new press actually changes sensitivity."""
        if direction not in (-1, 1):
            raise ValueError('Expected sensitivity direction -1 or 1')
        if value == 0:
            self.held.discard(direction)
            return False
        if value != 1 or direction in self.held:
            return False
        self.held.add(direction)
        new = max(self.MIN_PERCENT, min(self.MAX_PERCENT,
                                      self.percent + direction * self.STEP))
        if new == self.percent:
            return False
        self.percent = new
        self.engine.max_speed = self.base_speed * new / 100
        return True

    @property
    def initial_speed(self):
        return self.engine.max_speed * self.engine.gain(0)
