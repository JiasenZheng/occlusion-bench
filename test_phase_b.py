import unittest

from phase_b import RULES, summarize, sweep
from pilot import CONFIG, Geometry, experiment


class PhaseBTests(unittest.TestCase):
    def test_phase_a_overlap(self):
        rows = list(sweep(.05, (10,), (1.6,), CONFIG["arrival_shifts_s"]))
        original, _ = experiment(Geometry(CONFIG), CONFIG, phase_a=True)
        self.assertEqual(len(rows), len(original))
        for row, expected in zip(rows, original):
            for key, value in expected.items():
                if key != "run":
                    self.assertEqual(row[key], value)

    def test_matched_comparisons(self):
        rows = list(sweep(.05, (8, 12), (1.0, 2.0), (-1.5, 1.5)))
        self.assertEqual(len({r["run"] for r in rows}), 10 * len(RULES))
        controls = {r["run"] for r in rows if r["scene"] == "empty"}
        self.assertEqual(len(controls), 2 * len(RULES))
        self.assertEqual(controls, {r["control"] for r in rows})
        result = {r["policy"]: r for r in summarize(rows) if r["speed_mps"] == "all"}
        self.assertEqual(result["predictive"]["crossing_tie"], 8)
        self.assertEqual(result["fixed_5.0"]["empty_faster"], 2)
        self.assertFalse(result["fixed_5.5"]["passed"])
        self.assertIsNone(result["fixed_5.5"]["crossing_mean_s"])
        self.assertIsNone(result["stop"]["empty_mean_s"])
