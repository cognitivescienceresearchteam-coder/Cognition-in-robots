#!/usr/bin/env python3
"""Summarize new Webots runs, with matched-seed differences and missing-data counts."""
import argparse
from collections import defaultdict
import csv
import itertools
import json
from pathlib import Path
import statistics

METRICS = ('finished', 'assigned_cleaned_pct', 'room_c_cleaned_pct', 'lapse_rate',
           'lapse_pre', 'lapse_door', 'distinct_c_entries', 'quiet_violation_decisions',
           'sim_seconds', 'path_m', 'energy_used', 'battery_net_used', 'planning_calls',
           'decisions', 'mean_decision_ms', 'top_share')
COHORT = ('environment_hash', 'planning_cost', 'scenario', 'condition')
VALID_ENDS = {'completed', 'decision_cap', 'stalled', 'battery_empty'}


def write_csv(path, rows):
    if not rows:
        path.write_text('')
        return
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        writer.writerows(rows)


def summarize(root, out):
    runs = []
    for path in sorted(root.rglob('summary.json')):
        row = json.loads(path.read_text())
        if row.get('schema') != 2:
            continue
        row['run_directory'] = str(path.parent)
        row['usable'] = bool(row.get('terminal_received') and row.get('status') in VALID_ENDS)
        runs.append(row)
    if not runs:
        raise ValueError(f'No new Webots summary.json files under {root}')
    groups, cohorts = defaultdict(list), defaultdict(lambda: defaultdict(dict))
    for row in runs:
        cohort = tuple(row[k] for k in COHORT)
        key = cohort + (row['model'], row['variant'])
        groups[key].append(row)
        if row['usable']:
            seed_map = cohorts[cohort][(row['model'], row['variant'])]
            if row['seed'] in seed_map:
                raise ValueError(f'Duplicate usable seed {row["seed"]} for {key}; select one run per seed in a separate input folder')
            seed_map[row['seed']] = row
    aggregate = []
    for key, rows in sorted(groups.items()):
        group = dict(zip(COHORT + ('model', 'variant'), key))
        group.update(runs_found=len(rows), runs_usable=sum(r['usable'] for r in rows),
                     runs_aborted=sum(not r['usable'] for r in rows),
                     usable_runs_without_exposure=sum(r['usable'] and r['n_exposed'] == 0 for r in rows))
        for metric in METRICS:
            values = [float(r[metric]) for r in rows if r['usable'] and r.get(metric) is not None]
            group[metric + '_n'] = len(values)
            group[metric + '_mean'] = statistics.mean(values) if values else None
            group[metric + '_sd'] = statistics.stdev(values) if len(values) > 1 else None
        aggregate.append(group)
    paired = []
    for cohort, models in sorted(cohorts.items()):
        for left, right in itertools.combinations(sorted(models), 2):
            shared = models[left].keys() & models[right].keys()
            for metric in METRICS:
                ds = [float(models[left][seed][metric]) - float(models[right][seed][metric])
                      for seed in sorted(shared)
                      if models[left][seed].get(metric) is not None and models[right][seed].get(metric) is not None]
                paired.append({**dict(zip(COHORT, cohort)), 'left_model': left[0], 'left_variant': left[1],
                               'right_model': right[0], 'right_variant': right[1], 'metric': metric,
                               'n_matched': len(ds), 'n_shared_runs': len(shared),
                               'mean_left_minus_right': statistics.mean(ds) if ds else None,
                               'sd_difference': statistics.stdev(ds) if len(ds) > 1 else None})
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / 'runs.csv', runs)
    write_csv(out / 'groups.csv', aggregate)
    write_csv(out / 'paired.csv', paired)
    return runs, aggregate, paired


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--input', type=Path, default=Path('results_webots'))
    ap.add_argument('--out', type=Path, default=Path('comparison_tables'))
    args = ap.parse_args()
    runs, groups, _ = summarize(args.input, args.out)
    print(f'Read {len(runs)} runs; saved runs.csv, groups.csv, paired.csv to {args.out}')
    for g in groups:
        print(f"{g['model']} / {g['variant']} {g['scenario']}/{g['condition']}: "
              f"usable={g['runs_usable']} aborted={g['runs_aborted']} "
              f"finished={g['finished_mean']} lapse={g['lapse_rate_mean']}")
    print('Lapse means use per-run rates; no exposure stays missing. Paired differences are descriptive, not significance tests.')


if __name__ == '__main__':
    main()
