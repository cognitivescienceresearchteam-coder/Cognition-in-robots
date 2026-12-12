# Run a matched experiment

The first goal is to obtain three usable summaries for one scenario, condition and seed. This checks your installation and logging before you spend time on a larger study.

## 1. Run one model at a time

Complete the [M1 trial](../README.md#watch-your-first-trial) first. Keep the world open and pause it after the server exits. In the same activated terminal start M2.

```bash
python run_webots.py --model m2 --scenario anticipation --condition constant --seed 5001 --out results_webots/pilot/m2
```

Wait for `READY model=m2`. Reset the simulation, press Run, and wait for the server to save its summary. Pause Webots. Now start M3.

```bash
python run_webots.py --model m3 --scenario anticipation --condition constant --seed 5001 --out results_webots/pilot/m3
```

Wait for `READY model=m3`, reset and run again. A fresh process resets the agent, random state and learned chunks. Only one server can listen on the port. If you reset mid-trial, restart the server with a fresh output path too.

Watch for movement from D toward A at y = −3. After A, the controller provides checkpoints near C at y = 0. Look in `decisions.csv` for `exposure_phase` values `pre` and `door` and inspect `option`. The model can detour, dock early or continue toward B at y = +3. Check that movement matches the selected action. If navigation stalls, inspect the last waypoint and robot pose before running a batch.

## 2. Compare the pilot

```bash
python compare_results.py --input results_webots/pilot --out comparison_tables/pilot
```

Expect three runs if each trial wrote its summary. Open the tables in this order.

1. **runs.csv** — Check `usable`, `status`, `terminal_received` and `finished`. A stall with terminal telemetry counts as a valid task outcome. Missing final telemetry or a bridge error requires investigation.
2. **groups.csv** — Compare `runs_usable`, `finished_mean`, `assigned_cleaned_pct_mean`, `lapse_rate_mean` and `path_m_mean`. A missing lapse rate means there were no eligible exposures. A zero means there was exposure and no detour choice. One run cannot estimate sample standard deviation.
3. **paired.csv** — Filter by metric and read `left_model`, `right_model`, `n_matched` and `mean_left_minus_right`. For example, a path difference of +2 means the left model traveled two meters farther on average over matched seeds. These are descriptive comparisons.

The tool pairs runs by environment hash, planning cost, scenario, condition and seed. Use identical code and settings across models. For repeat pilots use a new parent such as `results_webots/pilot2` and analyze that folder alone. The aggregator rejects duplicate usable trials for a model and variant within a matched seed. Preserve earlier trials separately.

## 3. Change one factor

| Scenario | Standard conditions | What changes |
| --- | --- | --- |
| `anticipation` | `anticipation`, `constant` | M1/M2 achievement stimulus varies or stays fixed. M3 lacks this drive mechanism. |
| `shift` | `quiet`, `free` | Quiet cleaning requirement in A and phase-one motivational settings |
| `capacity` | `busy`, `free` | M1/M2 explicitness or M3 decision-cycle budgets between finishing A and finishing B |

For a capacity trial use the following command, then repeat the same Webots reset and run sequence.

```bash
python run_webots.py --model m3 --variant native_soar --scenario capacity --condition busy --seed 5001
```

Repeat with `--condition free`. Omitting `--out` creates timestamped folders in `results_webots/`. To isolate chunking, repeat both settings with `--variant N1_no_chunking`. Keep the planning charge at its default 0.001 across the comparison. The world seed stays fixed at 5001. The trial seed controls model randomness.

See the case-sensitive variant dictionaries for [M1](../M1_clarion/m1_clarion/variants.py), [M2](../M2_clarion_in_soar/clarion_in_soar/variants.py) and [M3](../M3_native_soar/native_soar/variants.py). Optional anticipation conditions `before` and `after` change early visibility of C and are excluded from the standard six conditions.

## 4. Automate repeated trials on Linux

Close manual Webots instances and stop any remaining server. Keep a graphical desktop available. With the controller already rebuilt, first watch three automatic runs.

```bash
python run_comparison.py --no-build --show --seeds 1 --seed-start 5001 --scenario anticipation --condition constant
```

Check the printed batch folder under `results_webots/`. Inspect `schedule.json`, `webots_version.txt`, each server and Webots log, `batch_failures.json` and the `comparison/` tables. An empty failure list means no launcher errors. Check task completion separately.

For 54 trials (three models × six conditions × three seeds), run the following command.

```bash
python run_comparison.py --no-build --all-conditions --seeds 3 --seed-start 5001
```

Each trial gets fresh processes. Model order is shuffled deterministically per seed. Omit `--no-build` to call Make and supply `--webots-home /usr/local/webots` if needed. Use `--webots /path/to/webots` if the executable is outside PATH. The default timeout is 900 seconds per run. Increase with `--timeout 1800` if needed. Infrastructure errors stop the batch. Review partial results before starting a fresh campaign.

[Full measurement definitions and limitations](METHODS_AND_METRICS.md)
