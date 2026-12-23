"""Read M3 valuations around its first doorway decision without advancing the world."""
import argparse
import csv
import json
from pathlib import Path
import re

from native_soar.native_cleaner import habit_table
from opportunity_cost import eligible, predict
from run_opportunity_cost import CostCleaner
from pyclarion_sc.robot.controller import make_config


class Probe(CostCleaner):
    def live_detour_value(self):
        # Evaluation records are transient. Read the identifier while it exists.
        query = self.agent.ExecuteCommandLine
        matches = query("print (* ^operator detour)")
        values = []
        for identifier in set(re.findall(r"\(([A-Z]\d+)\s", matches)):
            record = query(f"print {identifier}")
            value = re.search(r"\^value ([-+.\deE]+)", record)
            if value:
                values.append(float(value[1]))
        if len(values) > 1:
            raise RuntimeError("Multiple live detour evaluations")
        return values[0] if values else None

    def snapshot(self, moment):
        p = self.percept
        features = self.features(p)
        matching = [v for conditions, v in self.habits
                    if conditions.get("name") == "detour"
                    and all(features.get(k) == val for k, val in conditions.items()
                            if k != "name")]
        next_value, detour_value = predict(p, self.model)
        live = self.live_detour_value()
        return dict(moment=moment, step=p["t"], q_next=next_value,
                    q_detour=detour_value, signed_cost=next_value-detour_value,
                    habit_rule_count=len(matching),
                    frozen_detour_habit=sum(matching) if matching else None,
                    live_detour_evaluation=live)

    def _read(self):
        command = super()._read()
        if self.probing:
            if command is None:
                row = self.snapshot("before")
                if row["live_detour_evaluation"] is not None:
                    self.before = row
            else:
                self.after = self.snapshot("after")
        return command

    def decide(self, p, phase):
        self.probing = (not self.choice_recorded and eligible(p)
                        and p["battery"] >= self.cfg.reflex_battery)
        if self.probing:
            self.percept = p
            self.before = self.snapshot("before")
            self.before["live_detour_evaluation"] = None
        result = super().decide(p, phase)
        if self.probing:
            for row in (self.before, self.after):
                row.update(option=result["option"], deliberated=result["deliberated"])
                self.measurements.append(row)
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=5001)
    parser.add_argument("--mode", choices=["apply", "observe"], default="apply")
    args = parser.parse_args()
    model = json.loads(args.model.read_text())
    robot = Probe(make_config("anticipation", "constant"), args.seed, model,
                  args.mode == "apply")
    try:
        robot.habits = habit_table()
        robot.measurements = []
        robot.run()
    finally:
        robot.close()
    if not robot.measurements:
        raise SystemExit("Episode had no eligible doorway decision")
    dest = Path(f"valuation_h{model['horizon']}_{args.mode}_{args.seed}.csv")
    with dest.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=robot.measurements[0])
        writer.writeheader()
        writer.writerows(robot.measurements)
    print(dest)
