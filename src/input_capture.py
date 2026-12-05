from evdev import ecodes as e


class InputCapture:

    def __init__(self):
        self.device = None
        self.grabbed = False

    def attach(self, device):
        self.device = device
        self.grabbed = False

    def detach(self):
        self.device = None
        self.grabbed = False

    def is_neutral(self):

        if self.device is None:
            return False

        if self.device.active_keys():
            return False

        for axis in (e.ABS_HAT0X, e.ABS_HAT0Y):
            if self.device.absinfo(axis).value != 0:
                return False

        for axis in (
            e.ABS_X, e.ABS_Y,
            e.ABS_RX, e.ABS_RY
        ):
            info = self.device.absinfo(axis)

            center = (info.min + info.max) / 2
            tolerance = (info.max - info.min) * 0.08

            if abs(info.value - center) > tolerance:
                return False

        for axis in (e.ABS_Z, e.ABS_RZ):
            info = self.device.absinfo(axis)

            if info.value > info.min + 2:
                return False

        return True

    def acquire(self):

        if self.device is None:
            raise RuntimeError("Controller not connected.")

        if not self.grabbed:
            self.device.grab()
            self.grabbed = True

            print("Controller captured.", flush=True)

    def release(self):

        if self.device is not None and self.grabbed:
            self.device.ungrab()
            self.grabbed = False

            print("Controller released.", flush=True)
