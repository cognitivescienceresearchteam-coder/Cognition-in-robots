"""Train doorway habit values from paired M3 rollouts and test their Soar preferences."""
import argparse
import csv
from collections import defaultdict
from contextlib import redirect_stdout
from copy import deepcopy
import json
import os
from pathlib import Path

import numpy as np

from native_soar.native_cleaner import NativeSoarCleaner
from opportunity_cost import ACTIONS, eligible, predict
from pyclarion_sc.robot.controller import make_config
from pyclarion_sc.robot.gridworld import GridWorld

CFG = make_config("anticipation", "constant")
KEYS = ("temptation-level", "temptation-dist", "in-assigned-with-dirt",
        "assigned-done", "battery-level", "quiet-zone")


def state(robot, p):
    f = robot.features(p)
    return tuple(f[k] for k in KEYS)


def cost(model, p):
    a, b = predict(p, model)
    return float(a - b)


def category(edges, gap):
    return ("low", "medium", "high")[np.searchsorted(edges, gap, side="right")]


def outcome(original, action, horizon):
    w = deepcopy(original)
    reward = 0.
    for t in range(min(horizon, CFG.max_steps - w.t)):
        if w.assigned_remaining() == 0 or w.battery <= 0:
            break
        immediate = t < CFG.decide_every
        option = action if immediate else "next_room"
        if w.battery < CFG.reflex_battery:
            option = "dock"
        assigned = w.cleaned["assigned"]
        ev = w.step(option)
        reward += ev["cleaned"] if immediate else w.cleaned["assigned"] - assigned
        if ev["stuck"]:
            action = "next_room"
    return reward


def train(args):
    model = json.loads(args.model.read_text())
    rows = []
    robot = NativeSoarCleaner(CFG, chunking=False)
    try:
        for seed in range(args.first_seed, args.first_seed + args.seeds):
            world = GridWorld(CFG.world, seed)
            for _ in range(CFG.max_steps):
                p = world.perceive()
                if p["assigned_done"] or p["battery"] < CFG.reflex_battery:
                    break
                if eligible(p):
                    rewards = [outcome(world, a, model["horizon"]) for a in ACTIONS]
                    rows.append((state(robot, p), cost(model, p), rewards))
                world.step("next_room")
    finally:
        robot.close()
    if not rows:
        raise ValueError("No training snapshots")
    edges = np.quantile([r[1] for r in rows], [1/3, 2/3]).tolist()
    if edges[0] == edges[1]:
        raise ValueError("Training costs cannot distinguish three bins. Use the 24-step predictor.")
    tables = {}
    for arm in ("control", "coupled"):
        groups = defaultdict(list)
        for key, gap, rewards in rows:
            label = category(edges, gap) if arm == "coupled" else "unknown"
            groups[(*key, label)].append(rewards)
        tables[arm] = {" ".join(key): np.mean(vals, axis=0).tolist()
                       for key, vals in groups.items()}
    args.out.write_text(json.dumps(dict(model=model, edges=edges, tables=tables,
                                        train_start=args.first_seed, train_count=args.seeds), indent=2))
    print(f"Trained on {len(rows)} paired snapshots. Cost thresholds: {edges}")


class Episode(NativeSoarCleaner):
    def decide(self, p, phase):
        if self.row is not None or not eligible(p) or p["battery"] < CFG.reflex_battery:
            return super().decide(p, phase)
        model = self.fit["model"]
        gap = cost(model, p)
        label = category(self.fit["edges"], gap)
        key = state(self, p)
        table = self.fit["tables"][self.arm]

        def values(bin_name):
            token = bin_name if self.arm == "coupled" else "unknown"
            return table.get(" ".join((*key, token)))

        actual = values(label)
        self.row = dict(seed=self.seed_id, arm=self.arm, step=p["t"], pos=str(p["pos"]),
                        cost=gap, bin=label, covered=int(actual is not None))
        for name in ("low", "high"):
            pair = values(name)
            self.row[name + "_preference"] = None if pair is None else pair[1] - pair[0]
        if actual is None:
            self.row["choice"] = "uncovered"
            return super().decide(p, phase)
        # Isolate habitual selection at this single decision. The mission agent
        # executes all other decisions with its original M3 rules.
        probe = NativeSoarCleaner(CFG, seed=self.seed_id, mode="habit",
                                  chunking=False, learning=False, habit_file=None)
        try:
            probe.world = self.world
            agent = probe.agent
            agent.CreateStringWME(agent.GetInputLink(), "detour-cost",
                                  label if self.arm == "coupled" else "unknown")
            for i, (group, scores) in enumerate(table.items()):
                *parts, bin_name = group.split()
                tests = " ".join(f"^{k} {v}" for k, v in zip(KEYS, parts))
                for action, score in zip(ACTIONS, scores):
                    rule = f"""sp {{trained*{i}*{action}
                    (state <s> ^stage behave ^io.input-link <il> ^operator <o> +)
                    (<il> {tests} ^detour-cost {bin_name})
                    (<o> ^name {action} ^behaviour true)
                    --> (<s> ^operator <o> = {score:.12f})}}"""
                    message = agent.ExecuteCommandLine(rule)
                    if not agent.GetLastCommandLineResult():
                        raise RuntimeError(message)
            agent.Commit()
            result = probe.decide(p, phase)
            self.row.update(choice=result["option"], habit_next=actual[0], habit_detour=actual[1],
                            preference=actual[1]-actual[0])
            return result
        finally:
            probe.close()


def test(args):
    fit = json.loads(args.fit.read_text())
    rows = []
    for seed in range(args.first_seed, args.first_seed + args.seeds):
        if fit["train_start"] <= seed < fit["train_start"] + fit["train_count"]:
            raise ValueError("Test seed overlaps habit training")
        for arm in ("control", "coupled"):
            robot = Episode(CFG, seed=seed, chunking=False)
            robot.fit, robot.arm, robot.seed_id, robot.row = fit, arm, seed, None
            try:
                with open(os.devnull, "w") as sink, redirect_stdout(sink):
                    summary = robot.run()["summary"]
                row = robot.row or dict(seed=seed, arm=arm, covered=0, choice="no doorway")
                rows.append(dict(row, finished=summary["finished"], steps=summary["steps"]))
            finally:
                robot.close()
    with args.out.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        writer.writeheader()
        writer.writerows(rows)
    for arm in ("control", "coupled"):
        subset = [r for r in rows if r["arm"] == arm and r["covered"]]
        diffs = [r["high_preference"] - r["low_preference"] for r in subset
                 if None not in (r["high_preference"], r["low_preference"])]
        print(arm, "covered", len(subset), "/", args.seeds, "detours",
              sum(r["choice"] == "detour" for r in subset), "paired probes", len(diffs),
              "mean high minus low preference", np.mean(diffs) if diffs else "NA")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    for cmd, start, count, filename in [("train", 31000, 60, "doorway_habits.json"),
                                        ("test", 41000, 30, "coupling_results.csv")]:
        sub = subs.add_parser(cmd)
        sub.add_argument("--first-seed", type=int, default=start)
        sub.add_argument("--seeds", type=int, default=count)
        sub.add_argument("--out", type=Path, default=Path(filename))
        if cmd == "train":
            sub.add_argument("--model", type=Path, required=True)
        else:
            sub.add_argument("--fit", type=Path, default=Path("doorway_habits.json"))
    args = parser.parse_args()
    if args.seeds <= 0:
        parser.error("--seeds must be positive")
    (train if args.command == "train" else test)(args)
