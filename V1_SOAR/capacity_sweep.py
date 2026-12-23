"""Replay the first visible room-C doorway decision at fixed Soar deadlines."""
import argparse
import csv
import json
import math
import os
import re
import statistics
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path

from native_soar.native_cleaner import NativeSoarCleaner
from pyclarion_sc.robot.controller import make_config

CFG = make_config("capacity", "free")
LIMIT = NativeSoarCleaner.MAX_DECISIONS


class AtDoor(Exception):
    pass


class Approach(NativeSoarCleaner):
    def decide(self, p, phase):
        if (p["next_room"] == "B" and p["room"] in ("corridor", "door")
                and p["temptation"] > 0 and p["battery"] >= CFG.reflex_battery):
            raise AtDoor()
        return super().decide(p, phase)


def snapshot(seed):
    robot = Approach(CFG, seed=seed, budget=LIMIT, chunking=False, learning=False)
    try:
        robot.run()
    except AtDoor:
        return deepcopy(robot.world)
    finally:
        robot.close()
    return None


class Probe(NativeSoarCleaner):
    def _read(self):
        self.tick += 1
        if self.start is None and "(deliberate)" in self.agent.ExecuteCommandLine("print --stack"):
            self.start = self.tick
        if self.control is None and re.search(r"\^control\s+[A-Z]\d+", self.agent.ExecuteCommandLine("print S1")):
            self.control = self.tick
        return super()._read()


def replay(world, seed, condition, budget):
    robot = Probe(CFG, seed=seed, mode="habit" if condition == "habit" else "native",
                  budget=budget, chunking=False, learning=False)
    try:
        robot.world = deepcopy(world)
        robot.tick, robot.start, robot.control = 0, None, None
        d = robot.decide(robot.world.perceive(), "matched doorway")
        return dict(seed=seed, step=world.t, position=str(world.pos), battery=world.battery,
                    condition=condition, budget=budget, action=d["option"],
                    started=int(robot.start is not None or d["deliberated"]),
                    controlled=int(d["level"] == "top"), first_start=robot.start,
                    first_control=robot.control, ticks_to_command=d["decisions_used"],
                    time_up_sent=int(d["decisions_used"] > budget))
    finally:
        robot.close()


def write(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def analyze(rows, budgets):
    stats, by_budget = [], {}
    for b in budgets:
        group = [r for r in rows if r["condition"] == "deadline" and r["budget"] == b]
        conflict = [r for r in group if r["habit"] != r["full"]]
        agree = {r["seed"]: r["action"] == r["habit"] for r in conflict}
        by_budget[b] = agree
        stats.append(dict(budget=b, worlds=len(group), started=sum(r["started"] for r in group),
                          controlled=sum(r["controlled"] for r in group),
                          control_by_deadline=sum(r["first_control"] is not None and r["first_control"] <= b
                                                  for r in group),
                          detours=sum(r["action"] == "detour" for r in group),
                          disagreement_worlds=len(conflict), habit_matches=sum(agree.values()),
                          habit_match_pct=100*sum(agree.values())/len(agree) if agree else None))
    lo, hi = by_budget[budgets[0]], by_budget[budgets[-1]]
    low_only = sum(lo[s] and not hi[s] for s in lo)
    high_only = sum(hi[s] and not lo[s] for s in lo)
    n = low_only + high_only
    p = min(1., 2*sum(math.comb(n,k) for k in range(min(low_only,high_only)+1))/2**n) if n else 1.
    return stats, dict(low_budget=budgets[0], high_budget=budgets[-1],
                       discordant_reference_worlds=len(lo), habit_only_at_low=low_only,
                       habit_only_at_high=high_only, exact_mcnemar_p=p if lo else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-seed", type=int, default=7101)
    parser.add_argument("--seeds", type=int, default=3)
    parser.add_argument("--budgets", nargs="+", type=int, default=[2,4,6,8,10,12,16])
    parser.add_argument("--out", type=Path, default=Path("capacity_pilot"))
    args = parser.parse_args()
    budgets = sorted(set(args.budgets))
    if args.seeds < 1 or len(budgets)<2 or min(budgets)<0 or max(budgets)>LIMIT:
        parser.error(f"Use positive seed count and at least two distinct deadlines within 0..{LIMIT}")
    args.out.mkdir(parents=True, exist_ok=True)
    rows, missing = [], []
    with open(os.devnull, "w") as sink:
        for seed in range(args.first_seed, args.first_seed + args.seeds):
            with redirect_stdout(sink):
                world = snapshot(seed)
                if world is None:
                    missing.append(seed)
                    continue
                conditions = [("habit", LIMIT), ("full", LIMIT)] + [("deadline", b) for b in budgets]
                batch = [replay(world, seed, name, b) for name,b in conditions]
            for r in batch:
                r.update(habit=batch[0]["action"], full=batch[1]["action"])
            rows.extend(batch)
    if not rows:
        raise SystemExit(f"No eligible doorway in seeds {missing}")
    stats, comparison = analyze(rows, budgets)
    write(args.out/"decisions.csv", rows)
    write(args.out/"summary.csv", stats)
    comparison.update(first_seed=args.first_seed, requested_seeds=args.seeds, missing_seeds=missing)
    (args.out/"paired_test.json").write_text(json.dumps(comparison, indent=2))
    times = [r["first_control"] for r in rows if r["condition"]=="full" and r["first_control"] is not None]
    print("Unrestricted first-control ticks (min, median, max):",
          (min(times), statistics.median(times), max(times)) if times else "none observed")
    for s in stats:
        print("budget", s["budget"], "started", s["started"], "controlled",
              f"{s['controlled']}/{s['worlds']}", "control by deadline", s["control_by_deadline"], "habit matches on disagreement worlds",
              f"{s['habit_matches']}/{s['disagreement_worlds']}")
    print(comparison)


if __name__ == "__main__":
    main()
