"""
M1, the CLARION cleaning robot, and its variants.

The robot itself is pyclarion_sc.robot.controller.ClarionCleaner (bundled, unchanged). This file only
builds the variants used in the study, exactly as soar-clarion/experiments/harness.py did:

  clarion                  the full model
  clarion_plan_only        baseline: explicitness always 1 (the plan acts whenever a rule applies)
  clarion_habit_only       baseline: explicitness always 0 (the habit network always acts)
  A1_fixed_drives          ablation: achievement stimulus fixed, no deficit decline (no anticipation, no shift)
  A2_no_cost               ablation: cost of explicitness c = 0
  A3_fixed_p25/p50/p75     ablation: explicitness fixed at 0.25 / 0.50 / 0.75 (the MCS no longer chooses it)
  A4_random_explicitness   ablation: explicitness level drawn uniformly, ignoring drives and cost
  A5_no_goal_persistence   ablation: the goal is re-drawn every cycle

    from m1_clarion import run_one
    row = run_one("A1_fixed_drives", "shift", "quiet", seed=7)
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from common.measures import episode_measures, logged
from pyclarion_sc.core.mcs import ExplicitnessDecision
from pyclarion_sc.robot.controller import ClarionCleaner, make_config


class FixedExplicitness(ClarionCleaner):
    """A3: explicitness fixed at P_FIXED (the MCS no longer chooses it)."""
    P_FIXED = 0.5

    def __init__(self, cfg, seed=1):
        super().__init__(cfg, seed=seed)
        p = self.P_FIXED
        self.mcs.select_explicitness = lambda goal, ms, rng: ExplicitnessDecision(
            int(round(p * 20)), p, self.mcs.value(goal, ms), np.zeros(21), np.zeros(21), "ablation")


class RandomExplicitness(ClarionCleaner):
    """A4: explicitness level drawn uniformly (0..20), ignoring drives and cost."""

    def __init__(self, cfg, seed=1):
        super().__init__(cfg, seed=seed)

        def pick(goal, ms, rng):
            j = int(rng.integers(0, 21))
            return ExplicitnessDecision(j, j / 20, self.mcs.value(goal, ms), np.zeros(21), np.full(21, 1 / 21), "ablation")
        self.mcs.select_explicitness = pick


class NoGoalPersistence(ClarionCleaner):
    """A5: the goal is re-drawn (Boltzmann) every cycle."""

    def keep_or_switch_goal(self, p, g):
        self.goal = g.goal
        return g.goal


def fixed(p):
    return type(f"Fixed{int(p * 100)}", (FixedExplicitness,), {"P_FIXED": p})


# variant -> how to build it (the same specification as the study harness)
VARIANTS = {
    "clarion": {},
    "clarion_plan_only": {"overrides": {"controller": "plan_only"}},
    "clarion_habit_only": {"overrides": {"controller": "habit_only"}},
    "A1_fixed_drives": {"fixed_drives": True},
    "A2_no_cost": {"overrides": {"cost": 0.0}},
    "A3_fixed_p25": {"cls": fixed(0.25)},
    "A3_fixed_p50": {"cls": fixed(0.50)},
    "A3_fixed_p75": {"cls": fixed(0.75)},
    "A4_random_explicitness": {"cls": RandomExplicitness},
    "A5_no_goal_persistence": {"cls": NoGoalPersistence},
}


def build(variant, scenario, condition, seed, overrides=None):
    spec = VARIANTS[variant]
    cfg = make_config(scenario, condition, **{**spec.get("overrides", {}), **(overrides or {})})
    if spec.get("fixed_drives"):
        cfg = replace(cfg, achievement_stimulus_ahead=cfg.achievement_stimulus,
                      achievement_stimulus_after=cfg.achievement_stimulus, k_decline=0.0, phase1_satisfaction=None)
    return logged(spec.get("cls", ClarionCleaner))(cfg, seed=seed)


def run_one(variant, scenario, condition, seed, overrides=None, return_episode=False):
    """Run one episode; return its measures (and the full episode if asked)."""
    robot = build(variant, scenario, condition, seed, overrides)
    ep = robot.run()
    m = episode_measures(ep)
    m.update({"variant": variant, "scenario": scenario, "condition": condition, "seed": seed})
    return (m, ep) if return_episode else m


def trace_row(d):
    """One decision, in plain columns, for run_episode.py --trace."""
    if d.get("reflex"):
        return {"t": d["t"], "phase": d["phase"], "chosen": "dock", "level": "reflex"}
    ach, en = d["drives"]["achievement"], d["drives"]["energy"]
    return {"t": d["t"], "phase": d["phase"], "room": d.get("room"), "battery": round(d.get("battery", np.nan), 3),
            "temptation": round(d.get("temptation", 0.0), 3),
            "ach_stimulus": ach["stimulus"], "ach_deficit": ach["deficit"], "ach_strength": ach["strength"],
            "energy_strength": en["strength"], "goal": d["goal"], "value": d["value"], "net_benefit": d["net"],
            "explicitness_level": d["explicitness_level"], "p_explicit": d["p_explicit"],
            "plan_rule": d["top_rule"], "plan_says": d["top_option"], "habit_says": d["bottom_option"],
            "chosen": d["option"], "level": d["level"], "conflict": d["conflict"]}
