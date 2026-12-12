"""Quick tests of the M1 package (development seed 5001 only).   python -m unittest discover -s tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from m1_clarion import VARIANTS, run_one  # noqa: E402

DEV = 5001


class TestM1(unittest.TestCase):
    def test_every_variant_runs(self):
        for v in VARIANTS:
            m = run_one(v, "shift", "quiet", DEV)
            self.assertGreater(m["steps"], 50, v)

    def test_baselines_bracket_the_model(self):
        self.assertEqual(run_one("clarion_plan_only", "anticipation", "anticipation", DEV)["lapse_rate"], 0.0)
        self.assertEqual(run_one("clarion_habit_only", "anticipation", "anticipation", DEV)["lapse_rate"], 1.0)

    def test_anticipation_manipulation(self):
        m = run_one("clarion", "anticipation", "anticipation", DEV)
        self.assertGreater(m["p_explicit_approach"], m["p_explicit_past"])

    def test_fixed_drives_remove_anticipation_signal(self):
        a = run_one("A1_fixed_drives", "anticipation", "anticipation", DEV)
        c = run_one("A1_fixed_drives", "anticipation", "constant", DEV)
        self.assertEqual(a["lapse_rate"], c["lapse_rate"])

    def test_shift_lowers_deficit(self):
        q = run_one("clarion", "shift", "quiet", DEV)["deficit_entering_B"]
        f = run_one("clarion", "shift", "free", DEV)["deficit_entering_B"]
        self.assertLess(q, f)


if __name__ == "__main__":
    unittest.main()
