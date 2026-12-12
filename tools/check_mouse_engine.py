import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from mouse_engine import CursorSensitivity, MouseEngine, normalize_axis


class MouseEngineTests(unittest.TestCase):
    def setUp(self):
        self.moves = []
        self.engine = MouseEngine(lambda x, y: self.moves.append((x, y)),
                                  deadzone=0.12, max_speed=1400, ramp_time=0)

    def test_unsigned_axis(self):
        self.assertEqual(normalize_axis(0, 0, 255), -1)
        self.assertEqual(normalize_axis(255, 0, 255), 1)
        self.assertEqual(normalize_axis(127.5, 0, 255), 0)

    def test_signed_axis(self):
        self.assertEqual(normalize_axis(-32768, -32768, 32767), -1)
        self.assertEqual(normalize_axis(32767, -32768, 32767), 1)

    def test_clamp(self):
        self.assertEqual(normalize_axis(400, 0, 255), 1)

    def test_invalid_axis(self):
        with self.assertRaises(ValueError):
            normalize_axis(0, 0, 0)

    def test_deadzone(self):
        self.assertEqual(self.engine.velocity(.08, .08), (0, 0))
        self.assertEqual(self.engine.velocity(.12, 0), (0, 0))

    def test_full_speed(self):
        self.assertEqual(self.engine.velocity(1, 0), (1400, 0))
        self.assertEqual(self.engine.velocity(0, -1), (0, -1400))

    def test_diagonal(self):
        self.assertAlmostEqual(math.hypot(*self.engine.velocity(1, 1)), 1400)

    def test_curve(self):
        self.assertAlmostEqual(self.engine.velocity(.56, 0)[0], 350)
        self.assertLess(self.engine.velocity(.3, 0)[0], self.engine.velocity(.5, 0)[0])

    def test_fractional_motion(self):
        for _ in range(120):
            self.engine.tick(.2, 0, 1/120)
        self.assertEqual(sum(x for x, y in self.moves), int(self.engine.velocity(.2, 0)[0]))

    def test_release(self):
        self.engine.tick(.2, 0, .01)
        self.engine.tick(0, 0, .01)
        self.assertEqual(self.engine.remainder_x, 0)
        self.assertEqual(self.engine.remainder_y, 0)
        self.assertEqual(self.moves, [])

    def test_elapsed_cap(self):
        self.engine.tick(1, 0, 3)
        self.assertEqual(self.moves, [(70, 0)])

    def test_update_rate(self):
        for _ in range(120):
            self.engine.tick(-1, 0, 1/120)
        self.assertAlmostEqual(sum(x for x, y in self.moves), -1400, delta=1)


class DynamicAccelerationTests(unittest.TestCase):
    def setUp(self):
        self.moves = []
        self.engine = MouseEngine(lambda x, y: self.moves.append((x, y)))

    def advance(self, seconds, x=1, y=0, hz=120):
        self.moves.clear()
        for _ in range(round(seconds * hz)):
            self.engine.tick(x, y, 1/hz)
        return sum(dx for dx, dy in self.moves), sum(dy for dx, dy in self.moves)

    def test_default_gain(self):
        self.assertEqual(self.engine.gain(0), .5)
        self.assertAlmostEqual(self.engine.gain(.35), .75)
        self.assertEqual(self.engine.gain(.7), 1)

    def test_short_tap(self):
        dx, dy = self.advance(.05)
        self.assertTrue(17 <= dx <= 18)
        self.assertEqual(dy, 0)

    def test_progressive(self):
        early, _ = self.advance(.1)
        self.advance(.6)
        late, _ = self.advance(.1)
        self.assertGreater(late, early)
        self.assertAlmostEqual(late, 70, delta=1)

    def test_ceiling(self):
        self.advance(1)
        dx, dy = self.advance(1)
        self.assertAlmostEqual(dx, 700, delta=1)
        self.assertEqual(self.engine.held_time, .7)

    def test_release_resets(self):
        self.advance(1)
        self.assertEqual(self.advance(.1, 0, 0), (0, 0))
        self.assertEqual(self.engine.held_time, 0)
        self.assertEqual(self.advance(.05), (17, 0))

    def test_reverse_resets(self):
        self.advance(1)
        dx, dy = self.advance(.05, -1, 0)
        self.assertTrue(-18 <= dx <= -17)
        self.assertAlmostEqual(self.engine.held_time, .05)

    def test_sharp_turn_resets(self):
        self.advance(1)
        dx, dy = self.advance(.05, 0, 1)
        self.assertTrue(17 <= dy <= 18)
        self.assertEqual(dx, 0)

    def test_small_turn_preserves_ramp(self):
        self.advance(.8)
        self.advance(.1, 1, .15)
        self.assertEqual(self.engine.held_time, .7)

    def test_low_tilt_still_precise(self):
        self.advance(1, .4, 0)
        dx, _ = self.advance(1, .4, 0)
        self.assertAlmostEqual(dx, 700*((.4-.15)/.85)**2, delta=1)

    def test_diagonal_ceiling(self):
        self.advance(1, 1, 1)
        dx, dy = self.advance(1, 1, 1)
        self.assertAlmostEqual(math.hypot(dx, dy), 700, delta=2)

    def test_elapsed_cap(self):
        self.engine.tick(1, 0, 10)
        self.assertEqual(self.engine.held_time, .05)
        self.assertLessEqual(sum(x for x, y in self.moves), 18)

    def test_rate_independence(self):
        slow = self.advance(1, hz=60)
        self.engine.reset()
        fast = self.advance(1, hz=120)
        self.assertAlmostEqual(slow[0], fast[0], delta=1)

    def test_custom_settings(self):
        engine = MouseEngine(lambda x, y: None, max_speed=900, ramp_time=1, start_ratio=.25)
        self.assertEqual(engine.gain(0), .25)
        self.assertAlmostEqual(engine.gain(.5), .625)
        self.assertEqual(engine.velocity(1, 0), (900, 0))

    def test_invalid_settings(self):
        for settings in ({'ramp_time': -1}, {'start_ratio': 0}, {'start_ratio': 1.1}, {'max_speed': float('inf')}):
            with self.assertRaises(ValueError):
                MouseEngine(lambda x, y: None, **settings)


class SensitivityTests(unittest.TestCase):
    def setUp(self):
        self.moves = []
        self.engine = MouseEngine(lambda x, y: self.moves.append((x, y)))
        self.control = CursorSensitivity(self.engine)

    def tap(self, direction):
        changed = self.control.update(direction, 1)
        self.control.update(direction, 0)
        return changed

    def test_default(self):
        self.assertEqual(self.control.percent, 100)
        self.assertEqual(self.engine.max_speed, 700)
        self.assertEqual(self.control.initial_speed, 350)

    def test_increase(self):
        self.assertTrue(self.tap(1))
        self.assertEqual(self.control.percent, 125)
        self.assertEqual(self.engine.max_speed, 875)

    def test_decrease(self):
        self.assertTrue(self.tap(-1))
        self.assertEqual(self.control.percent, 75)
        self.assertEqual(self.engine.max_speed, 525)

    def test_minimum(self):
        for _ in range(20):
            self.tap(-1)
        self.assertEqual(self.control.percent, 25)
        self.assertFalse(self.tap(-1))
        self.assertEqual(self.engine.max_speed, 175)

    def test_maximum(self):
        for _ in range(20):
            self.tap(1)
        self.assertEqual(self.control.percent, 250)
        self.assertFalse(self.tap(1))
        self.assertEqual(self.engine.max_speed, 1750)

    def test_hold_and_repeat(self):
        self.assertTrue(self.control.update(1, 1))
        for value in (1, 2, 2, 1):
            self.assertFalse(self.control.update(1, value))
        self.assertEqual(self.control.percent, 125)
        self.control.update(1, 0)
        self.assertTrue(self.tap(1))
        self.assertEqual(self.control.percent, 150)

    def test_held_on_entry(self):
        control = CursorSensitivity(self.engine, (-1, 1))
        for direction in (-1, 1):
            self.assertFalse(control.update(direction, 1))
            self.assertFalse(control.update(direction, 2))
            self.assertFalse(control.update(direction, 0))
        self.assertEqual(control.percent, 100)
        self.assertTrue(control.update(-1, 1))

    def test_custom_base(self):
        engine = MouseEngine(lambda x, y: None, max_speed=900, start_ratio=.25)
        control = CursorSensitivity(engine)
        control.update(1, 1)
        self.assertEqual(engine.max_speed, 1125)
        self.assertEqual(control.initial_speed, 281.25)
        self.assertEqual(engine.start_ratio, .25)

    def test_ramp_and_deadzone_unchanged(self):
        self.engine.tick(1, 0, .04)
        previous = (self.engine.held_time, self.engine.direction,
                    self.engine.deadzone, self.engine.ramp_time, self.engine.start_ratio)
        self.tap(1)
        self.assertEqual(previous, (self.engine.held_time, self.engine.direction,
                                   self.engine.deadzone, self.engine.ramp_time, self.engine.start_ratio))
        self.assertEqual(self.engine.velocity(.1, 0), (0, 0))

    def test_actual_motion_scaled(self):
        self.tap(1)
        for _ in range(120):
            self.engine.tick(1, 0, 1/120)
        self.moves.clear()
        for _ in range(120):
            self.engine.tick(1, 0, 1/120)
        self.assertAlmostEqual(sum(x for x, y in self.moves), 875, delta=1)

    def test_return_to_default(self):
        self.tap(1)
        self.tap(-1)
        self.assertEqual(self.engine.max_speed, 700)
        self.assertEqual(self.control.percent, 100)


if __name__ == '__main__':
    unittest.main(verbosity=2)
