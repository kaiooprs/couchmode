import time


class KeyRepeater:
    """Repeat one successful action at a time, without blocking the UI."""

    def __init__(self, initial_delay=0.400, interval=0.045, clock=time.monotonic):
        if initial_delay <= 0 or interval <= 0:
            raise ValueError("Repeat timings must be positive.")
        self.initial_delay = initial_delay
        self.interval = interval
        self.clock = clock
        self.cancel()

    def start(self, button, action):
        self.button = button
        self.action = action
        self.deadline = self.clock() + self.initial_delay

    def release(self, button):
        if button == self.button:
            self.cancel()

    def cancel(self):
        self.button = None
        self.action = None
        self.deadline = None

    def tick(self):
        if self.action is None or self.clock() < self.deadline:
            return
        if not self.action():
            self.cancel()
        elif self.action is not None:
            # Schedule from completion; never catch up in bursts.
            self.deadline = self.clock() + self.interval
