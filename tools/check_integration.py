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

    def capabilities(self, absinfo=False):
        return {e.EV_ABS: [e.ABS_X, e.ABS_Y]}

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
        self.right = Mock()
        self.down = Mock()
        shortcuts = ShortcutManager(e.BTN_MODE, {
            e.BTN_WEST: lambda: self.manager.set_mode(InputMode.VIRTUAL_KEYBOARD),
            e.BTN_NORTH: self.other_shortcut,
        })
        self.manager = InputModeManager(shortcuts, {e.BTN_SOUTH: self.menu_action,
                                        e.BTN_DPAD_RIGHT: self.right,
                                        e.BTN_DPAD_DOWN: self.down},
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


    def sync(self):
        self.event(e.SYN_REPORT, 0, e.EV_SYN)

    def test_quick_stick_and_repeat(self):
        self.open(InputMode.QUICK_CONTROLS)
        with patch('navigation.time.monotonic', return_value=10):
            self.event(e.ABS_X, 255, e.EV_ABS)
            self.sync()
            self.right.assert_called_once()
            self.manager.tick()
            self.right.assert_called_once()
        with patch('navigation.time.monotonic', return_value=10.36):
            self.manager.tick()
            self.assertEqual(self.right.call_count, 2)
            self.event(e.ABS_X, 128, e.EV_ABS)
            self.sync()
        with patch('navigation.time.monotonic', return_value=12):
            self.manager.tick()
            self.assertEqual(self.right.call_count, 2)

    def test_quick_hat_does_not_double_move(self):
        self.open(InputMode.QUICK_CONTROLS)
        self.event(e.ABS_HAT0X, 1, e.EV_ABS)
        self.sync()
        self.right.assert_called_once()
        self.event(e.ABS_HAT0X, 0, e.EV_ABS)
        self.sync()
        self.right.assert_called_once()

    def test_quick_digital_dpad_does_not_double_move(self):
        self.open(InputMode.QUICK_CONTROLS)
        self.event(e.BTN_DPAD_RIGHT, 1)
        self.sync()
        self.event(e.BTN_DPAD_RIGHT, 0)
        self.sync()
        self.right.assert_called_once()

    def test_quick_dpad_priority(self):
        self.open(InputMode.QUICK_CONTROLS)
        self.event(e.ABS_X, 255, e.EV_ABS)
        self.sync()
        self.event(e.ABS_HAT0Y, 1, e.EV_ABS)
        self.sync()
        self.right.assert_called_once()
        self.down.assert_called_once()

    def test_quick_ps_cancels_repeat(self):
        self.open(InputMode.QUICK_CONTROLS)
        self.event(e.ABS_X, 255, e.EV_ABS)
        self.sync()
        self.event(e.BTN_MODE, 1)
        self.event(e.ABS_HAT0Y, 1, e.EV_ABS)
        self.sync()
        self.event(e.ABS_HAT0Y, 0, e.EV_ABS)
        self.sync()
        self.event(e.BTN_MODE, 0)
        self.manager.tick()
        self.right.assert_called_once()
        self.down.assert_not_called()
        self.assertEqual(self.manager.mode, InputMode.QUICK_CONTROLS)
        self.assertIsNone(self.manager.pending_mode)

    def test_quick_close_cancels_repeat(self):
        self.open(InputMode.QUICK_CONTROLS)
        self.event(e.ABS_X, 255, e.EV_ABS)
        self.sync()
        self.event(e.BTN_EAST, 1)
        self.manager.tick()
        self.right.assert_called_once()
        self.assertEqual(self.manager.quick_navigation.direction, (0, 0))

    def test_normal_stick_does_not_move_menu(self):
        self.event(e.ABS_X, 255, e.EV_ABS)
        self.sync()
        self.manager.tick()
        self.right.assert_not_called()

    def test_quick_disconnect_resets_navigation(self):
        self.open(InputMode.QUICK_CONTROLS)
        self.event(e.ABS_X, 255, e.EV_ABS)
        self.sync()
        self.manager.on_disconnect()
        self.manager.tick()
        self.assertIsNone(self.manager.quick_navigation)
        self.right.assert_called_once()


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



class WindowMenuTests(unittest.TestCase):
    def setUp(self):
        from backends import window_manager
        self.backend = window_manager

    def test_menu_close_uses_original_id(self):
        with patch.object(self.backend, 'get_switchable_windows', return_value=[42, 99]), \
             patch.object(self.backend, 'query') as query:
            self.backend.perform_menu_action('close_window', 42)
            query.assert_called_once_with('wmctrl', '-i', '-c', '0x2a')

    def test_menu_rejects_missing_original_window(self):
        with patch.object(self.backend, 'get_switchable_windows', return_value=[99]), \
             patch.object(self.backend, 'query') as query:
            with self.assertRaises(RuntimeError):
                self.backend.perform_menu_action('close_window', 42)
            query.assert_not_called()

    def test_menu_fullscreen_uses_original_id(self):
        with patch.object(self.backend, 'get_switchable_windows', return_value=[42, 99]), \
             patch.object(self.backend, 'query') as query:
            self.backend.perform_menu_action('toggle_fullscreen', 42)
            query.assert_called_once_with('wmctrl', '-i', '-r', '0x2a', '-b', 'toggle,fullscreen')

    def test_menu_switch_uses_original_position(self):
        with patch.object(self.backend, 'get_switchable_windows', return_value=[42, 99, 123]), \
             patch.object(self.backend, 'query') as query:
            self.backend.perform_menu_action('previous_window', 42)
            query.assert_called_once_with('wmctrl', '-i', '-a', '0x7b')

    def test_menu_desktop_without_target(self):
        with patch.object(self.backend, 'toggle_desktop') as toggle:
            self.backend.perform_menu_action('toggle_desktop', None)
            toggle.assert_called_once_with()

    def test_menu_target_title(self):
        with patch.object(self.backend, 'query', return_value='  Editor\nExample  ') as query:
            self.assertEqual(self.backend.menu_target_title(42), 'Editor Example')
            query.assert_called_once_with('xdotool', 'getwindowname', '42')



class MenuBackTests(unittest.TestCase):
    def test_circle_can_return_to_submenu_without_releasing_grab(self):
        case = ModeTests()
        case.setUp()
        back = Mock()
        case.manager.quick_bindings[e.BTN_EAST] = back
        case.open(InputMode.QUICK_CONTROLS)
        case.tap(e.BTN_EAST)
        back.assert_called_once_with()
        self.assertEqual(case.manager.mode, InputMode.QUICK_CONTROLS)
        self.assertEqual(case.device.releases, 0)


class PersistentWindowTests(unittest.TestCase):
    def setUp(self):
        from backends import window_manager
        self.backend = window_manager
        self.session = window_manager.PersistentWindowSession()
        self.desktop = False
        self.active = 42
        self.windows = [42, 99, 123]
        self.fullscreen = False
        for name, value in (
            ('is_desktop_visible', lambda: self.desktop),
            ('get_switchable_windows', lambda: list(self.windows)),
            ('get_active_window', lambda: self.active),
        ):
            p = patch.object(self.backend, name, side_effect=value)
            p.start()
            self.addCleanup(p.stop)
        self.query = Mock(side_effect=self.command)
        p = patch.object(self.backend, 'query', self.query)
        p.start()
        self.addCleanup(p.stop)

    def command(self, *args):
        if args[0] == 'xprop':
            return '_NET_WM_STATE_FULLSCREEN' if self.fullscreen else '_NET_WM_STATE ='
        return ''

    def test_switch_updates_target_only_after_activation(self):
        self.session.begin('next_window', 42)
        self.query.assert_called_once_with('wmctrl', '-i', '-a', '0x63')
        self.assertFalse(self.session.poll())
        self.active = 99
        self.assertTrue(self.session.poll())
        self.assertEqual(self.session.refresh(), 99)

    def test_two_switches_are_circular(self):
        self.active = 123
        self.session.begin('next_window', 123)
        self.active = 42
        self.assertTrue(self.session.poll())
        self.session.refresh()
        self.session.begin('previous_window', 42)
        self.query.assert_called_with('wmctrl', '-i', '-a', '0x7b')

    def test_desktop_restore_waits_and_reactivates_original(self):
        self.session.begin('toggle_desktop', 42)
        self.query.assert_called_with('wmctrl', '-k', 'on')
        self.assertFalse(self.session.poll())
        self.desktop = True
        self.active = 0
        self.assertTrue(self.session.poll())
        self.assertIsNone(self.session.refresh())
        self.assertEqual(self.session.title(), 'Desktop')
        # The saved target survives closing and reopening the menu.
        self.session.cancel()
        self.session.refresh()
        self.session.begin('toggle_desktop', None)
        self.query.assert_called_with('wmctrl', '-k', 'off')
        self.assertFalse(self.session.poll())
        self.desktop = False
        self.active = 99
        self.assertFalse(self.session.poll())
        self.query.assert_called_with('wmctrl', '-i', '-a', '0x2a')
        self.active = 42
        self.assertTrue(self.session.poll())
        self.assertEqual(self.session.refresh(), 42)

    def test_missing_desktop_restore_target_is_not_activated(self):
        self.desktop = True
        self.session.restore_target = 42
        self.windows.remove(42)
        self.session.begin('toggle_desktop', None)
        self.desktop = False
        self.assertTrue(self.session.poll())
        self.query.assert_called_once_with('wmctrl', '-k', 'off')

    def test_external_show_desktop_can_be_restored(self):
        self.desktop = True
        self.session.refresh()
        self.session.begin('toggle_desktop', None)
        self.desktop = False
        self.assertTrue(self.session.poll())
        self.query.assert_called_once_with('wmctrl', '-k', 'off')

    def test_desktop_switch_exits_desktop_before_activation(self):
        self.desktop = True
        self.active = 0
        self.session.begin('next_window', None)
        self.query.assert_called_once_with('wmctrl', '-k', 'off')
        self.assertFalse(self.session.poll())
        self.desktop = False
        self.assertFalse(self.session.poll())
        self.query.assert_called_with('wmctrl', '-i', '-a', '0x2a')
        self.active = 42
        self.assertTrue(self.session.poll())

    def test_cancel_prevents_deferred_activation(self):
        self.desktop = True
        self.session.restore_target = 42
        self.session.begin('toggle_desktop', None)
        self.session.cancel()
        self.desktop = False
        self.active = 99
        self.assertTrue(self.session.poll())
        self.query.assert_called_once_with('wmctrl', '-k', 'off')

    def test_close_rejects_changed_focus(self):
        self.active = 99
        with self.assertRaises(RuntimeError):
            self.session.begin('close_window', 42)
        self.query.assert_not_called()

    def test_close_refreshes_to_actual_active_window(self):
        self.session.begin('close_window', 42)
        self.query.assert_called_once_with('wmctrl', '-i', '-c', '0x2a')
        self.assertFalse(self.session.poll())
        self.windows.remove(42)
        self.active = 99
        self.assertTrue(self.session.poll())
        self.assertEqual(self.session.refresh(), 99)

    def test_fullscreen_uses_displayed_active_window(self):
        self.session.begin('toggle_fullscreen', 42)
        self.query.assert_called_with('wmctrl', '-i', '-r', '0x2a', '-b', 'add,fullscreen')
        self.assertFalse(self.session.poll())
        self.fullscreen = True
        self.assertTrue(self.session.poll())
        self.session.begin('toggle_fullscreen', 42)
        self.query.assert_called_with('wmctrl', '-i', '-r', '0x2a', '-b', 'remove,fullscreen')

    def test_empty_window_list_is_safe(self):
        self.windows = []
        self.session.begin('next_window', None)
        self.assertTrue(self.session.poll())
        self.query.assert_not_called()

    def test_window_action_does_not_release_controller(self):
        case = ModeTests()
        case.setUp()
        case.open(InputMode.QUICK_CONTROLS)
        case.manager.quick_bindings[e.BTN_SOUTH] = lambda: self.session.begin('next_window', 42)
        case.tap(e.BTN_SOUTH)
        self.assertEqual(case.manager.mode, InputMode.QUICK_CONTROLS)
        self.assertEqual(case.device.releases, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
