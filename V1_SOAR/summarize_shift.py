"""Summarize paired quiet/free M3 runs. Use: python summarize_shift.py shift_results"""
import argparse
import csv
from itertools import groupby
from math import comb
from pathlib import Path
from statistics import mean, median


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def exact(a, b):
    n = a + b
    return min(1, 2 * sum(comb(n, k) for k in range(min(a, b) + 1)) / 2**n)


def summarize(folder):
    probes = read(folder / "matched_doorways.csv")
    episodes = read(folder / "episodes.csv")
    results = []
    for policy, group in groupby(sorted(episodes, key=lambda r: r["policy"]), key=lambda r: r["policy"]):
        missions = list(group)
        for source, rows, metrics in [
            ("doorway", [r for r in probes if r["policy"] == policy],
             ["detour", "started", "saved", "empty", "reserve_before"]),
            ("mission", missions, ["room_a_cycles", "planning_cycles", "steps", "finished",
                                   "assigned_cleaned_pct", "battery_used"])]:
            pairs = {}
            for r in rows:
                item = pairs.setdefault(r["seed"], {})
                if r["history"] in item:
                    raise ValueError(f"Duplicate row: {policy} {source} {r['seed']}")
                item[r["history"]] = r
            for metric in metrics:
                def value(r):
                    if metric == "detour": return int(r["option"] == "detour")
                    if metric in ("saved", "empty"): return int(r["gate"] == ("save" if metric == "saved" else "empty"))
                    if metric == "finished": return int(r[metric] == "True")
                    return float(r[metric]) if r[metric] != "" else None
                vals = [(value(p["free"]), value(p["quiet"])) for p in pairs.values()
                        if "free" in p and "quiet" in p]
                vals = [(f,q) for f,q in vals if f is not None and q is not None]
                if not vals: continue
                diff = [q-f for f,q in vals]
                up, down = sum(d>0 for d in diff), sum(d<0 for d in diff)
                binary = metric in ("detour","started","saved","empty","finished")
                results.append(dict(policy=policy,source=source,metric=metric,pairs=len(vals),
                                    free_mean=mean(f for f,q in vals),quiet_mean=mean(q for f,q in vals),
                                    mean_difference=mean(diff),median_difference=median(diff),
                                    increased=up,decreased=down,unchanged=len(diff)-up-down,
                                    exact_p=exact(up,down) if binary and up+down else ""))
    out = folder / "paired_summary.csv"
    with out.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0])
        writer.writeheader()
        writer.writerows(results)
    print(out)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    summarize(parser.parse_args().folder)
