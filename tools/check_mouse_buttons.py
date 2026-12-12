"""Unit tests plus optional actual XTEST checks under an isolated Xvfb server."""
import ctypes as C
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from mouse_buttons import MouseButtons, normalize_trigger


class ButtonTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.buttons = MouseButtons(lambda b, p: self.events.append((b, p)))

    def feed(self, button, *values):
        for value in values:
            self.buttons.update(button, value)

    def test_normalization(self):
        self.assertEqual(normalize_trigger(0, 0, 255), 0)
        self.assertEqual(normalize_trigger(255, 0, 255), 1)
        self.assertEqual(normalize_trigger(150, 100, 200), .5)
        self.assertEqual(normalize_trigger(-1, 0, 255), 0)
        self.assertEqual(normalize_trigger(999, 0, 255), 1)
        with self.assertRaises(ValueError):
            normalize_trigger(0, 0, 0)

    def test_left_click(self):
        self.feed(1, 0, .4, 0)
        self.assertEqual(self.events, [(1, True), (1, False)])

    def test_right_click(self):
        self.feed(3, 0, 1, 0)
        self.assertEqual(self.events, [(3, True), (3, False)])

    def test_light_touch(self):
        self.feed(1, 0, .1, .39, .2, 0)
        self.assertEqual(self.events, [])

    def test_hysteresis(self):
        self.feed(1, 0, .4, .39, .41, .21, .4, .2)
        self.assertEqual(self.events, [(1, True), (1, False)])

    def test_hold_no_repeat(self):
        self.feed(1, 0, *([1] * 100))
        self.assertEqual(self.events, [(1, True)])
        self.assertEqual(self.buttons.held, {1})

    def test_double_click(self):
        self.feed(1, 0, 1, 0, 1, 0)
        self.assertEqual(self.events, [(1, True), (1, False)] * 2)

    def test_independent_triggers(self):
        self.feed(1, 0, 1)
        self.feed(3, 0, 1, 0)
        self.assertEqual(self.buttons.held, {1})
        self.feed(1, 0)
        self.assertEqual(self.events, [(1, True), (3, True), (3, False), (1, False)])

    def test_held_on_entry(self):
        self.feed(1, 1, .3, .21, 1, 0)
        self.assertEqual(self.events, [])
        self.feed(1, 1, 0)
        self.assertEqual(self.events, [(1, True), (1, False)])

    def test_cleanup(self):
        self.feed(1, 0, 1)
        self.feed(3, 0, 1)
        self.buttons.release_all()
        self.buttons.release_all()
        self.assertEqual(self.events, [(1, True), (3, True), (1, False), (3, False)])
        self.assertFalse(self.buttons.held)
        self.assertFalse(self.buttons.armed)

    def test_cleanup_rearms(self):
        self.feed(1, 0, 1)
        self.buttons.release_all()
        self.feed(1, 1, 0, 1, 0)
        self.assertEqual(self.events, [(1, True), (1, False)] * 2)

    def test_cleanup_retries_and_releases_other_button(self):
        self.feed(1, 0, 1)
        self.feed(3, 0, 1)
        original = self.buttons.send
        def fail_left(button, pressed):
            if button == 1 and not pressed:
                raise RuntimeError('test failure')
            original(button, pressed)
        self.buttons.send = fail_left
        with self.assertRaises(RuntimeError):
            self.buttons.release_all()
        self.assertEqual(self.buttons.held, {1})
        self.assertEqual(self.events[-1], (3, False))
        self.buttons.send = original
        self.buttons.release_all()
        self.assertEqual(self.events[-1], (1, False))


@unittest.skipUnless(os.environ.get('COUCHMODE_TEST_X11') == '1', 'requires isolated X11 display (Xvfb)')
class X11Tests(unittest.TestCase):
    def setUp(self):
        from backends.x11_pointer import X11Pointer
        self.observer = X11Pointer()
        self.addCleanup(self.observer.close)
        self.pointer = X11Pointer()
        self.addCleanup(self.pointer.close)
        self.observer.lib.XDefaultRootWindow.argtypes = [C.c_void_p]
        self.observer.lib.XDefaultRootWindow.restype = C.c_ulong
        self.observer.lib.XQueryPointer.argtypes = [C.c_void_p, C.c_ulong, C.POINTER(C.c_ulong), C.POINTER(C.c_ulong)] + [C.POINTER(C.c_int)] * 4 + [C.POINTER(C.c_uint)]
        self.observer.lib.XQueryPointer.restype = C.c_int

    def state(self):
        if self.pointer.display:
            self.pointer.lib.XSync(self.pointer.display, 0)
        d = self.observer.display
        root = self.observer.lib.XDefaultRootWindow(d)
        r, child = C.c_ulong(), C.c_ulong()
        x, y, wx, wy = [C.c_int() for _ in range(4)]
        mask = C.c_uint()
        self.assertTrue(self.observer.lib.XQueryPointer(d, root, *[C.byref(v) for v in (r, child, x, y, wx, wy, mask)]))
        return x.value, y.value, mask.value

    def test_actual_button_state(self):
        self.pointer.button(1, True)
        self.assertTrue(self.state()[2] & 256)
        self.pointer.button(3, True)
        self.assertEqual(self.state()[2] & 1280, 1280)
        self.pointer.button(1, False)
        self.assertEqual(self.state()[2] & 1280, 1024)
        self.pointer.button(3, False)
        self.assertEqual(self.state()[2] & 1280, 0)

    def test_actual_drag(self):
        x, y, _ = self.state()
        self.pointer.button(1, True)
        self.pointer.move(10, 12)
        nx, ny, mask = self.state()
        self.assertEqual((nx-x, ny-y), (10, 12))
        self.assertTrue(mask & 256)
        self.pointer.button(1, False)
        self.assertFalse(self.state()[2] & 256)

    def test_close_releases_both(self):
        self.pointer.button(1, True)
        self.pointer.button(3, True)
        self.pointer.close()
        self.assertEqual(self.state()[2] & 1280, 0)

    def test_exception_releases(self):
        with self.assertRaises(RuntimeError):
            with self.pointer:
                self.pointer.button(1, True)
                raise RuntimeError('simulated failure')
        self.assertEqual(self.state()[2] & 256, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
