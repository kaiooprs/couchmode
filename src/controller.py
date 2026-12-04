import time
from evdev import InputDevice, list_devices, ecodes


CONTROLLER_NAME = "DualSense Wireless Controller"


def find_controller():
    for path in list_devices(writable=False):
        device = None

        try:
            device = InputDevice(path)

            keys = device.capabilities().get(ecodes.EV_KEY, [])

            if (
                device.name == CONTROLLER_NAME
                and ecodes.BTN_MODE in keys
            ):
                return device

        except OSError:
            pass

        if device is not None:
            device.close()

    return None


def listen(on_event, on_connect):
    while True:
        controller = find_controller()

        if controller is None:
            time.sleep(2)
            continue

        print("DualSense connected.", flush=True)

        on_connect()

        try:
            for event in controller.read_loop():
                on_event(event)

        except OSError:
            print("DualSense disconnected.", flush=True)

        finally:
            controller.close()

        time.sleep(2)