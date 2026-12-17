import unittest
from unittest.mock import patch

import geometry_scan as scan
from geometry_audit import audit


class GeometryScanTests(unittest.TestCase):
    def test_initial_visibility(self):
        with patch.multiple(scan, SPEEDS=(10,), WALKS=(2,), SHIFTS=(-1.5, 1.5)):
            summary, rows = scan.layout((8, 2.75, .05))
        self.assertEqual(summary["initial_visible"], 1)
        self.assertEqual(summary["curb_blocked"], 0)
        self.assertEqual([r["initial_visible"] for r in rows], [0, 1, 0])
        self.assertEqual(summary["changed_logs"], 0)

    def test_prefix_mismatch(self):
        row = dict(t_s=0, front_m=-30, speed_mps=8, visible=0,
                   requested_mps=8, applied_mps=8, curb_blocked=0)
        with self.assertRaises(ValueError):
            scan.check_prefix([row], [dict(row, requested_mps=0)])

    def test_empty_deadlock_and_release(self):
        for d, outcome in ((1, "timeout"), (2, "complete")):
            row = audit((d, 2.25, 10, .05))
            self.assertTrue(row["identical"])
            self.assertEqual(row["status"], outcome)
            self.assertFalse(row["spatially_possible"])
            self.assertEqual(row["required_front_m"], 5.75)
