"""Run the M3 anticipation experiment with a frozen native habit."""
import argparse
import csv
import json
import math
from pathlib import Path

from native_soar.native_cleaner import NativeSoarCleaner
from opportunity_cost import ACTIONS, MODEL, eligible, predict
from pyclarion_sc.robot.controller import make_config


class CostCleaner(NativeSoarCleaner):
    def __init__(self, cfg, seed, model, apply):
        super().__init__(cfg, seed=seed, chunking=False, learning=False)
        self.model = model
        self.rows = []
        self.choice_recorded = False
        self.apply_cost = apply
        if apply:
            agent = self.agent
            il = agent.GetInputLink()
            self.scores = {a: agent.CreateFloatWME(il, "task-score-" + a, 0.)
                           for a in ACTIONS}
            for action in ACTIONS:
                rule = "eval*apply*" + action.replace("_", "-")
                for command in [f"excise {rule}", f"""sp {{{rule}
                    (state <ss> ^operator <o> ^superstate.io.input-link <il>)
                    (<o> ^name evaluate ^candidate {action})
                    (<il> ^task-score-{action} <value>)
                    -->
                    (<ss> ^evaluation <e>)
                    (<e> ^operator {action} ^value <value>)
                }}"""]:
                    result = agent.ExecuteCommandLine(command)
                    if not agent.GetLastCommandLineResult():
                        self.close()
                        raise RuntimeError(result)
            agent.Commit()

    def decide(self, p, phase):
        pair = not self.choice_recorded and eligible(p) and p["battery"] >= self.cfg.reflex_battery
        scores = (0.8, -1.)  # stock M3 evaluations outside the experiment
        if pair:
            q_next, q_detour = predict(p, self.model)
            gap = float(q_next - q_detour)
            self.choice_recorded = True
            if self.apply_cost and abs(gap) > 1e-9:
                # Bounded signed advantage on M3's existing task-value scale.
                advantage = math.tanh(gap)
                scores = (advantage, -advantage)
        if self.apply_cost:
            for action, score in zip(ACTIONS, scores):
                self.agent.Update(self.scores[action], score)
            self.agent.Commit()
        result = super().decide(p, phase)
        if pair:
            self.rows.append(dict(step=p["t"], phase=phase, dirt=p["temptation"],
                                  distance=p["temptation_distance"], q_next=q_next,
                                  q_detour=q_detour, signed_detour_cost=gap,
                                  detour_task_score=scores[1], option=result["option"],
                                  deliberated=result["deliberated"], level=result["level"]))
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument("--mode", choices=["observe", "apply"], default="observe")
    parser.add_argument("--seed", type=int, default=5001)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    model = json.loads(args.model.read_text())
    robot = CostCleaner(make_config("anticipation", "constant"), args.seed,
                        model, args.mode == "apply")
    try:
        episode = robot.run()
    finally:
        robot.close()
    dest = args.out or Path(f"opportunity_h{model['horizon']}_{args.mode}_{args.seed}.csv")
    fields = ("step phase dirt distance q_next q_detour signed_detour_cost "
              "detour_task_score option deliberated level").split()
    with dest.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(robot.rows)
    print(f"{len(robot.rows)} doorway decisions written to {dest}")
    print(episode["summary"])
