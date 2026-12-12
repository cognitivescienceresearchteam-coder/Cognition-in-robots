# M2: CLARION's equations written in Soar

Self-contained package (includes pyclarion-sc 0.5.0 for the world). Full explanation: `docs/Document3_Soar_models.pdf`, Part II.

## Requirements
As M1, plus Soar: `pip install soar-sml` (Soar 9.6.5 kernel and Python bindings).

## Commands
```bash
python -m unittest discover -s tests
python run_episode.py --variant clarion_in_soar --scenario anticipation --condition anticipation --seed 5001 --trace
python analyze.py                                            # effects + equivalence with M1 (H5)
python analyze.py --variants results/new_variants_seeds_1-200.csv   # + exploratory variants
python verify.py
```

## Variants
`clarion_in_soar` (the model), `clarion_in_soar_mlp` (habit values from CLARION's network), `M2_plan_only`,
`M2_habit_only` (baselines), `M2_A1_fixed_drives`, `M2_A2_no_cost` (ablations; parameters only).

## Files
| Path | Content |
|---|---|
| `clarion_in_soar/clarion_cleaner.soar` | the model: 64 Soar productions |
| `clarion_in_soar/soar_cleaner.py` | bridge between Soar and the robot world |
| `clarion_in_soar/variants.py` | the model and its variants |
| `results/grid_seeds_1-200.csv` | confirmatory study; `reference_M1_*` = M1 on the same seeds |
| `results/new_variants_seeds_1-200.csv` | exploratory variants (run for version 2 of the documents) |
| `results/exploratory_mlp_follow_up_from_study.json` | the earlier, smaller (3-condition) check; superseded by the full run |
