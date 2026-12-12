"""
M2, CLARION's equations written as Soar rules, and its variants.

The model is clarion_cleaner.soar (64 productions) run through the bridge soar_cleaner.py, in the same
grid world and episode loop as CLARION (pyclarion-sc, bundled).

  clarion_in_soar        the model; the habit is the function CLARION's network imitates, written as Soar rules
  clarion_in_soar_mlp    the same, but the habit's values come from CLARION's trained network (input-link)
  M2_plan_only           baseline: explicitness always 1
  M2_habit_only          baseline: explicitness always 0
  M2_A1_fixed_drives     ablation: achievement stimulus fixed, no deficit decline (Soar parameters only)
  M2_A2_no_cost          ablation: cost of explicitness c = 0 (Soar parameter only)

The two ablations change only the parameters Soar reads from the input-link (^params); no rule changes.
"""
from __future__ import annotations

from dataclasses import replace

from common.measures import episode_measures, logged
from pyclarion_sc.robot.controller import make_config

from .soar_cleaner import SoarCleaner

VARIANTS = {
    "clarion_in_soar": {},
    "clarion_in_soar_mlp": {"habit": "mlp"},
    "M2_plan_only": {"overrides": {"controller": "plan_only"}},
    "M2_habit_only": {"overrides": {"controller": "habit_only"}},
    "M2_A1_fixed_drives": {"fixed_drives": True},
    "M2_A2_no_cost": {"overrides": {"cost": 0.0}},
}


def build(variant, scenario, condition, seed, overrides=None):
    spec = VARIANTS[variant]
    cfg = make_config(scenario, condition, **{**spec.get("overrides", {}), **(overrides or {})})
    if spec.get("fixed_drives"):
        cfg = replace(cfg, achievement_stimulus_ahead=cfg.achievement_stimulus,
                      achievement_stimulus_after=cfg.achievement_stimulus, k_decline=0.0, phase1_satisfaction=None)
    return logged(SoarCleaner)(cfg, seed=seed, habit=spec.get("habit", "rules"))


def run_one(variant, scenario, condition, seed, overrides=None, return_episode=False):
    robot = build(variant, scenario, condition, seed, overrides)
    try:
        ep = robot.run()
    finally:
        robot.close()
    m = episode_measures(ep)
    m.update({"variant": variant, "scenario": scenario, "condition": condition, "seed": seed})
    return (m, ep) if return_episode else m


def trace_row(d):
    if d.get("reflex"):
        return {"t": d["t"], "phase": d["phase"], "chosen": "dock", "level": "reflex"}
    ach, en = d["drives"]["achievement"], d["drives"]["energy"]
    return {"t": d["t"], "phase": d["phase"], "room": d.get("room"), "battery": round(d.get("battery", 0), 3),
            "temptation": round(d.get("temptation", 0.0), 3), "ach_stimulus": ach["stimulus"],
            "ach_deficit": ach["deficit"], "ach_strength": ach["strength"], "energy_strength": en["strength"],
            "goal": d["goal"], "value": d["value"], "net_benefit": d["net"],
            "explicitness_level": d["explicitness_level"], "p_explicit": d["p_explicit"],
            "soar_rule": d["soar_rule"], "plan_says": d["top_option"], "habit_best": d["bottom_option"],
            "chosen": d["option"], "level": d["level"], "conflict": d["conflict"]}
