"""
Analysis of M2 (CLARION written in Soar).

    python analyze.py                                    # results/grid_seeds_1-200.csv vs the M1 reference
    python analyze.py --data results/grid_seeds_20001-20200.csv --reference results/reference_M1_clarion_seeds_20001-20200.csv
    python analyze.py --variants results/new_variants_seeds_1-200.csv     # also the exploratory variants

Two questions:
  1. Does M2 show CLARION's three effects?  (H1b anticipation, H2 shift, H3 capacity; as in M1)
  2. Is M2 equivalent to M1?  H5: for each of the 6 conditions and 4 measures (lapse rate, room C cleaned,
     steps, planning calls), a paired equivalence test (TOST) with bounds +/- 0.3 SD of M1. Equivalence
     means: the 90% confidence interval of the difference lies entirely inside the bounds.
"""
import argparse
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common.stats import fci, fmt, fp, h1b_diffs, paired_diffs, test_diff, tost  # noqa: E402

MEASURES = ("lapse_rate", "room_c_cleaned_pct", "steps", "planning_calls")


def effects(df, v):
    return {"H1b anticipation": h1b_diffs(df, v),
            "H2 shift": paired_diffs(df, v, "quiet", "free", "lapse_after_A", "shift"),
            "H3 capacity": paired_diffs(df, v, "busy", "free", "lapse_busy", "capacity")}


def equivalence(m2, m1, v2):
    rows = []
    for (sc, c), _ in m1.groupby(["scenario", "condition"]):
        for m in MEASURES:
            a = m2[(m2.variant == v2) & (m2.scenario == sc) & (m2.condition == c)].set_index("seed")[m]
            b = m1[(m1.scenario == sc) & (m1.condition == c)].set_index("seed")[m]
            j = pd.concat([a, b], axis=1, keys=["s", "c"]).dropna()
            bound = 0.3 * float(b.std(ddof=1))
            r = tost((j.s - j.c).to_numpy(), -bound, bound, f"{sc}/{c} {m}")
            rows.append((sc, c, m, float(j.c.mean()), float(j.s.mean()), r))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.path.join(HERE, "results", "grid_seeds_1-200.csv"))
    ap.add_argument("--reference", default=os.path.join(HERE, "results", "reference_M1_clarion_seeds_1-200.csv"))
    ap.add_argument("--variants", help="a file with the exploratory variants (new_variants_seeds_1-200.csv)")
    a = ap.parse_args()
    df = pd.read_csv(a.data)
    m1 = pd.read_csv(a.reference)
    L = [f"# M2 CLARION-in-Soar: analysis of {os.path.basename(a.data)}\n", "## 1. The three effects\n",
         "| Effect | M2 mean [95% CI] | d_z | p | M1 mean [95% CI] |", "|---|---|---|---|---|"]
    e2, e1 = effects(df, "clarion_in_soar"), effects(m1.assign(variant="clarion_in_soar"), "clarion_in_soar")
    for k in e2:
        r2, r1 = test_diff(e2[k], k), test_diff(e1[k], k)
        L.append(f"| {k} | {fmt(r2['mean'])} {fci(r2['ci95'])} | {fmt(r2['dz'], 2)} | {fp(r2['p'])} | {fmt(r1['mean'])} {fci(r1['ci95'])} |")
    rows = equivalence(df, m1, "clarion_in_soar")
    n_ok = sum(r["equivalent"] for *_, r in rows)
    L += [f"\n## 2. Equivalence with M1 (H5): {n_ok} of {len(rows)} tests pass\n",
          "| Condition | Measure | M1 | M2 | 90% CI of M2 - M1 | Bounds | p (TOST) | Equivalent |",
          "|---|---|---|---|---|---|---|---|"]
    for sc, c, m, x1, x2, r in rows:
        L.append(f"| {sc}/{c} | {m} | {fmt(x1)} | {fmt(x2)} | {fci(r['ci90'])} | {fci(r['bounds'])} | {fp(r['p'])} | "
                 f"{'yes' if r['equivalent'] else 'no'} |")
    if a.variants:
        v = pd.read_csv(a.variants)
        L += ["\n## 3. Exploratory variants (not in the protocol)\n",
              "| Variant | Mean lapse | H1b [95% CI] | H2 [95% CI] | H3 [95% CI] | Steps | Planning calls | Equivalent to M1 |",
              "|---|---|---|---|---|---|---|---|"]
        for name in v.variant.unique():
            ev = {k: test_diff(x, k) for k, x in effects(v, name).items()}
            dv = v[v.variant == name]
            eq = ""
            if name == "clarion_in_soar_mlp":
                rr = equivalence(v, m1, name)
                eq = f"{sum(r['equivalent'] for *_, r in rr)} of {len(rr)}"
            cells = " | ".join(f"{fmt(e['mean'])} {fci(e.get('ci95'))}" for e in ev.values())
            L.append(f"| {name} | {fmt(dv.lapse_rate.mean())} | {cells} | {dv.steps.mean():.0f} | {dv.planning_calls.mean():.1f} | {eq} |")
    out = os.path.join(HERE, "results", "analysis_" + os.path.basename(a.data).replace(".csv", ".md"))
    open(out, "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
