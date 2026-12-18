import unittest

from challenge import occluded
from crossing_control import controller, simulate, swept, reserve
from pilot import CONFIG, Geometry


class PassageTests(unittest.TestCase):
    def run_case(self, policy, d=.5, lateral=1.25, speed=10, walk=None, shift=None):
        c = dict(CONFIG, bus_front_m=-d, bus_near_m=lateral, speed_mps=speed)
        return simulate(c, controller(policy,c),walk,shift,trace=True)

    def test_deadlock(self):
        for policy in ("brake","go"):
            result,_,_ = self.run_case(policy)
            self.assertEqual(result["status"],"timeout")
        for policy in ("peek","dual","guarded"):
            result,_,_ = self.run_case(policy)
            self.assertEqual(result["status"],"complete")

    def test_guard_requires_positive_reserve(self):
        with self.assertRaises(ValueError):
            reserve("dual", dict(CONFIG,bus_front_m=-.3))

    def test_commitment_before_visibility(self):
        result,_,log = self.run_case("dual",5,2.25,12,1.,1.5)
        self.assertLess(result["commit_s"],result["first_seen_s"])
        self.assertGreater(result["slack_s"],0)
        self.assertTrue(all(r[5]==12 for r in log if r[7]))
        self.assertFalse(result["swept_contact"])

    def test_hidden_input(self):
        _,history,_ = self.run_case("dual")
        c = dict(CONFIG,bus_front_m=-.5,bus_near_m=1.25)
        simulate(c,controller("dual",c),1.,1.5,history)
        with self.assertRaises(AssertionError):
            simulate(c,controller("dual",c),1.,1.5,history[1:])

    def test_between_steps(self):
        self.assertTrue(swept(4.6,10,10,1.26,2,CONFIG))
        self.assertFalse(swept(4.6,10,10,1.30,2,CONFIG))
        result,_,_ = self.run_case("dual",walk=3.5,shift=5.2)
        self.assertEqual(result["status"],"complete")
        self.assertEqual(result["swept_contact"],1)
        self.assertFalse(self.run_case("guarded",walk=3.5,shift=5.2)[0]["swept_contact"])

    def test_finite_visibility(self):
        self.assertTrue(occluded(-30,5.5,CONFIG))
        self.assertFalse(occluded(-30,12,CONFIG))
        self.assertTrue(Geometry(CONFIG).blocked(-30,12))
        self.assertFalse(occluded(-2,3,CONFIG))
