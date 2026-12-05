"""Headless tests of mode transitions, capture ownership and focus checks."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from evdev import ecodes as e
from input_modes import InputMode, InputModeManager
from shortcuts import ShortcutManager
from backends import x11_input


class FakeDevice:
    def __init__(self):
        self.keys = []
        self.grabs = 0
        self.releases = 0

    def active_keys(self):
        return self.keys

    def absinfo(self, axis):
        if axis in (e.ABS_HAT0X, e.ABS_HAT0Y):
            return SimpleNamespace(min=-1, max=1, value=0)
        return SimpleNamespace(min=0, max=255,
                               value=0 if axis in (e.ABS_Z, e.ABS_RZ) else 128)

    def grab(self):
        self.grabs += 1

    def ungrab(self):
        self.releases += 1


class ModeTests(unittest.TestCase):
    def setUp(self):
        self.device = FakeDevice()
        self.keyboard = Mock()
        self.changes = Mock()
        self.menu_action = Mock()
        self.other_shortcut = Mock()
        shortcuts = ShortcutManager(e.BTN_MODE, {
            e.BTN_WEST: lambda: self.manager.set_mode(InputMode.VIRTUAL_KEYBOARD),
            e.BTN_NORTH: self.other_shortcut,
        })
        self.manager = InputModeManager(shortcuts, {e.BTN_SOUTH: self.menu_action},
                                        self.changes, self.keyboard)
        self.manager.on_connect(self.device)

    def event(self, code, value, kind=e.EV_KEY):
        if kind == e.EV_KEY:
            if value == 1 and code not in self.device.keys:
                self.device.keys.append(code)
            elif value == 0 and code in self.device.keys:
                self.device.keys.remove(code)
        self.manager.handle_event(SimpleNamespace(type=kind, code=code, value=value))

    def tap(self, code):
        self.event(code, 1)
        self.event(code, 0)
        self.manager.apply_pending_mode()

    def open(self, mode):
        self.manager.set_mode(mode)
        self.manager.apply_pending_mode()
        self.assertEqual(self.manager.mode, mode)

    def test_ps_tap_opens_and_closes_menu(self):
        self.tap(e.BTN_MODE)
        self.assertEqual(self.manager.mode, InputMode.QUICK_CONTROLS)
        self.tap(e.BTN_MODE)
        self.assertEqual(self.manager.mode, InputMode.NORMAL)
        self.assertEqual((self.device.grabs, self.device.releases), (1, 1))

    def test_direct_keyboard_waits_for_release(self):
        self.event(e.BTN_MODE, 1)
        self.event(e.BTN_WEST, 1)
        self.manager.apply_pending_mode()
        self.assertEqual(self.manager.mode, InputMode.NORMAL)
        self.event(e.BTN_MODE, 0)
        self.manager.apply_pending_mode()
        self.assertEqual(self.device.grabs, 0)
        self.event(e.BTN_WEST, 0)
        self.manager.apply_pending_mode()
        self.assertEqual(self.manager.mode, InputMode.VIRTUAL_KEYBOARD)
        self.keyboard.handle_event.assert_not_called()

    def test_transfer_uses_same_grab(self):
        self.open(InputMode.QUICK_CONTROLS)
        self.event(e.BTN_SOUTH, 1)
        self.manager.set_mode(InputMode.VIRTUAL_KEYBOARD)
        self.manager.apply_pending_mode()
        self.assertEqual(self.manager.mode, InputMode.QUICK_CONTROLS)
        self.event(e.BTN_SOUTH, 0)
        self.manager.apply_pending_mode()
        self.assertEqual(self.manager.mode, InputMode.VIRTUAL_KEYBOARD)
        self.assertEqual((self.device.grabs, self.device.releases), (1, 0))
        self.keyboard.handle_event.assert_not_called()

    def test_raw_keyboard_events_and_tick(self):
        self.open(InputMode.VIRTUAL_KEYBOARD)
        self.event(e.ABS_X, 255, e.EV_ABS)
        self.event(e.SYN_REPORT, 0, e.EV_SYN)
        self.event(e.BTN_SOUTH, 1)
        self.event(e.BTN_SOUTH, 0)
        self.manager.tick()
        self.assertEqual(self.keyboard.handle_event.call_count, 4)
        self.keyboard.tick.assert_called_once()

    def test_circle_blocks_input_until_neutral(self):
        self.open(InputMode.VIRTUAL_KEYBOARD)
        self.event(e.BTN_EAST, 1)
        self.manager.tick()
        self.keyboard.block_input.assert_called_once()
        self.keyboard.tick.assert_not_called()
        self.manager.apply_pending_mode()
        self.assertEqual(self.device.releases, 0)
        self.event(e.BTN_EAST, 0)
        self.manager.apply_pending_mode()
        self.assertEqual(self.manager.mode, InputMode.NORMAL)
        self.assertEqual(self.device.releases, 1)

    def test_ps_closes_keyboard(self):
        self.open(InputMode.VIRTUAL_KEYBOARD)
        self.tap(e.BTN_MODE)
        self.assertEqual(self.manager.mode, InputMode.NORMAL)
        self.keyboard.suspend_input.assert_called_once()
        self.keyboard.handle_event.assert_not_called()

    def test_ps_combo_does_not_type_or_open_menu(self):
        self.open(InputMode.VIRTUAL_KEYBOARD)
        self.event(e.BTN_MODE, 1)
        self.event(e.BTN_WEST, 1)
        self.event(e.BTN_WEST, 0)
        self.manager.tick()
        self.event(e.BTN_MODE, 0)
        self.manager.apply_pending_mode()
        self.keyboard.handle_event.assert_not_called()
        self.keyboard.tick.assert_not_called()
        self.assertEqual(self.manager.mode, InputMode.VIRTUAL_KEYBOARD)

    def test_disconnect_clears_pending_mode(self):
        self.event(e.BTN_MODE, 1)
        self.event(e.BTN_WEST, 1)
        self.manager.on_disconnect()
        self.assertEqual(self.manager.mode, InputMode.NORMAL)
        self.assertIsNone(self.manager.pending_mode)
        self.assertIsNone(self.manager.capture.device)

    def test_normal_shortcuts_remain(self):
        self.event(e.BTN_MODE, 1)
        self.tap(e.BTN_NORTH)
        self.event(e.BTN_MODE, 0)
        self.manager.apply_pending_mode()
        self.other_shortcut.assert_called_once()
        self.assertEqual(self.manager.mode, InputMode.NORMAL)

    def test_keyboard_request_timeout(self):
        self.event(e.BTN_MODE, 1)
        self.event(e.BTN_WEST, 1)
        self.manager.pending_since -= 6
        self.manager.apply_pending_mode()
        self.assertIsNone(self.manager.pending_mode)
        self.assertEqual(self.manager.mode, InputMode.NORMAL)


class FocusTests(unittest.TestCase):
    @patch.object(x11_input, 'run_xdotool')
    @patch.object(x11_input, 'get_active_window', side_effect=[11, 42])
    def test_restore_target(self, active, command):
        x11_input.activate_window(42)
        command.assert_called_once_with('windowactivate', '--sync', '42')

    @patch.object(x11_input, 'run_xdotool')
    @patch.object(x11_input, 'get_active_window', return_value=11)
    def test_failed_restore_is_rejected(self, active, command):
        with self.assertRaises(RuntimeError):
            x11_input.activate_window(42)

    @patch.object(x11_input, 'run_xdotool')
    @patch.object(x11_input, 'get_active_window', return_value=11)
    def test_no_typing_if_focus_changes(self, active, command):
        target = x11_input.KeyboardTarget()
        target.window_id = 42
        with self.assertRaises(RuntimeError):
            target.type_text('x')
        command.assert_not_called()


if __name__ == '__main__':
    unittest.main(verbosity=2)
