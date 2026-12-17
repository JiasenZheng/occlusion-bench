import unittest

from ablation import BRAKE_ONLY, FINE, RULES, compare, run_grid
from phase_b import summarize
from pilot import CONFIG, PREDICTION, predict


class AblationTests(unittest.TestCase):
    def test_switch_can_change_commands(self):
        self.assertEqual(BRAKE_ONLY, dict(PREDICTION, horizon_s=0))
        state = (-2.1, 10, [10] * 8, None, CONFIG)
        self.assertEqual(predict(*state), 10)
        self.assertEqual(predict(*state, BRAKE_ONLY), 0)

    def test_detect_shorter_log_and_command_change(self):
        a = dict(t_s=0, requested_mps=5)
        b = dict(t_s=.05, requested_mps=5)
        self.assertEqual(compare("test", [a], [a, b])["first_difference_s"], .05)
        diff = compare("test", [a], [dict(a, requested_mps=0)])
        self.assertFalse(diff["same_commands"])
        self.assertFalse(diff["same_log"])
        self.assertEqual(diff["first_difference_s"], 0)

    def test_late_arrival(self):
        rows, pairs = run_grid(.05, (12,), (1.,), (1.5,))
        self.assertEqual(len(FINE), 11)
        self.assertEqual(len(rows), 26)
        self.assertEqual(len(pairs), 2)
        self.assertTrue(all(p["same_log"] for p in pairs))
        stats = {r["policy"]: r for r in summarize(rows, RULES, FINE)}
        self.assertTrue(stats["fixed_5.10"]["passed"])
        self.assertEqual(stats["fixed_5.15"]["contacts"], 1)
        self.assertIsNone(stats["fixed_5.15"]["crossing_mean_s"])
