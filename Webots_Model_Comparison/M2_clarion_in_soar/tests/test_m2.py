"""Quick tests of the M2 package (development seed 5001).   python -m unittest discover -s tests"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from clarion_in_soar import VARIANTS, build, run_one  # noqa: E402
from pyclarion_sc.core.choice import boltzmann_probs  # noqa: E402
from pyclarion_sc.robot.controller import make_config  # noqa: E402

DEV = 5001


class TestM2(unittest.TestCase):
    def test_every_variant_runs(self):
        for v in VARIANTS:
            self.assertGreater(run_one(v, "shift", "quiet", DEV)["steps"], 50, v)

    def test_soar_explicitness_matches_clarion_formula(self):
        """Soar's Boltzmann choice over 21 level operators = CLARION's Eq. 2-4."""
        cfg = make_config("anticipation", "anticipation")
        robot = build("clarion_in_soar", "anticipation", "anticipation", DEV)
        p = robot.world.perceive()
        draws = [robot.decide(p, "cleaning room A")["p_explicit"] for _ in range(800)]
        robot.close()
        v = cfg.achievement_stimulus * cfg.achievement_deficit * cfg.achievement_satisfaction
        probs = boltzmann_probs(np.arange(21) * (v - cfg.cost), cfg.temperature)
        self.assertAlmostEqual(float(np.mean(draws)), float((probs * np.arange(21)).sum() / 20), delta=0.03)

    def test_baselines(self):
        self.assertEqual(run_one("M2_plan_only", "anticipation", "anticipation", DEV)["lapse_rate"], 0.0)
        self.assertGreater(run_one("M2_habit_only", "anticipation", "anticipation", DEV)["lapse_rate"], 0.9)

    def test_fixed_drives_make_anticipation_conditions_equal(self):
        a = run_one("M2_A1_fixed_drives", "anticipation", "anticipation", DEV)
        c = run_one("M2_A1_fixed_drives", "anticipation", "constant", DEV)
        self.assertEqual(a["lapse_rate"], c["lapse_rate"])


if __name__ == "__main__":
    unittest.main()
