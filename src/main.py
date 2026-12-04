from instance import single_instance
from controller import listen
from shortcuts import ShortcutManager
from backends import cinnamon_x11
from config import load_config


def main():

    actions = {
        "toggle_touchpad": cinnamon_x11.toggle_touchpad,
        "toggle_keyboard": cinnamon_x11.toggle_keyboard
    }

    try:
        with single_instance():

            modifier, bindings = load_config(actions)

            shortcuts = ShortcutManager(
                modifier,
                bindings
            )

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
