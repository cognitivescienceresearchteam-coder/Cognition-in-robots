"""
Robustness of M1: the anticipation (H1b) and shift (H2) effects across the cost c and temperature tau
of the explicitness choice (Document 1, Section 9.1).

    python run_sweep.py                       # 5 costs x 3 temperatures x 100 seeds (about 4 minutes)
    python run_sweep.py --summarize results/sweep_cost_temperature_seeds_1-100.csv
"""
import argparse
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common.runner import run_many  # noqa: E402
from common.stats import fci, fmt, h1b_diffs, paired_diffs, test_diff  # noqa: E402
from m1_clarion import run_one  # noqa: E402

COSTS = (0.12, 0.16, 0.185, 0.22, 0.26)
TAUS = (0.4, 0.7, 1.0)
CONDS = [("anticipation", "anticipation"), ("anticipation", "constant"), ("shift", "quiet"), ("shift", "free")]


def job(cost, tau, scenario, condition, seed):
    m = run_one("clarion", scenario, condition, seed, overrides={"cost": cost, "temperature": tau})
    m.update({"cost": cost, "temperature": tau})
    return m


def summarize(path):
    s = pd.read_csv(path)
    print("| c | tau | H1b [95% CI] | H2 [95% CI] |\n|---|---|---|---|")
    for (c, t), g in s.groupby(["cost", "temperature"]):
        g = g.assign(variant="clarion")
        e1, e2 = test_diff(h1b_diffs(g, "clarion"), "H1b"), test_diff(paired_diffs(g, "clarion", "quiet", "free", "lapse_after_A", "shift"), "H2")
        print(f"| {c} | {t} | {fmt(e1['mean'])} {fci(e1['ci95'])} | {fmt(e2['mean'])} {fci(e2['ci95'])} |")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=100)
    ap.add_argument("--summarize")
    ap.add_argument("--out", default=os.path.join(HERE, "results", "my_sweep.csv"))
    a = ap.parse_args()
    if a.summarize:
        summarize(a.summarize)
    else:
        jobs = [(c, t, s, k, seed) for c in COSTS for t in TAUS for s, k in CONDS for seed in range(1, a.seeds + 1)]
        run_many(job, jobs, a.out)
        summarize(a.out)
