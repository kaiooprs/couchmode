"""Translate normalized trigger pressure to held mouse buttons."""


def normalize_trigger(value, minimum, maximum):
    if maximum <= minimum:
        raise ValueError('Invalid trigger range')
    return max(0.0, min(1.0, (value - minimum) / (maximum - minimum)))


class MouseButtons:
    def __init__(self, send, press_threshold=0.4, release_threshold=0.2):
        if not 0 <= release_threshold < press_threshold <= 1:
            raise ValueError('Invalid trigger thresholds')
        self.send = send
        self.press_threshold = press_threshold
        self.release_threshold = release_threshold
        self.armed = set()
        self.held = set()

    def update(self, button, pressure):
        if button not in (1, 3):
            raise ValueError('Unsupported trigger button')
        if button not in self.armed:
            if pressure <= self.release_threshold:
                self.armed.add(button)
            return
        if button in self.held:
            if pressure <= self.release_threshold:
                self.send(button, False)
                self.held.remove(button)
        elif pressure >= self.press_threshold:
            # Track before sending so cleanup can retry even after a partial failure.
            self.held.add(button)
            self.send(button, True)

    def release_all(self):
        self.armed.clear()
        error = None
        for button in sorted(self.held):
            try:
                self.send(button, False)
            except Exception as exc:
                if error is None:
                    error = exc
            else:
                self.held.remove(button)
        if error is not None:
            raise error
