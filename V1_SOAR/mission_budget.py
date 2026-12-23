"""Paired quiet/free histories with a persistent M3 planning-cycle reserve."""
import argparse
import csv
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
import os

from native_soar.native_cleaner import NativeSoarCleaner
from pyclarion_sc.robot.controller import make_config


class MissionCleaner(NativeSoarCleaner):
    def __init__(self, cfg, seed, arm, total, protect):
        super().__init__(cfg, seed=seed, chunking=False, learning=False)
        self.arm, self.left, self.protect = arm, total, protect
        self.log = []
        self.door = None

    def budget(self, p):
        # The existing native bridge raises time-up before its first cycle
        # when the budget is zero. Otherwise allow its ordinary execution.
        return 0 if self.gate in ("empty", "save") else self.MAX_DECISIONS

    def _read(self):
        stack = self.agent.ExecuteCommandLine("print --stack")
        if "(deliberate)" in stack:
            self.spent += 1
            if self.left is not None:
                if self.left <= 0:
                    raise RuntimeError("Planner remained selected after its deadline")
                self.left -= 1
                if self.left == 0:
                    self.agent.Update(self.w["time-up"], "true")
                    self.agent.Commit()
        return super()._read()

    def decide(self, p, phase):
        before = self.left
        doorway = (p["room"] in ("corridor", "door") and p["next_room"] == "B"
                   and p["temptation"] > 0 and p["battery"] >= self.cfg.reflex_battery)
        self.gate = "open"
        if before == 0:
            self.gate = "empty"
        elif self.arm == "conserve" and doorway and before <= self.protect:
            self.gate = "save"
        self.spent = 0
        if doorway and self.door is None:
            self.door = (deepcopy(self.world), before)
        d = super().decide(p, phase)
        self.log.append(dict(step=p["t"], phase=phase, room=p["room"], gate=self.gate,
                             reserve_before=before, planning_cycles=self.spent,
                             reserve_after=self.left, started=int(self.spent > 0),
                             controlled=int(d["level"] == "top"), option=d["option"],
                             exhausted_during=int(self.spent > 0 and self.left == 0)))
        return d


def save(folder, name, rows):
    if rows:
        with (folder / name).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def study(args):
    args.out.mkdir(parents=True, exist_ok=True)
    decisions, episodes, probes = [], [], []
    with open(os.devnull, "w") as sink:
        for seed in range(args.first_seed, args.first_seed + args.seeds):
            common = None
            for arm in ("unlimited", "cap", "conserve"):
                for history in ("free", "quiet"):
                    tags = dict(seed=seed, policy=arm, history=history)
                    cfg = make_config("shift", history)
                    robot = MissionCleaner(cfg, seed, arm, None if arm == "unlimited" else args.total,
                                           args.protect)
                    try:
                        with redirect_stdout(sink):
                            summary = robot.run()["summary"]
                        decisions.extend(dict(**tags, **row) for row in robot.log)
                        episodes.append(dict(**tags, total=args.total, protect=args.protect,
                                             reached_door=int(robot.door is not None),
                                             planning_cycles=sum(r["planning_cycles"] for r in robot.log),
                                             room_a_cycles=sum(r["planning_cycles"] for r in robot.log
                                                               if r["room"] == "A"),
                                             **{k:summary[k] for k in ("finished","steps","detour_steps",
                                                                      "assigned_cleaned_pct","battery_used")}))
                        door = robot.door
                    finally:
                        robot.close()
                    if arm == "unlimited" and history == "free" and door:
                        common = door[0]
                    if common is None or door is None:
                        continue
                    # Transfer only the observed reserve. Every probe sees
                    # the same world, seed, and fresh agent for this seed.
                    probe = MissionCleaner(make_config("shift","free"), seed, arm, door[1], args.protect)
                    try:
                        probe.world = deepcopy(common)
                        with redirect_stdout(sink):
                            probe.decide(probe.world.perceive(), "matched doorway")
                        probes.append(dict(**tags, **probe.log[-1]))
                    finally:
                        probe.close()
            print("Completed seed", seed, flush=True)
    save(args.out, "decisions.csv", decisions)
    save(args.out, "episodes.csv", episodes)
    save(args.out, "matched_doorways.csv", probes)
    for arm in ("unlimited","cap","conserve"):
        for history in ("free","quiet"):
            rows = [p for p in probes if p["policy"] == arm and p["history"] == history]
            print(arm, history, "matched probes", len(rows), "started", sum(p["started"] for p in rows),
                  "saved", sum(p["gate"] == "save" for p in rows),
                  "detours", sum(p["option"] == "detour" for p in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--total", type=int, default=350)
    parser.add_argument("--protect", type=int, default=80)
    parser.add_argument("--first-seed", type=int, default=6101)
    parser.add_argument("--seeds", type=int, default=1)
    parser.add_argument("--out", type=Path, default=Path("mission_budget_results"))
    args = parser.parse_args()
    if args.total < 0 or args.protect < 0 or args.seeds < 1:
        parser.error("Budgets must be nonnegative and seed count positive")
    study(args)
