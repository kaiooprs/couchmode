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


def listen(on_event, on_connect, on_disconnect):

    while True:
        controller = find_controller()

        if controller is None:
            time.sleep(2)
            continue

        print("DualSense connected.", flush=True)

        try:
            on_connect(controller)

            for event in controller.read_loop():

                if (
                    event.type == ecodes.EV_SYN
                    and event.code == ecodes.SYN_DROPPED
                ):
                    print(
                        "Input synchronization lost.",
                        flush=True
                    )
                    break

                on_event(event)

        except OSError as error:
            print(
                f"Controller connection ended: {error}",
                flush=True
            )

        finally:
            controller.close()
            on_disconnect()

        time.sleep(2)
