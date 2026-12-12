# M1: the CLARION self-control cleaning robot

Self-contained package (includes pyclarion-sc 0.5.0). Full explanation: `docs/Document2_M1_CLARION.pdf`.

## Requirements
Python 3.10+ with numpy, scipy, pandas, matplotlib (and tabulate for the markdown tables).

## Commands
```bash
python -m unittest discover -s tests          # 5 tests
python run_episode.py --list                  # variants and conditions
python run_episode.py --variant clarion --scenario anticipation --condition anticipation --seed 5001 --trace
python run_study.py --seeds 20 --out results/quick.csv
python analyze.py --data results/quick.csv    # or just: python analyze.py  (stored confirmatory study)
python run_sweep.py --summarize results/sweep_cost_temperature_seeds_1-100.csv
python verify.py                              # re-runs stored episodes; all must be identical
```

## Variants
`clarion` (full model), `clarion_plan_only`, `clarion_habit_only` (baselines), `A1_fixed_drives`, `A2_no_cost`,
`A3_fixed_p25`, `A3_fixed_p50`, `A3_fixed_p75`, `A4_random_explicitness`, `A5_no_goal_persistence` (ablations).
Defined in `m1_clarion/variants.py`.

## Files
| Path | Content |
|---|---|
| `run_episode.py`, `run_study.py`, `analyze.py`, `run_sweep.py`, `verify.py` | the scripts above |
| `m1_clarion/variants.py` | the model and its variants |
| `common/` | measures, statistics, parallel runner (shared by all packages) |
| `pyclarion_sc/` | CLARION (unchanged copy); `core/` = subsystems, `robot/` = world and controller |
| `results/` | stored results: confirmatory seeds 1-200, replication 20001-20200, Webots 30001-30100 and their grid twins, sweep |
| `tests/` | quick tests on development seed 5001 |

Seeds: 1-200 confirmatory, 20001-20200 replication, 30001-30100 Webots, 5001+ development.
