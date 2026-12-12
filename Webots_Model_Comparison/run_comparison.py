#!/usr/bin/env python3
"""Run paired trials sequentially in fresh Webots and model processes (Linux)."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import random
import shutil
import signal
import subprocess
import sys
import time

from bridge.protocol import CONDITIONS
from compare_results import summarize

ROOT = Path(__file__).resolve().parent


def stop(process):
    if process is None or process.poll() is not None:
        return
    os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=10)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--models', nargs='+', choices=('m1', 'm2', 'm3'), default=['m1', 'm2', 'm3'])
    ap.add_argument('--seeds', type=int, default=3, help='Number of sequential seeds')
    ap.add_argument('--seed-start', type=int, default=5001)
    ap.add_argument('--scenario', choices=CONDITIONS, default='anticipation')
    ap.add_argument('--condition', default='constant')
    ap.add_argument('--all-conditions', action='store_true', help='The six standard model conditions')
    ap.add_argument('--webots', default=shutil.which('webots'), help='Path to Webots executable')
    ap.add_argument('--webots-home', type=Path, help='Webots install root, for compiling the C controller')
    ap.add_argument('--no-build', action='store_true', help='Use controller already rebuilt in Webots')
    ap.add_argument('--show', action='store_true', help='Keep 3D rendering visible')
    ap.add_argument('--port', type=int, default=5000)
    ap.add_argument('--timeout', type=float, default=900, help='Wall seconds per run, including Webots startup')
    ap.add_argument('--out', type=Path)
    args = ap.parse_args()
    if os.name != 'posix':
        ap.error('This batch launcher supports Linux/POSIX; use run_webots.py manually elsewhere')
    if not args.webots:
        ap.error('Webots not found; install Webots or supply --webots /path/to/webots')
    if args.seeds < 1 or args.seed_start < 0 or args.timeout <= 0 or len(set(args.models)) != len(args.models):
        ap.error('Use positive run count/timeout, nonnegative starting seed and distinct models')
    if args.condition not in CONDITIONS[args.scenario] and not args.all_conditions:
        ap.error(f'{args.scenario} conditions: {CONDITIONS[args.scenario]}')
    webots = Path(args.webots).resolve()
    controller = ROOT / 'webots/controllers/pioneer_bridge'
    env = dict(os.environ, WEBOTS_BRIDGE_PORT=str(args.port))
    if not args.no_build:
        home = args.webots_home or (Path(env['WEBOTS_HOME']) if 'WEBOTS_HOME' in env else webots.parent)
        if not (home / 'resources/Makefile.include').exists():
            ap.error('Supply --webots-home (e.g. /usr/local/webots), or rebuild in Webots and use --no-build')
        env['WEBOTS_HOME'] = str(home.resolve())
        subprocess.run(['make'], cwd=controller, env=env, check=True)
    if not (controller / 'pioneer_bridge').is_file():
        ap.error('Controller binary missing; rebuild the supplied C source first')
    out = args.out or ROOT / 'results_webots' / ('batch_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    conditions = [('anticipation', 'anticipation'), ('anticipation', 'constant'), ('shift', 'quiet'),
                  ('shift', 'free'), ('capacity', 'busy'), ('capacity', 'free')] if args.all_conditions else [(args.scenario, args.condition)]
    schedule = []
    for scenario, condition in conditions:
        for seed in range(args.seed_start, args.seed_start + args.seeds):
            order = list(args.models)
            random.Random(seed).shuffle(order)
            schedule += [{'model': m, 'scenario': scenario, 'condition': condition, 'seed': seed} for m in order]
    (out / 'schedule.json').write_text(json.dumps(schedule, indent=2) + '\n')
    version = subprocess.run([str(webots), '--version'], text=True, capture_output=True, timeout=30)
    (out / 'webots_version.txt').write_text(version.stdout + version.stderr)
    failures = []
    try:
        for trial in schedule:
            name = '{model}_{scenario}_{condition}_s{seed}'.format(**trial)
            run_dir = out / name
            print(f'Running {name}', flush=True)
            model_process = webots_process = None
            with (out / (name + '.server.log')).open('w') as server_log, (out / (name + '.webots.log')).open('w') as webots_log:
                try:
                    command = [sys.executable, str(ROOT / 'run_webots.py'), '--out', str(run_dir), '--port', str(args.port)]
                    for k, v in trial.items():
                        command += ['--' + k, str(v)]
                    model_process = subprocess.Popen(command, cwd=ROOT, stdout=server_log, stderr=subprocess.STDOUT, start_new_session=True, env=env)
                    started = time.monotonic()
                    while not (run_dir / 'ready.json').exists():
                        if model_process.poll() is not None:
                            raise RuntimeError('Model startup failed; inspect server.log')
                        if time.monotonic() - started > 120:
                            raise RuntimeError('Model startup timed out')
                        time.sleep(0.1)
                    command = [str(webots), '--batch', '--mode=fast', '--stdout', '--stderr']
                    if not args.show:
                        command += ['--no-rendering', '--minimize']
                    command.append(str(ROOT / 'webots/worlds/WORLD1.wbt'))
                    webots_process = subprocess.Popen(command, cwd=ROOT, stdout=webots_log, stderr=subprocess.STDOUT, start_new_session=True, env=env)
                    deadline = time.monotonic() + args.timeout
                    while not (run_dir / 'summary.json').exists():
                        if webots_process.poll() is not None:
                            raise RuntimeError('Webots exited before final telemetry; inspect webots.log')
                        if model_process.poll() is not None:
                            raise RuntimeError('Model exited before final telemetry; inspect server.log')
                        if time.monotonic() > deadline:
                            raise RuntimeError('Wall timeout; run is incomplete, not a completed trial')
                        time.sleep(0.2)
                    model_process.wait(timeout=15)  # allow ACK and flush before closing Webots
                    summary = json.loads((run_dir / 'summary.json').read_text())
                    print(f"  status={summary['status']} finished={summary['finished']} lapse={summary['lapse_rate']}", flush=True)
                    if summary['status'] == 'bridge_error':
                        raise RuntimeError(summary.get('error') or 'Bridge error')
                except Exception as exc:
                    failures.append({**trial, 'error': str(exc)})
                    print(f'  FAILED: {exc}', file=sys.stderr, flush=True)
                    # Stop the batch on infrastructure failure; do not burn the entire schedule.
                    break
                finally:
                    stop(webots_process)
                    stop(model_process)
    finally:
        (out / 'batch_failures.json').write_text(json.dumps(failures, indent=2) + '\n')
        if any(out.rglob('summary.json')):
            summarize(out, out / 'comparison')
        print(f'Output: {out}', flush=True)
    return bool(failures)


if __name__ == '__main__':
    raise SystemExit(main())
