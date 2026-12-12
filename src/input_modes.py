import time
import subprocess
from enum import Enum, auto
from evdev import ecodes as e

from gesture_manager import GestureManager
from input_events import InputNormalizer
from input_capture import InputCapture
from shortcuts import execute_action
from navigation import NavigationController


class InputMode(Enum):
    NORMAL = auto()
    QUICK_CONTROLS = auto()
    VIRTUAL_KEYBOARD = auto()
    DESKTOP = auto()


class InputModeManager:
    def __init__(self, shortcuts, quick_bindings, on_mode_change, keyboard, desktop=None, open_keyboard=None):
        self.shortcuts = shortcuts
        self.quick_bindings = quick_bindings
        self.on_mode_change = on_mode_change
        self.keyboard = keyboard
        self.desktop = desktop
        self.open_keyboard = open_keyboard
        self.normalizer = InputNormalizer()
        self.gestures = GestureManager()
        self.capture = InputCapture()
        self.quick_navigation = None
        self.reset()

    def reset(self):
        self.mode = InputMode.NORMAL
        self.pending_mode = None
        self.pending_since = None
        self.reset_inputs()

    def reset_inputs(self):
        self.shortcuts.reset()
        self.normalizer.reset()
        self.gestures.reset()
        if self.quick_navigation is not None:
            self.quick_navigation.reset()

    def on_connect(self, device):
        self.reset()
        self.capture.attach(device)
        self.quick_navigation = NavigationController(device, self.move_quick_controls)

    def on_disconnect(self):
        try:
            if self.desktop is not None:
                self.desktop.end()
        finally:
            self.capture.detach()
            self.reset()
            self.quick_navigation = None

    def return_mode(self):
        return InputMode.DESKTOP if self.desktop is not None and self.desktop.active else InputMode.NORMAL

    def toggle_desktop(self):
        if self.desktop is None:
            return
        self.set_mode(InputMode.NORMAL if self.desktop.active else InputMode.DESKTOP)

    def set_mode(self, mode):
        if self.mode == mode or self.pending_mode == mode:
            return
        if self.mode == InputMode.DESKTOP and self.desktop is not None:
            self.desktop.pause()
        self.pending_mode = mode
        self.pending_since = time.monotonic()
        if self.quick_navigation is not None:
            self.quick_navigation.reset()
        if self.mode == InputMode.VIRTUAL_KEYBOARD:
            self.keyboard.block_input()

    def cancel_pending(self):
        self.pending_mode = None
        self.pending_since = None
        self.reset_inputs()

    def apply_pending_mode(self):
        if self.pending_mode is None:
            return
        target = self.pending_mode
        if not self.capture.is_neutral():
            if target == InputMode.NORMAL:
                return
            # A keyboard request normally begins with PS+Square or X held.
            # Wait for their release rather than rejecting the shortcut.
            if ((target in (InputMode.VIRTUAL_KEYBOARD, InputMode.DESKTOP) or self.mode == InputMode.DESKTOP) and
                    time.monotonic() - self.pending_since < 5.0):
                return
            self.cancel_pending()
            if self.mode == InputMode.DESKTOP:
                self.desktop.resume(self.capture.device)
            print("Release all controller inputs before opening CouchMode.", flush=True)
            return

        try:
            if target == InputMode.NORMAL:
                if self.desktop is not None and self.desktop.active:
                    self.desktop.end()
                self.capture.release()
            else:
                # acquire() is idempotent: keep the grab across overlays.
                self.capture.acquire()
                if target == InputMode.DESKTOP:
                    if self.desktop is None:
                        raise RuntimeError("Desktop Mode is unavailable.")
                    self.desktop.begin(self.capture.device)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            self.cancel_pending()
            print(f"Unable to change controller capture: {error}", flush=True)
            if self.mode == InputMode.NORMAL:
                self.capture.release()
            elif self.desktop is not None and self.desktop.active and target == InputMode.DESKTOP:
                # A failed resume is unsafe; disconnect via runner cleanup.
                raise RuntimeError("Unable to resume desktop session") from error
            if target == InputMode.NORMAL:
                # Let the runner disconnect/close the device on an ungrab failure.
                raise
            return

        self.cancel_pending()
        self.mode = target
        print(f"Input mode: {target.name}", flush=True)
        execute_action(lambda: self.on_mode_change(target))

    def toggle_quick_controls(self):
        self.set_mode(InputMode.QUICK_CONTROLS if self.mode in (InputMode.NORMAL, InputMode.DESKTOP)
                      else self.return_mode())

    def handle_event(self, event):
        if self.pending_mode is not None:
            return
        if self.mode == InputMode.VIRTUAL_KEYBOARD:
            self.handle_keyboard_event(event)
            return
        for code, value in self.normalizer.normalize(event):
            if self.pending_mode is None:
                self.handle_button(code, value)

        if (self.mode == InputMode.DESKTOP and self.pending_mode is None
                and not self.gestures.ps_pressed and event.code != e.BTN_MODE):
            self.desktop.handle_event(event)

        if (self.mode == InputMode.QUICK_CONTROLS and
                self.pending_mode is None and not self.gestures.ps_pressed and
                self.quick_navigation is not None):
            self.quick_navigation.handle_event(event)

    def move_quick_controls(self, dx, dy):
        if (self.mode != InputMode.QUICK_CONTROLS or
                self.pending_mode is not None or self.gestures.ps_pressed):
            return
        code = {
            (-1, 0): e.BTN_DPAD_LEFT,
            (1, 0): e.BTN_DPAD_RIGHT,
            (0, -1): e.BTN_DPAD_UP,
            (0, 1): e.BTN_DPAD_DOWN,
        }.get((dx, dy))
        action = self.quick_bindings.get(code)
        if action is not None:
            execute_action(action)

    def handle_keyboard_event(self, event):
        if event.type == e.EV_KEY:
            if event.code == e.BTN_MODE and event.value == 1:
                self.keyboard.suspend_input()
            if self.gestures.handle_button(event.code, event.value):
                self.set_mode(self.return_mode())
                return
            if event.code == e.BTN_MODE or self.gestures.ps_pressed:
                return
            if event.code == e.BTN_EAST and event.value == 1:
                self.set_mode(self.return_mode())
                return
        if not self.gestures.ps_pressed:
            self.keyboard.handle_event(event)

    def handle_button(self, code, value):
        if self.mode == InputMode.DESKTOP and code == e.BTN_MODE and value == 1:
            self.desktop.pause()
        if (self.mode == InputMode.QUICK_CONTROLS and code == e.BTN_MODE
                and value == 1 and self.quick_navigation is not None):
            self.quick_navigation.reset()
        if self.gestures.handle_button(code, value):
            self.shortcuts.reset()
            self.toggle_quick_controls()
            return
        if self.mode == InputMode.NORMAL:
            self.shortcuts.handle_button(code, value)
            return
        if self.mode == InputMode.DESKTOP:
            was_modifier = self.shortcuts.modifier_pressed
            if code == self.shortcuts.modifier or was_modifier or self.gestures.ps_pressed:
                self.shortcuts.handle_button(code, value)
                if code == e.BTN_MODE and value == 0 and self.pending_mode is None:
                    self.desktop.resume(self.capture.device)
                return
            if value == 1 and code == e.BTN_EAST:
                self.set_mode(InputMode.NORMAL)
            elif value == 1 and code == e.BTN_WEST and self.open_keyboard is not None:
                execute_action(self.open_keyboard)
            return
        if self.mode == InputMode.QUICK_CONTROLS:
            if self.gestures.ps_pressed or value != 1 or code == e.BTN_MODE:
                return
            if code == e.BTN_EAST:
                back = self.quick_bindings.get(code)
                if back is None:
                    self.set_mode(self.return_mode())
                else:
                    execute_action(back)
                return
            # Raw directional events belong only to NavigationController.
            if code in NavigationController.DPAD:
                return
            action = self.quick_bindings.get(code)
            if action is not None:
                execute_action(action)

    def tick(self):
        if self.desktop is not None:
            self.desktop.retry_restore()
        if self.pending_mode is not None or self.gestures.ps_pressed:
            return
        if self.mode == InputMode.DESKTOP:
            self.desktop.tick()
        elif self.mode == InputMode.VIRTUAL_KEYBOARD:
            self.keyboard.tick()
        elif self.mode == InputMode.QUICK_CONTROLS and self.quick_navigation is not None:
            self.quick_navigation.tick()
