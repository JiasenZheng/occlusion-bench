import unittest
from pilot import CONFIG, PREDICTION, predict, Geometry, check_pair, clearance, experiment, trial
from carla_sensor import CarlaSensor


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.c = CONFIG.copy()
        self.sensor = Geometry(self.c)

    def test_rays(self):
        self.assertTrue(self.sensor.blocked(-30, 5.5))
        self.assertFalse(self.sensor.blocked(-30, 2))
        self.assertFalse(self.sensor.blocked(-1, 6))
        self.assertFalse(self.sensor.blocked(0, 5))

    def test_contact_bounds(self):
        self.assertEqual(clearance(-0.25, 1.25, self.c), 0)
        self.assertAlmostEqual(clearance(4.8, 0, self.c), .05)
        self.assertIsNone(clearance(0, None, self.c))

    def test_empty(self):
        r, _ = trial("react", None, self.sensor, self.c)
        self.assertEqual((r["status"], r["end_s"]), ("complete", 3.6))
        self.assertIsNone(r["first_visible_s"])
        self.assertIsNone(r["min_gap_m"])
        r, _ = trial("stop", None, self.sensor, self.c)
        self.assertEqual(r["status"], "timeout")
        self.assertIsNone(r["curb_visible_s"])
        self.assertIsNone(r["empty_delay_s"])

    def test_delay_and_stopping(self):
        r, _ = trial("react", 0, self.sensor, self.c)
        self.assertAlmostEqual(r["first_brake_s"] - r["first_visible_s"], .4)
        self.assertAlmostEqual(r["stopping_m"], 14.0)
        self.assertLess(r["available_m"], r["stopping_m"])
        self.assertEqual(r["status"], "contact")

    def test_early_leak_fails(self):
        _, a = trial("react", None, self.sensor, self.c)
        _, b = trial("react", 0, self.sensor, self.c)
        b[1]["speed_mps"] -= 1
        with self.assertRaises(ValueError):
            check_pair(a, b)

    def test_grid(self):
        rows, logs = experiment(self.sensor, self.c)
        self.assertEqual(len(logs), 12)
        self.assertEqual((rows, logs), experiment(self.sensor, self.c))
        for row in rows:
            self.assertTrue(all(s["speed_mps"] >= 0 for s in logs[row["run"]]))
        # This is a numerical sensitivity check, not an additional sample.
        for dt in (.025, .01):
            c = dict(self.c, step_s=dt)
            fine, _ = experiment(Geometry(c), c)
            self.assertEqual([r["status"] for r in rows], [r["status"] for r in fine])

    def test_phase_a(self):
        rows, logs = experiment(self.sensor, self.c, phase_a=True)
        baseline, original = experiment(self.sensor, self.c)
        self.assertEqual(rows[:12], baseline)
        self.assertEqual(len(logs), 56)
        for key, log in original.items():
            self.assertEqual(logs[key], log)
        self.assertTrue(all(r["status"] == "complete" for r in rows[12:]))
        self.assertLess(rows[12]["empty_delay_s"], rows[4]["empty_delay_s"])
        self.assertLess(logs["fixed_8.0_empty"][-1]["t_s"], rows[12]["end_s"])
        for dt in (.025, .01):
            c = dict(self.c, step_s=dt)
            fine, _ = experiment(Geometry(c), c, phase_a=True)
            self.assertEqual([r["status"] for r in rows], [r["status"] for r in fine])

    def test_prediction_queue_and_visibility(self):
        self.assertEqual(predict(-30, 10, [10]*8, None, self.c), 10)
        self.assertLess(predict(-15.5, 10, [10]*8, None, self.c), 10)
        self.assertEqual(predict(-15.5, 10, [0]*8, None, self.c), 10)
        self.assertEqual(predict(-5, 4, [4]*8, 2, self.c), 0)
        # Near the bus edge, a sufficiently distant hidden person allows passage.
        self.assertEqual(predict(-2.1, 10, [10]*8, None, self.c), 10)
        short = dict(PREDICTION, horizon_s=0.5)
        self.assertEqual(predict(-2.1, 10, [10]*8, None, self.c, short), 0)

    def test_cleanup_on_fixture_error(self):
        called = []
        sensor = CarlaSensor(self.c, "", 0)
        def fail():
            sensor.cleanup.callback(called.append, True)
            raise RuntimeError("intentional failure")
        sensor.setup = fail
        with self.assertRaises(RuntimeError):
            with sensor:
                self.fail()
        self.assertEqual(called, [True])


if __name__ == "__main__":
    unittest.main()
