"""Headless timing checks: python tools/check_key_repeat.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from key_repeat import KeyRepeater


class RepeatTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.calls = 0
        self.repeat = KeyRepeater(initial_delay=.400, interval=.045, clock=lambda: self.now)

    def action(self):
        self.calls += 1
        return True

    def advance(self, now):
        self.now = now
        self.repeat.tick()

    def test_delay_and_interval(self):
        self.repeat.start(1, self.action)
        self.advance(.399)
        self.assertEqual(self.calls, 0)
        self.advance(.400)
        self.assertEqual(self.calls, 1)
        self.advance(.444)
        self.assertEqual(self.calls, 1)
        self.advance(.446)
        self.assertEqual(self.calls, 2)

    def test_release(self):
        self.repeat.start(1, self.action)
        self.repeat.release(1)
        self.advance(1)
        self.assertEqual(self.calls, 0)

    def test_unrelated_release(self):
        self.repeat.start(1, self.action)
        self.repeat.release(2)
        self.advance(1)
        self.assertEqual(self.calls, 1)

    def test_cancel(self):
        self.repeat.start(1, self.action)
        self.repeat.cancel()
        self.advance(1)
        self.assertEqual(self.calls, 0)

    def test_failure_stops(self):
        self.repeat.start(1, lambda: False)
        self.advance(1)
        self.assertIsNone(self.repeat.action)

    def test_no_catchup(self):
        self.repeat.start(1, self.action)
        self.advance(10)
        self.advance(10)
        self.assertEqual(self.calls, 1)

    def test_replace(self):
        self.repeat.start(1, self.action)
        self.repeat.start(2, self.action)
        self.repeat.release(1)
        self.advance(1)
        self.assertEqual(self.calls, 1)
        self.repeat.release(2)
        self.advance(2)
        self.assertEqual(self.calls, 1)


if __name__ == '__main__':
    unittest.main()
