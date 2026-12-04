from evdev import ecodes as e

from instance import single_instance
from controller import listen
from shortcuts import ShortcutManager
from backends import cinnamon_x11


def main():
    bindings = {
        e.BTN_NORTH: cinnamon_x11.toggle_touchpad,
        e.BTN_WEST: cinnamon_x11.toggle_keyboard
    }

    shortcuts = ShortcutManager(bindings)

    try:
        with single_instance():
            print("CouchMode started.", flush=True)

            listen(
                on_event=shortcuts.handle_event,
                on_connect=shortcuts.reset
            )

    except RuntimeError as error:
        print(error)
        return 1

    except KeyboardInterrupt:
        print("\nCouchMode stopped.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())