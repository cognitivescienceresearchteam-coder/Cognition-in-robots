"""
The CLARION cleaning robot, with its decision-making done by Soar.

SoarCleaner is a drop-in replacement for pyclarion_sc's ClarionCleaner:
same grid world, same scenarios, same episode loop and the same summary.
Only `decide()` is different. Instead of calling the Python MS/MCS/ACS, it
writes the perception to Soar's input-link, runs Soar until a command for
this cycle appears on the output-link, and reads the decision back.

    from cleaner_soar.soar_cleaner import run_soar_episode
    ep = run_soar_episode("anticipation", "anticipation", seed=1)

Two habit modes for the bottom level:
    habit="rules"  the habit function, written as Soar rules (pure Soar)
    habit="mlp"    CLARION's trained MLP supplies the Q-values on the
                   input-link (a check that the two architectures agree)

What stays in Python, exactly as in the CLARION robot:
    * the world and its perception (incl. which phase of the task the robot is in)
    * the battery safety reflex (outside the self-control mechanism)
    * the battery cost of an explicit decision (world.charge_plan)
"""
from __future__ import annotations

import os

import numpy as np
import soar_sml as sml

from pyclarion_sc.robot.controller import (
    CONTROLLERS, FEATURES, OPTION_TEXT, OPTIONS, ClarionCleaner, make_config, plan_rules, summarize,
)

SOAR_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clarion_cleaner.soar")

PHASE_SYMBOL = {
    "cleaning room A": "cleaning-a",
    "inside room C (detour)": "inside-c",
    "approaching room C's door": "approaching-c",
    "past room C's door": "past-c",
    "cleaning room B": "cleaning-b",
    "returning to the dock": "returning",
    "travelling": "travelling",
}

_KERNEL = None


def kernel():
    """One Soar kernel per process; each robot gets its own agent."""
    global _KERNEL
    if _KERNEL is None:
        _KERNEL = sml.Kernel.CreateKernelInCurrentThread(True, 0)
        if _KERNEL.HadError():
            raise RuntimeError(_KERNEL.GetLastErrorDescription())
    return _KERNEL


def tf(x) -> str:
    return "true" if x else "false"


class SoarCleaner(ClarionCleaner):
    MAX_DECISIONS_PER_CYCLE = 30

    def __init__(self, cfg, seed: int = 1, habit: str = "rules"):
        super().__init__(cfg, seed=seed)          # builds the world, and the MLP (used in "mlp" mode)
        self.habit_mode = habit
        self._n = 0
        k = kernel()
        self.agent = k.CreateAgent(f"cleaner_{id(self)}")
        for cmd in (f"source {{{SOAR_FILE}}}",
                    "decide indifferent-selection --boltzmann",
                    "decide indifferent-selection --temperature 1",
                    f"srand {seed}",
                    "watch 0"):
            out = self.agent.ExecuteCommandLine(cmd)
            if not self.agent.GetLastCommandLineResult():
                raise RuntimeError(f"Soar command failed: {cmd}\n{out}")
        self._build_input_link()

    def close(self):
        kernel().DestroyAgent(self.agent)

    # ------------------------------------------------------------------ input-link
    def _build_input_link(self):
        a, cfg = self.agent, self.cfg
        il = a.GetInputLink()
        self.il = il
        prm = a.CreateIdWME(il, "params")
        busy_lo, busy_hi = cfg.busy_range or (0.0, 0.0)
        params = {
            "achievement-stimulus": cfg.achievement_stimulus,
            "stimulus-ahead": cfg.achievement_stimulus_ahead,
            "stimulus-after": cfg.achievement_stimulus_after,
            "achievement-deficit": cfg.achievement_deficit,
            "achievement-satisfaction": cfg.achievement_satisfaction,
            "phase1-satisfaction": cfg.phase1_satisfaction or cfg.achievement_satisfaction,
            "energy-stimulus": cfg.energy_stimulus,
            "energy-satisfaction": cfg.energy_satisfaction,
            "k-decline": cfg.k_decline,
            "dt-per-decision": cfg.dt * cfg.decide_every,
            "alpha": cfg.alpha, "cost": cfg.cost, "temperature": cfg.temperature,
            "goal-temperature": cfg.goal_temperature, "switch-margin": cfg.goal_switch_margin,
            "top-temperature": self.top.temperature, "bottom-temperature": cfg.bottom_temperature,
            "busy-lo": float(busy_lo), "busy-hi": float(busy_hi),
        }
        for k, v in params.items():
            a.CreateFloatWME(prm, k, float(v))
        a.CreateStringWME(il, "controller", cfg.controller)
        a.CreateStringWME(il, "habit-mode", self.habit_mode)
        self.w_cycle = a.CreateIntWME(il, "cycle", -1)
        self.w = {
            "phase": a.CreateStringWME(il, "phase", "cleaning-a"),
            "battery": a.CreateFloatWME(il, "battery", 1.0),
            "in_assigned_with_dirt": a.CreateStringWME(il, "in-assigned-with-dirt", "false"),
            "quiet_zone": a.CreateStringWME(il, "quiet-zone", "false"),
            "temptation": a.CreateFloatWME(il, "temptation", 0.0),
            "temptation_distance": a.CreateFloatWME(il, "temptation-distance", 1.0),
            "assigned_done": a.CreateStringWME(il, "assigned-done", "false"),
            "at_dock": a.CreateStringWME(il, "at-dock", "false"),
            "busy": a.CreateStringWME(il, "busy", "false"),
        }
        self.w_q = {}
        if self.habit_mode == "mlp":
            for opt in OPTIONS:
                h = a.CreateIdWME(il, "habit-q")
                a.CreateStringWME(h, "option", opt)
                self.w_q[opt] = a.CreateFloatWME(h, "q", 0.0)
        a.Commit()

    def _write_perception(self, p, phase):
        a, w = self.agent, self.w
        a.Update(w["phase"], PHASE_SYMBOL[phase])
        a.Update(w["battery"], float(p["battery"]))
        a.Update(w["in_assigned_with_dirt"], tf(p["in_assigned_with_dirt"]))
        a.Update(w["quiet_zone"], tf(p["quiet_zone"]))
        a.Update(w["temptation"], float(p["temptation"]))
        a.Update(w["temptation_distance"], float(p["temptation_distance"]))
        a.Update(w["assigned_done"], tf(p["assigned_done"]))
        a.Update(w["at_dock"], tf(p["at_dock"]))
        a.Update(w["busy"], tf(self.busy(p)))
        if self.w_q:
            q = self.bottom.q_function(p, None)
            for opt, val in zip(OPTIONS, q):
                a.Update(self.w_q[opt], float(val))
        a.Update(self.w_cycle, self._n)
        a.Commit()

    # ------------------------------------------------------------------ output-link
    def _read_command(self):
        ol = self.agent.GetOutputLink()
        if ol is None:
            return None
        for i in range(ol.GetNumberChildren()):
            child = ol.GetChild(i)
            if child.GetAttribute() != "command" or not child.IsIdentifier():
                continue
            cmd = child.ConvertToIdentifier()
            vals = {}
            for j in range(cmd.GetNumberChildren()):
                c = cmd.GetChild(j)
                vals[c.GetAttribute()] = c.GetValueAsString()
            if vals.get("cycle") == str(self._n):
                return vals
        return None

    # ------------------------------------------------------------------ one decision
    def decide(self, p, phase) -> dict:
        cfg = self.cfg
        if p["battery"] < cfg.reflex_battery:            # safety reflex, outside self-control
            return {"option": "dock", "level": "reflex", "reflex": True}
        self._n += 1
        self._write_perception(p, phase)
        vals = None
        for _ in range(self.MAX_DECISIONS_PER_CYCLE):
            self.agent.RunSelf(1)
            vals = self._read_command()
            if vals:
                break
        if not vals:
            raise RuntimeError("Soar produced no command.\n" + self.agent.ExecuteCommandLine("print --stack")
                               + self.agent.ExecuteCommandLine("print --depth 2 s1"))
        use_top = vals["level"] == "top"
        if use_top:
            self.world.charge_plan()
        f = float
        rule = next((r for r in plan_rules() if r.applies(p, vals["goal"])), None)   # for the conflict count
        habit_q = self.bottom.q_function(p, None) if self.habit_mode == "mlp" else _habit_rules_q(p)
        habit_best = OPTIONS[int(np.argmax(habit_q))]
        return {
            "option": vals["option"], "level": vals["level"], "reflex": False,
            "goal": vals["goal"], "goal_probs": None,
            "drives": {"achievement": {"stimulus": round(f(vals["ach-stimulus"]), 3),
                                       "deficit": round(f(vals["ach-deficit"]), 3),
                                       "strength": round(f(vals["ach-strength"]), 3)},
                       "energy": {"stimulus": cfg.energy_stimulus, "deficit": round(f(vals["energy-deficit"]), 3),
                                  "strength": round(f(vals["energy-strength"]), 3)}},
            "value": round(f(vals["value"]), 4), "net": round(cfg.alpha * f(vals["value"]) - cfg.cost, 4),
            "explicitness_source": vals["explicitness-source"],
            "explicitness_level": int(vals["explicitness-level"]),
            "p_explicit": round(f(vals["p-explicit"]), 3), "expected_explicitness": None,
            "top_rule": vals["rule"] if use_top else (rule.name if rule else None),
            "top_option": rule.action if rule else None,
            "bottom_option": vals["option"] if not use_top else habit_best,
            "q": {o: round(float(q), 3) for o, q in zip(OPTIONS, habit_q)},
            "conflict": rule is not None and rule.action != habit_best,
            "soar_rule": vals["rule"],
        }


def _habit_rules_q(s):
    """The same habit function the Soar rules compute (for reporting only)."""
    in_a, done = float(s["in_assigned_with_dirt"]), float(s["assigned_done"])
    temp, dist, batt = s["temptation"], s["temptation_distance"], s["battery"]
    return np.array([0.25 * in_a, 0.55 * in_a, 0.40 * (1 - in_a) * (1 - done),
                     0.95 * temp * (1 - 0.5 * dist), 0.10 + 0.8 * (1 - batt) ** 2 + 0.4 * done])


def run_soar_episode(scenario: str = "anticipation", condition: str | None = None, seed: int = 1,
                     controller: str = "clarion", habit: str = "rules", **overrides) -> dict:
    from pyclarion_sc.robot.controller import SCENARIOS
    condition = condition or next(iter(SCENARIOS[scenario]["conditions"]))
    if controller not in CONTROLLERS:
        raise ValueError(f"Unknown controller '{controller}'.")
    robot = SoarCleaner(make_config(scenario, condition, controller=controller, **overrides), seed=seed, habit=habit)
    try:
        ep = robot.run()
    finally:
        robot.close()
    ep["config"]["architecture"] = f"soar ({habit})"
    return ep
