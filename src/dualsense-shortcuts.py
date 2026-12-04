#!/usr/bin/env python3

import os
import fcntl
import time
import subprocess
from pathlib import Path
from evdev import InputDevice, list_devices, ecodes as e

# Prevent multiple running instances
lock_path = Path(os.environ["XDG_RUNTIME_DIR"]) / "couchmode.lock"
lock_file = open(lock_path, "w")

try:
    fcntl.flock(
        lock_file,
        fcntl.LOCK_EX | fcntl.LOCK_NB
    )
except BlockingIOError:
    print("CouchMode is already running.")
    raise SystemExit(1)

def find_controller():
    for path in list_devices(writable=False):
        try:
            device = InputDevice(path)

            if device.name == "DualSense Wireless Controller":
                return device

            device.close()
        except OSError:
            pass

    return None

while True:
    controller = find_controller()

    if controller is None:
        time.sleep(2)
        continue

    print("DualSense conectado!", flush=True)
    ps_pressed = False

    try:
        for event in controller.read_loop():

            if event.type != e.EV_KEY:
                continue

            if event.code == e.BTN_MODE:
                ps_pressed = event.value != 0

            elif ps_pressed and event.value == 1:

                # PS + Triangulo
                if event.code == e.BTN_NORTH:
                    subprocess.run([
                        str(Path(__file__).resolve().with_name("dualsense-toggle"))
                    ])

                # PS + Quadrado
                elif event.code == e.BTN_WEST:
                    subprocess.run([
                        "cinnamon-dbus-command",
                        "ToggleKeyboard"
                    ])

    except OSError:
        print("DualSense desconectado.", flush=True)

    finally:
        controller.close()

    time.sleep(2)
