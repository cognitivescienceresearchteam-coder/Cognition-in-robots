"""
Analysis of M1 (CLARION): the tests of Document 1 for this model, from a results file.

    python analyze.py                                     # results/grid_seeds_1-200.csv
    python analyze.py --data results/grid_seeds_20001-20200.csv
    python analyze.py --data results/my_run.csv            # your own run (python run_study.py)
Writes results/analysis_<data file name>.md and prints it.

What is tested (lapse rate = share of exposures at which the robot detoured into room C):
  H1a  lapse after - before room C's door, anticipation condition          (paired within episodes)
  H1b  that difference, anticipation minus constant condition              (paired by seed)
  H2   lapse after room A, quiet minus free condition (motivational shift) (paired by seed)
  H3   lapse while the computer is busy, busy minus free condition         (paired by seed)
Holm correction over {H1a, H1b, H2, H3}. Then manipulation checks and the same effects for every variant.
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common.stats import fci, fmt, fp, h1b_diffs, holm, paired_diffs, test_diff  # noqa: E402


def effects(df, v):
    d = df[(df.variant == v) & (df.scenario == "anticipation") & (df.condition == "anticipation")]
    return {"H1a": (d.lapse_past - d.lapse_approach).dropna().to_numpy(),
            "H1b": h1b_diffs(df, v),
            "H2": paired_diffs(df, v, "quiet", "free", "lapse_after_A", "shift"),
            "H3": paired_diffs(df, v, "busy", "free", "lapse_busy", "capacity")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.path.join(HERE, "results", "grid_seeds_1-200.csv"))
    ap.add_argument("--variant", default="clarion")
    a = ap.parse_args()
    df = pd.read_csv(a.data)
    L = [f"# M1 CLARION: analysis of {os.path.basename(a.data)}\n"]
    labels = {"H1a": "lapse after - before door (anticipation)", "H1b": "anticipation effect (H1a, anticipation - constant)",
              "H2": "motivational shift (after room A, quiet - free)", "H3": "capacity (while busy, busy - free)"}
    e = effects(df, a.variant)
    res = holm([test_diff(e[k], k) for k in ("H1a", "H1b", "H2", "H3")])
    L.append(f"## Confirmatory tests, variant `{a.variant}`\n")
    L.append("| Test | What | n seeds | Mean difference [95% CI] | d_z | p | p (Holm) | Supported |")
    L.append("|---|---|---|---|---|---|---|---|")
    for r in res:
        ok = r["p_holm"] < .05 and r["mean"] > 0
        L.append(f"| {r['label']} | {labels[r['label']]} | {r['n']} | {fmt(r['mean'])} {fci(r.get('ci95'))} | "
                 f"{fmt(r.get('dz', np.nan), 2)} | {fp(r['p'])} | {fp(r['p_holm'])} | {'yes' if ok else 'no'} |")
    c = df[df.variant == a.variant]
    if "p_explicit_approach" in c:
        an = c[(c.scenario == "anticipation") & (c.condition == "anticipation")]
        mc = test_diff((an.p_explicit_approach - an.p_explicit_past).dropna().to_numpy(), "mc")
        d = paired_diffs(df, a.variant, "quiet", "free", "deficit_entering_B", "shift")
        L.append("\n## Manipulation checks (did each manipulation change the model's internal state?)\n")
        L.append(f"- Explicitness before minus after the door (anticipation): {fmt(mc['mean'])} {fci(mc.get('ci95'))}")
        if len(d):
            md = test_diff(d, "d")
            L.append(f"- Achievement deficit entering room B, quiet minus free: {fmt(md['mean'])} {fci(md.get('ci95'))}")
    L.append("\n## Condition means\n")
    cols = ["lapse_rate", "lapse_approach", "lapse_past", "lapse_busy", "p_explicit_approach", "p_explicit_past",
            "deficit_entering_B", "room_c_cleaned_pct", "steps", "planning_calls", "quiet_violations"]
    m = c.groupby(["scenario", "condition"])[[x for x in cols if x in c]].mean().round(3)
    L.append(m.to_markdown() if hasattr(m, "to_markdown") else m.to_string())
    if df.variant.nunique() > 1:
        L.append("\n## Every variant in the file (exploratory, uncorrected)\n")
        L.append("| Variant | Mean lapse | H1b [95% CI] | H2 [95% CI] | H3 [95% CI] | Steps | Planning calls |")
        L.append("|---|---|---|---|---|---|---|")
        for v in df.variant.unique():
            ev = {k: test_diff(x, k) for k, x in effects(df, v).items()}
            dv = df[df.variant == v]
            cell = lambda r: f"{fmt(r['mean'])} {fci(r.get('ci95'))}"
            L.append(f"| {v} | {fmt(dv.lapse_rate.mean())} | {cell(ev['H1b'])} | {cell(ev['H2'])} | {cell(ev['H3'])} | "
                     f"{dv.steps.mean():.0f} | {dv.planning_calls.mean():.1f} |")
    out = os.path.join(HERE, "results", "analysis_" + os.path.basename(a.data).replace(".csv", ".md"))
    open(out, "w").write("\n".join(L) + "\n")
    print("\n".join(L))
    print(f"\nwritten to {out}")


if __name__ == "__main__":
    main()
