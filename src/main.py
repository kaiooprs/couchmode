from evdev import ecodes as e

from instance import single_instance
from shortcuts import ShortcutManager, execute_action
from backends import cinnamon_x11, pipewire
from backends.x11_input import get_active_window, activate_window
from config import load_config
from input_modes import InputMode, InputModeManager
from ui.quick_controls import QuickControls
from ui.virtual_keyboard import VirtualKeyboard
from ui.sounds import SoundManager
from gtk_runner import GtkRunner

import gi
gi.require_version("GdkX11", "3.0")
from gi.repository import GdkX11


def audio_action(action):
    def run():
        action()
        volume, muted = pipewire.get_volume()
        cinnamon_x11.show_volume_osd(volume, muted)
    return run


def main():
    try:
        with single_instance():
            sounds = SoundManager()
            quick_target = None
            keyboard_target = None

            def close_menu():
                input_manager.set_mode(InputMode.NORMAL)

            def menu_window_id():
                window = ui.window.get_window()
                return GdkX11.X11Window.get_xid(window) if window is not None else None

            def open_keyboard():
                nonlocal keyboard_target
                try:
                    active = get_active_window()
                    if input_manager.mode == InputMode.QUICK_CONTROLS:
                        if quick_target is None or active not in (quick_target, menu_window_id()):
                            raise RuntimeError("Original typing target is no longer active.")
                        target = quick_target
                    elif ui.window.get_visible() and active == menu_window_id():
                        # A direct shortcut during the previous menu's fade-out.
                        target = quick_target
                    else:
                        target = active
                    if target is None or target <= 0 or target == menu_window_id():
                        raise RuntimeError("No valid typing target.")
                    keyboard_target = target
                    input_manager.set_mode(InputMode.VIRTUAL_KEYBOARD)
                except Exception as error:
                    report_keyboard_error(error)

            def report_keyboard_error(error):
                print(f"Unable to open keyboard: {error}", flush=True)
                try:
                    cinnamon_x11.notify("Unable to open keyboard. Focus a text field and try again.")
                except Exception as notify_error:
                    print(notify_error, flush=True)
                close_menu()

            actions = {
                "toggle_touchpad": cinnamon_x11.toggle_touchpad,
                # Preserve the existing JSON action name and user bindings.
                "toggle_keyboard": open_keyboard,
                "volume_up": audio_action(pipewire.volume_up),
                "volume_down": audio_action(pipewire.volume_down),
                "toggle_mute": audio_action(pipewire.toggle_mute),
            }
            modifier, bindings = load_config(actions)
            shortcuts = ShortcutManager(modifier, bindings)

            def menu_audio_action(action):
                execute_action(action)
                ui.refresh()

            def show_keyboard(target, restore=False):
                # A delayed fade callback must never reopen a closed overlay.
                if (input_manager.mode != InputMode.VIRTUAL_KEYBOARD or
                        input_manager.pending_mode is not None):
                    return
                try:
                    if restore:
                        activate_window(target)
                    elif get_active_window() != target:
                        raise RuntimeError("Typing target changed before opening keyboard.")
                    keyboard.show(input_manager.capture.device, target)
                except Exception as error:
                    report_keyboard_error(error)

            def mode_changed(mode):
                nonlocal quick_target, keyboard_target
                if mode == InputMode.QUICK_CONTROLS:
                    keyboard.hide(immediate=True, sound=False)
                    try:
                        active = get_active_window()
                        if not (ui.window.get_visible() and active == menu_window_id()):
                            quick_target = active if active > 0 else None
                    except Exception as error:
                        quick_target = None
                        print(f"Unable to capture typing target: {error}", flush=True)
                    try:
                        ui.show()
                    except Exception as error:
                        print(f"Unable to show menu: {error}", flush=True)
                        close_menu()
                    return

                if mode == InputMode.VIRTUAL_KEYBOARD:
                    target = keyboard_target
                    if ui.window.get_visible():
                        allowed = [False]

                        def check_focus_before_hide():
                            # Do not override a user switching to a third window
                            # while the Quick Controls are fading out.
                            try:
                                allowed[0] = get_active_window() in (target, menu_window_id())
                            except Exception:
                                allowed[0] = False

                        def after_hide():
                            if (input_manager.mode != InputMode.VIRTUAL_KEYBOARD or
                                    input_manager.pending_mode is not None):
                                return
                            if allowed[0]:
                                show_keyboard(target, restore=True)
                            else:
                                report_keyboard_error(RuntimeError("Typing target changed during menu transition."))

                        # One opening sound for the new overlay, rather than a
                        # close cue immediately interrupted by the open cue.
                        ui.hide(sound=False, before_hide=check_focus_before_hide,
                                on_complete=after_hide)
                    else:
                        show_keyboard(target)
                    return

                # NORMAL: both overlays are disabled, with a fade if visible.
                keyboard_target = None
                if ui.window.get_visible():
                    ui.hide()
                if keyboard.window.get_visible():
                    keyboard.hide()

            def disconnected():
                nonlocal quick_target, keyboard_target
                quick_target = None
                keyboard_target = None
                ui.hide(immediate=True, sound=False)
                keyboard.hide(immediate=True, sound=False)
                sounds.stop_all()

            ui_actions = {
                "volume_up": lambda: menu_audio_action(pipewire.volume_up),
                "volume_down": lambda: menu_audio_action(pipewire.volume_down),
                "toggle_mute": lambda: menu_audio_action(pipewire.toggle_mute),
                "toggle_touchpad": lambda: execute_action(cinnamon_x11.toggle_touchpad),
                "keyboard": open_keyboard,
                "close": close_menu,
            }
            ui = QuickControls(actions=ui_actions, get_volume=pipewire.get_volume,
                               sounds=sounds)
            keyboard = VirtualKeyboard(sounds=sounds, on_close=close_menu)
            quick_bindings = {
                e.BTN_DPAD_UP: lambda: ui.move(dy=-1),
                e.BTN_DPAD_DOWN: lambda: ui.move(dy=1),
                e.BTN_DPAD_LEFT: lambda: ui.move(dx=-1),
                e.BTN_DPAD_RIGHT: lambda: ui.move(dx=1),
                e.BTN_SOUTH: ui.activate,
            }
            input_manager = InputModeManager(shortcuts=shortcuts,
                                             quick_bindings=quick_bindings,
                                             on_mode_change=mode_changed,
                                             keyboard=keyboard)
            runner = GtkRunner(input_manager=input_manager,
                               on_disconnect=disconnected)
            print("CouchMode started.", flush=True)
            runner.run()
    except RuntimeError as error:
        print(error)
        return 1
    except KeyboardInterrupt:
        print("\nCouchMode stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
