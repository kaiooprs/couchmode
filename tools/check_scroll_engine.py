"""Scroll unit tests, plus optional XTEST events on an isolated display."""
import ctypes as C
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from scroll_engine import ScrollEngine


class ScrollTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.engine = ScrollEngine(lambda x, y: self.events.append((x, y)))

    def hold(self, x, y, seconds=1, hz=120):
        for _ in range(round(seconds * hz)):
            self.engine.tick(x, y, 1 / hz)

    def totals(self):
        return tuple(sum(v[i] for v in self.events) for i in (0, 1))

    def test_neutral(self):
        self.hold(.2, -.2)
        self.assertEqual(self.events, [])

    def test_down(self):
        self.hold(0, 1)
        self.assertEqual(self.totals(), (0, 12))

    def test_up(self):
        self.hold(0, -1)
        self.assertEqual(self.totals(), (0, -12))

    def test_right(self):
        self.hold(1, 0)
        self.assertEqual(self.totals(), (12, 0))

    def test_left(self):
        self.hold(-1, 0)
        self.assertEqual(self.totals(), (-12, 0))

    def test_proportional(self):
        self.hold(0, .6)
        self.assertEqual(self.totals(), (0, 6))

    def test_diagonal_priority(self):
        self.hold(.6, .8)
        self.assertEqual(self.totals(), (0, 9))

    def test_hysteresis(self):
        self.hold(0, .8)
        self.events.clear()
        self.hold(.86, .8)
        self.assertEqual(self.totals(), (0, 9))
        self.events.clear()
        self.hold(1, .7)
        self.assertEqual(self.totals(), (12, 0))

    def test_stop_and_reset_fraction(self):
        self.hold(0, 1, .05)
        self.assertEqual(self.events, [(0, 1)])
        self.hold(0, 0)
        self.assertEqual(self.events, [(0, 1)])
        self.hold(0, 1, .05)
        self.assertEqual(self.events, [(0, 1), (0, 1)])

    def test_reverse_clears_fraction(self):
        self.hold(0, 1, .075)
        self.assertEqual(self.events, [(0, 1)])
        self.hold(0, -1, .05)
        self.assertEqual(self.events, [(0, 1), (0, -1)])
        self.hold(0, -1, .05)
        self.assertEqual(self.events, [(0, 1), (0, -1), (0, -1)])

    def test_lag_does_not_burst(self):
        self.engine.tick(0, 1, 5)
        self.assertEqual(self.events, [(0, 1)])
        self.engine.tick(0, 1, 5)
        self.assertEqual(self.events, [(0, 1)])
        self.engine.tick(0, 1, 5)
        self.assertEqual(self.events, [(0, 1), (0, 1)])

    def test_immediate_first_step_all_directions(self):
        for x, y, expected in ((.21, 0, (1, 0)), (-.21, 0, (-1, 0)),
                               (0, .21, (0, 1)), (0, -.21, (0, -1))):
            with self.subTest(x=x, y=y):
                self.engine.reset()
                self.events.clear()
                self.engine.tick(x, y, 1 / 120)
                self.assertEqual(self.events, [expected])

    def test_low_inclination_no_extra_steps(self):
        self.hold(0, .3, .5)
        self.assertEqual(self.events, [(0, 1)])
        self.hold(0, .3, .25)
        self.assertEqual(self.events, [(0, 1), (0, 1)])

    def test_axis_change_is_immediate(self):
        self.engine.tick(0, .8, 1 / 120)
        self.engine.tick(1, .7, 1 / 120)
        self.assertEqual(self.events, [(0, 1), (1, 0)])

    def test_same_axis_strength_change_no_extra_step(self):
        self.engine.tick(0, .3, 1 / 120)
        self.engine.tick(0, 1, 1 / 120)
        self.assertEqual(self.events, [(0, 1)])

    def test_no_repeat_until_interval(self):
        self.engine.tick(0, 1, 1 / 120)
        self.hold(0, 1, 9 / 120)
        self.assertEqual(self.events, [(0, 1)])
        self.engine.tick(0, 1, 1 / 120)
        self.assertEqual(self.events, [(0, 1), (0, 1)])

    def test_explicit_reset_rearms(self):
        self.engine.tick(0, .3, 1 / 120)
        self.engine.reset()
        self.engine.tick(0, .3, 1 / 120)
        self.assertEqual(self.events, [(0, 1), (0, 1)])

    def test_rate_independent(self):
        self.hold(0, 1, hz=60)
        self.assertEqual(self.totals(), (0, 12))

    def test_custom_rate(self):
        self.engine.max_rate = 18
        self.hold(1, 0)
        self.assertEqual(self.totals(), (18, 0))

    def test_invalid_settings(self):
        for kwargs in ({'deadzone': 1}, {'max_rate': 0}, {'max_rate': float('nan')}, {'axis_margin': -1}):
            with self.assertRaises(ValueError):
                ScrollEngine(lambda x, y: None, **kwargs)


class XButtonEvent(C.Structure):
    _fields_ = [('type', C.c_int), ('serial', C.c_ulong), ('send_event', C.c_int),
                ('display', C.c_void_p), ('window', C.c_ulong), ('root', C.c_ulong),
                ('subwindow', C.c_ulong), ('time', C.c_ulong), ('x', C.c_int),
                ('y', C.c_int), ('x_root', C.c_int), ('y_root', C.c_int),
                ('state', C.c_uint), ('button', C.c_uint), ('same_screen', C.c_int)]


class XEvent(C.Union):
    _fields_ = [('type', C.c_int), ('button', XButtonEvent), ('pad', C.c_long * 24)]


@unittest.skipUnless(os.environ.get('COUCHMODE_TEST_X11') == '1', 'requires isolated X11 display (Xvfb)')
class X11ScrollTests(unittest.TestCase):
    def test_wheel_press_release_pairs(self):
        from backends.x11_pointer import X11Pointer
        with X11Pointer() as observer, X11Pointer() as sender:
            lib, d = observer.lib, observer.display
            lib.XDefaultRootWindow.argtypes = [C.c_void_p]
            lib.XDefaultRootWindow.restype = C.c_ulong
            lib.XSelectInput.argtypes = [C.c_void_p, C.c_ulong, C.c_long]
            lib.XSelectInput.restype = C.c_int
            lib.XPending.argtypes = [C.c_void_p]
            lib.XPending.restype = C.c_int
            lib.XNextEvent.argtypes = [C.c_void_p, C.POINTER(XEvent)]
            lib.XNextEvent.restype = C.c_int
            lib.XSelectInput(d, lib.XDefaultRootWindow(d), (1 << 2) | (1 << 3))
            lib.XSync(d, 0)
            sender.scroll(0, -1)
            sender.scroll(0, 2)
            sender.scroll(-1, 0)
            sender.scroll(1, 0)
            sender.lib.XSync(sender.display, 0)
            lib.XSync(d, 0)
            events = []
            while lib.XPending(d):
                event = XEvent()
                lib.XNextEvent(d, C.byref(event))
                if event.type in (4, 5):
                    events.append((event.type, event.button.button))
            self.assertEqual(events, [(kind, button) for button in (4, 5, 5, 6, 7) for kind in (4, 5)])
            self.assertFalse(sender.held_buttons)


if __name__ == '__main__':
    unittest.main(verbosity=2)
