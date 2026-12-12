"""Headless tests for Desktop Mode lifecycle and input isolation."""
import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
import subprocess
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from evdev import ecodes as e
from desktop_mode import DesktopMode
from backends import cinnamon_x11
from input_modes import InputMode, InputModeManager
from shortcuts import ShortcutManager
from check_integration import FakeDevice


class Device(FakeDevice):
    def __init__(self):
        super().__init__()
        self.values = {}

    def capabilities(self, absinfo=False):
        return {e.EV_ABS: [e.ABS_X, e.ABS_Y, e.ABS_RX, e.ABS_RY, e.ABS_Z, e.ABS_RZ]}

    def absinfo(self, axis):
        info = super().absinfo(axis)
        info.value = self.values.get(axis, info.value)
        return info


class Touchpad:
    def __init__(self, state=True):
        self.state = state
        self.changes = []

    def get_touchpad_enabled(self):
        return self.state

    def set_touchpad_enabled(self, state):
        if self.state is None:
            raise RuntimeError('No touchpad')
        self.state = state
        self.changes.append(state)


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.device = Device()
        self.touchpad = Touchpad()
        self.pointer = Mock()
        self.now = 1.
        self.desktop = DesktopMode(lambda: self.pointer, self.touchpad, lambda: self.now)
        self.keyboard = Mock()
        self.global_action = Mock()
        self.menu_action = Mock()
        self.shortcuts = ShortcutManager(e.BTN_MODE, {
            e.BTN_SOUTH: lambda: self.manager.toggle_desktop(),
            e.BTN_WEST: lambda: self.manager.set_mode(InputMode.VIRTUAL_KEYBOARD),
            e.BTN_TR: self.global_action,
        })
        self.manager = InputModeManager(self.shortcuts, {e.BTN_SOUTH: self.menu_action}, Mock(), self.keyboard,
                                        desktop=self.desktop, open_keyboard=lambda: self.manager.set_mode(InputMode.VIRTUAL_KEYBOARD))
        self.manager.on_connect(self.device)

    def event(self, code, value, kind=e.EV_KEY):
        if kind == e.EV_KEY:
            if value == 1 and code not in self.device.keys:
                self.device.keys.append(code)
            elif value == 0 and code in self.device.keys:
                self.device.keys.remove(code)
        else:
            self.device.values[code] = value
        self.manager.handle_event(SimpleNamespace(type=kind, code=code, value=value))

    def tap(self, code):
        self.event(code, 1)
        self.event(code, 0)
        self.manager.apply_pending_mode()

    def combo(self, code):
        self.event(e.BTN_MODE, 1)
        self.event(code, 1)
        self.manager.apply_pending_mode()
        self.event(code, 0)
        self.event(e.BTN_MODE, 0)
        self.manager.apply_pending_mode()

    def enter(self):
        self.combo(e.BTN_SOUTH)
        self.assertEqual(self.manager.mode, InputMode.DESKTOP)
        self.manager.tick()

    def test_default_sensitivity(self):
        self.enter()
        self.assertEqual(self.desktop.percent, 125)
        self.assertEqual(self.desktop.engine.max_speed, 875)
        self.assertEqual(self.desktop.sensitivity.initial_speed, 437.5)

    def test_toggle_touchpad_restored(self):
        self.enter()
        self.assertFalse(self.touchpad.state)
        self.combo(e.BTN_SOUTH)
        self.assertTrue(self.touchpad.state)
        self.assertEqual(self.manager.mode, InputMode.NORMAL)
        self.assertEqual((self.device.grabs, self.device.releases), (1, 1))

    def test_previous_disabled_is_not_enabled(self):
        self.touchpad.state = False
        self.enter()
        self.tap(e.BTN_EAST)
        self.assertFalse(self.touchpad.state)
        self.assertNotIn(True, self.touchpad.changes)

    def test_no_touchpad_is_supported(self):
        self.touchpad.state = None
        self.enter()
        self.tap(e.BTN_EAST)
        self.assertEqual(self.touchpad.changes, [])

    def test_menu_keeps_session_and_grab(self):
        self.enter()
        self.tap(e.BTN_MODE)
        self.assertEqual(self.manager.mode, InputMode.QUICK_CONTROLS)
        self.assertFalse(self.desktop.running)
        self.assertFalse(self.touchpad.state)
        self.tap(e.BTN_MODE)
        self.assertTrue(self.desktop.running)
        self.assertEqual(self.manager.mode, InputMode.DESKTOP)
        self.assertEqual((self.device.grabs, self.device.releases), (1, 0))

    def test_keyboard_returns_to_desktop(self):
        self.enter()
        self.tap(e.BTN_WEST)
        self.assertEqual(self.manager.mode, InputMode.VIRTUAL_KEYBOARD)
        self.assertFalse(self.desktop.running)
        self.tap(e.BTN_EAST)
        self.assertEqual(self.manager.mode, InputMode.DESKTOP)
        self.assertTrue(self.desktop.running)
        self.assertFalse(self.touchpad.state)
        self.assertEqual(self.device.grabs, 1)

    def test_menu_can_enable_and_disable(self):
        self.tap(e.BTN_MODE)
        self.manager.toggle_desktop()
        self.manager.apply_pending_mode()
        self.assertEqual(self.manager.mode, InputMode.DESKTOP)
        self.tap(e.BTN_MODE)
        self.manager.toggle_desktop()
        self.manager.apply_pending_mode()
        self.assertEqual(self.manager.mode, InputMode.NORMAL)
        self.assertTrue(self.touchpad.state)

    def test_ps_combo_does_not_change_sensitivity(self):
        self.enter()
        self.combo(e.BTN_TR)
        self.global_action.assert_called_once()
        self.assertEqual(self.desktop.percent, 125)
        self.assertTrue(self.desktop.running)
        self.tap(e.BTN_TR)
        self.assertEqual(self.desktop.percent, 150)

    def test_sensitivity_survives_overlay_and_reentry(self):
        self.enter()
        self.tap(e.BTN_TR)
        self.tap(e.BTN_MODE)
        self.tap(e.BTN_MODE)
        self.assertEqual(self.desktop.percent, 150)
        self.tap(e.BTN_EAST)
        self.enter()
        self.assertEqual(self.desktop.engine.max_speed, 1050)

    def test_mouse_buttons_released_before_overlay(self):
        self.enter()
        self.event(e.ABS_RZ, 255, e.EV_ABS)
        self.pointer.button.assert_called_with(1, True)
        self.event(e.BTN_MODE, 1)
        self.pointer.button.assert_called_with(1, False)
        self.event(e.BTN_MODE, 0)
        self.event(e.ABS_RZ, 0, e.EV_ABS)
        self.manager.apply_pending_mode()
        self.assertEqual(self.manager.mode, InputMode.QUICK_CONTROLS)
        self.assertFalse(self.desktop.running)

    def test_overlay_has_no_pointer_motion(self):
        self.enter()
        self.tap(e.BTN_MODE)
        self.event(e.ABS_X, 255, e.EV_ABS)
        self.now += .1
        self.manager.tick()
        self.pointer.move.assert_not_called()

    def test_disconnect_releases_button_and_restores_touchpad(self):
        self.enter()
        self.event(e.ABS_RZ, 255, e.EV_ABS)
        self.manager.on_disconnect()
        self.pointer.button.assert_called_with(1, False)
        self.pointer.close.assert_called_once()
        self.assertTrue(self.touchpad.state)
        self.assertEqual(self.manager.mode, InputMode.NORMAL)

    def test_disconnected_touchpad_restored_after_reconnect(self):
        self.enter()
        self.touchpad.state = None
        self.manager.on_disconnect()
        self.assertTrue(self.desktop.restore_pending)
        self.touchpad.state = False
        self.manager.on_connect(Device())
        self.manager.tick()
        self.assertTrue(self.touchpad.state)
        self.assertIsNone(self.desktop.restore_pending)

    def test_entry_failure_releases_grab(self):
        self.desktop.pointer_factory = Mock(side_effect=RuntimeError('No X11'))
        self.combo(e.BTN_SOUTH)
        self.assertEqual(self.manager.mode, InputMode.NORMAL)
        self.assertEqual((self.device.grabs, self.device.releases), (1, 1))
        self.assertTrue(self.touchpad.state)

    def test_disable_failure_rolls_back(self):
        self.touchpad.set_touchpad_enabled = Mock(side_effect=RuntimeError('Disable failed'))
        self.combo(e.BTN_SOUTH)
        self.assertEqual(self.manager.mode, InputMode.NORMAL)
        self.assertEqual(self.device.releases, 1)
        self.pointer.close.assert_called_once()

    def test_clicks_not_repeated_after_ps_combo(self):
        self.enter()
        self.event(e.BTN_MODE, 1)
        self.event(e.ABS_RZ, 255, e.EV_ABS)
        self.event(e.BTN_TR, 1)
        self.event(e.BTN_TR, 0)
        self.event(e.BTN_MODE, 0)
        self.pointer.button.assert_not_called()
        self.event(e.ABS_RZ, 0, e.EV_ABS)
        self.event(e.ABS_RZ, 255, e.EV_ABS)
        self.pointer.button.assert_called_once_with(1, True)


    def test_keyboard_shortcut_from_desktop(self):
        self.enter()
        self.combo(e.BTN_WEST)
        self.assertEqual(self.manager.mode, InputMode.VIRTUAL_KEYBOARD)
        self.assertFalse(self.desktop.running)
        self.tap(e.BTN_MODE)
        self.assertEqual(self.manager.mode, InputMode.DESKTOP)
        self.assertTrue(self.desktop.running)
        self.assertEqual((self.device.grabs, self.device.releases), (1, 0))

    def test_keyboard_from_quick_controls_returns_to_desktop(self):
        self.enter()
        self.tap(e.BTN_MODE)
        self.manager.quick_bindings[e.BTN_SOUTH] = lambda: self.manager.set_mode(InputMode.VIRTUAL_KEYBOARD)
        self.tap(e.BTN_SOUTH)
        self.assertEqual(self.manager.mode, InputMode.VIRTUAL_KEYBOARD)
        self.assertFalse(self.touchpad.state)
        self.tap(e.BTN_EAST)
        self.assertEqual(self.manager.mode, InputMode.DESKTOP)
        self.assertEqual((self.device.grabs, self.device.releases), (1, 0))

    def test_keyboard_inputs_do_not_drive_mouse(self):
        self.enter()
        self.tap(e.BTN_WEST)
        self.pointer.reset_mock()
        self.event(e.ABS_X, 255, e.EV_ABS)
        self.event(e.ABS_RY, 255, e.EV_ABS)
        self.event(e.ABS_RZ, 255, e.EV_ABS)
        self.event(e.ABS_Z, 255, e.EV_ABS)
        self.tap(e.BTN_TR)
        self.tap(e.BTN_TL)
        self.now += .1
        self.manager.tick()
        self.pointer.move.assert_not_called()
        self.pointer.scroll.assert_not_called()
        self.pointer.button.assert_not_called()
        self.keyboard.handle_event.assert_called()
        self.keyboard.tick.assert_called_once()
        self.assertEqual(self.desktop.percent, 125)

    def test_open_keyboard_during_drag_releases_button(self):
        self.enter()
        self.event(e.ABS_RZ, 255, e.EV_ABS)
        self.pointer.button.assert_called_with(1, True)
        self.tap(e.BTN_WEST)
        self.assertEqual(self.manager.pending_mode, InputMode.VIRTUAL_KEYBOARD)
        self.pointer.button.assert_called_with(1, False)
        self.event(e.ABS_RZ, 0, e.EV_ABS)
        self.manager.apply_pending_mode()
        self.assertEqual(self.manager.mode, InputMode.VIRTUAL_KEYBOARD)
        self.tap(e.BTN_EAST)
        self.assertEqual(self.manager.mode, InputMode.DESKTOP)
        self.pointer.reset_mock()
        self.manager.tick()
        self.pointer.button.assert_not_called()
        self.event(e.ABS_RZ, 255, e.EV_ABS)
        self.pointer.button.assert_called_once_with(1, True)

    def test_close_keyboard_waits_for_held_trigger_release(self):
        self.enter()
        self.tap(e.BTN_WEST)
        self.event(e.ABS_RZ, 255, e.EV_ABS)
        self.tap(e.BTN_EAST)
        self.assertEqual(self.manager.mode, InputMode.VIRTUAL_KEYBOARD)
        self.assertEqual(self.manager.pending_mode, InputMode.DESKTOP)
        self.pointer.button.assert_not_called()
        self.event(e.ABS_RZ, 0, e.EV_ABS)
        self.manager.apply_pending_mode()
        self.assertEqual(self.manager.mode, InputMode.DESKTOP)
        self.manager.tick()
        self.pointer.button.assert_not_called()

    def test_disconnect_during_keyboard_ends_desktop_session(self):
        self.enter()
        self.tap(e.BTN_WEST)
        self.manager.on_disconnect()
        self.assertFalse(self.desktop.active)
        self.assertFalse(self.desktop.running)
        self.assertTrue(self.touchpad.state)
        self.pointer.close.assert_called_once()
        self.assertEqual(self.manager.mode, InputMode.NORMAL)
        self.manager.on_connect(Device())
        self.assertEqual(self.manager.mode, InputMode.NORMAL)


class TouchpadBackendTests(unittest.TestCase):
    @staticmethod
    def response(state=None, error=''):
        return subprocess.CompletedProcess([], int(bool(error)),
            '' if state is None else f'    Device Enabled (123):\t{int(state)}\n', error)

    @patch('backends.cinnamon_x11.subprocess.run')
    def test_direct_query_enabled_and_disabled(self, run):
        run.side_effect = [self.response(True), self.response(False)]
        self.assertIs(cinnamon_x11.get_touchpad_enabled(), True)
        self.assertIs(cinnamon_x11.get_touchpad_enabled(), False)
        self.assertTrue(all(c.args[0] == ['xinput', 'list-props', cinnamon_x11.TOUCHPAD_NAME]
                            for c in run.call_args_list))

    @patch('backends.cinnamon_x11.subprocess.run')
    def test_missing_device_is_optional(self, run):
        run.return_value = self.response(error='unable to find device DualSense Wireless Controller Touchpad')
        self.assertIsNone(cinnamon_x11.get_touchpad_enabled())

    @patch('backends.cinnamon_x11.subprocess.run')
    def test_xserver_failure_is_not_missing_device(self, run):
        run.return_value = self.response(error='Unable to connect to X server')
        with self.assertRaisesRegex(RuntimeError, 'X server'):
            cinnamon_x11.get_touchpad_enabled()

    @patch('backends.cinnamon_x11.subprocess.run')
    def test_missing_property_is_error(self, run):
        run.return_value = self.response()
        with self.assertRaisesRegex(RuntimeError, 'Device Enabled'):
            cinnamon_x11.get_touchpad_enabled()

    @patch('backends.cinnamon_x11.subprocess.run')
    def test_disable_and_verify(self, run):
        run.side_effect = [self.response(True), self.response(), self.response(False)]
        cinnamon_x11.set_touchpad_enabled(False)
        self.assertEqual(run.call_args_list[1].args[0], ['xinput', 'disable', cinnamon_x11.TOUCHPAD_NAME])

    @patch('backends.cinnamon_x11.subprocess.run')
    def test_enable_and_verify(self, run):
        run.side_effect = [self.response(False), self.response(), self.response(True)]
        cinnamon_x11.set_touchpad_enabled(True)
        self.assertEqual(run.call_args_list[1].args[0], ['xinput', 'enable', cinnamon_x11.TOUCHPAD_NAME])

    @patch('backends.cinnamon_x11.subprocess.run')
    def test_change_not_confirmed(self, run):
        run.side_effect = [self.response(True), self.response(), self.response(True)]
        with self.assertRaisesRegex(RuntimeError, 'confirm'):
            cinnamon_x11.set_touchpad_enabled(False)

    @patch('backends.cinnamon_x11.notify')
    @patch('backends.cinnamon_x11.subprocess.run')
    def test_toggle_uses_direct_query(self, run, notify):
        run.side_effect = [self.response(False), self.response(False), self.response(), self.response(True)]
        cinnamon_x11.toggle_touchpad()
        self.assertEqual(run.call_args_list[2].args[0][1], 'enable')
        notify.assert_called_once()


class FeedbackTests(SessionTests):
    # Only the feedback cases run here; reuse setup/helpers, not inherited tests.
    def setUp(self):
        super().setUp()
        self.feedback = Mock()
        self.desktop.on_feedback = self.feedback

    def test_feedback_entry_exit(self):
        self.enter()
        self.feedback.assert_called_once_with("enabled", 125)
        self.tap(e.BTN_EAST)
        self.assertEqual([c.args for c in self.feedback.call_args_list],
                         [("enabled", 125), ("disabled", 125)])
        self.desktop.end()
        self.assertEqual(self.feedback.call_count, 2)

    def test_feedback_overlays_do_not_repeat(self):
        self.enter()
        self.tap(e.BTN_MODE)
        self.manager.set_mode(InputMode.DESKTOP)
        self.manager.apply_pending_mode()
        self.tap(e.BTN_WEST)
        self.tap(e.BTN_EAST)
        self.feedback.assert_called_once_with("enabled", 125)

    def test_feedback_only_for_actual_speed_change(self):
        self.enter()
        self.event(e.BTN_TR, 1)
        self.event(e.BTN_TR, 2)
        self.event(e.BTN_TR, 0)
        self.assertEqual([c.args for c in self.feedback.call_args_list],
                         [("enabled", 125), ("sensitivity", 150)])
        for _ in range(8):
            self.tap(e.BTN_TR)
        self.assertEqual(self.feedback.call_count, 6)
        self.assertEqual(self.feedback.call_args.args, ("sensitivity", 250))

    def test_feedback_failure_nonfatal(self):
        self.feedback.side_effect = RuntimeError("No notifications")
        self.enter()
        self.tap(e.BTN_TR)
        self.tap(e.BTN_EAST)
        self.assertFalse(self.desktop.active)
        self.assertTrue(self.touchpad.state)

    def test_feedback_failed_entry_silent(self):
        self.desktop.pointer_factory = Mock(side_effect=RuntimeError("No X11"))
        self.combo(e.BTN_SOUTH)
        self.feedback.assert_not_called()

    def test_feedback_disconnect(self):
        self.enter()
        self.manager.on_disconnect()
        self.feedback.assert_called_with("disabled", 125)
        self.assertEqual(self.feedback.call_count, 2)


# Avoid rerunning the existing session tests inherited for the fixture.
for _name in dir(SessionTests):
    if _name.startswith("test_"):
        setattr(FeedbackTests, _name, None)


class FeedbackBackendTests(unittest.TestCase):
    @patch('backends.cinnamon_x11._spawn_feedback')
    def test_mode_notifications(self, spawn):
        cinnamon_x11.show_desktop_feedback("enabled", 125)
        self.assertIn("Desktop Mode enabled · 125%", spawn.call_args.args[0])
        cinnamon_x11.show_desktop_feedback("disabled", 125)
        self.assertIn("Desktop Mode disabled", spawn.call_args.args[0])

    @patch('backends.cinnamon_x11._spawn_feedback')
    def test_osd_label_and_range(self, spawn):
        for percent, level in ((25, 10), (125, 50), (250, 100)):
            cinnamon_x11.show_desktop_feedback("sensitivity", percent)
            args = spawn.call_args.args[0]
            self.assertIn("org.Cinnamon.ShowOSD", args)
            self.assertIn(f"'level': <{level}>", args[-1])
            self.assertIn(f"Cursor sensitivity: {percent}%", args[-1])


if __name__ == '__main__':
    unittest.main(verbosity=2)
