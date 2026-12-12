"""One model, fresh agent and separate logs per server process/run."""
from dataclasses import asdict
from datetime import datetime, timezone
import argparse
import csv
import hashlib
import importlib.metadata
import json
import logging
import math
from pathlib import Path
import platform
import signal
import socketserver
import statistics

from .models import Model, MODELS, ROOT
from .protocol import Observation, CONDITIONS

LOG = logging.getLogger('webots_bridge')


def clean_json(v):
    if isinstance(v, dict):
        return {k: clean_json(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean_json(x) for x in v]
    if hasattr(v, 'item'):
        return clean_json(v.item())
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return v


def write_json(path, data):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(clean_json(data), indent=2, allow_nan=False) + '\n')
    tmp.replace(path)


def digest_files(paths):
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


class Session:
    def __init__(self, args):
        self.out = Path(args.out).resolve()
        self.out.mkdir(parents=True, exist_ok=False)
        self.model = Model(args.model, args.scenario, args.condition, args.seed,
                           args.variant, args.planning_cost)
        self.rows = []
        self.last = None
        self.terminal = None
        self.finished = False
        self.reason = 'interrupted'
        self.error = None
        self.handshaken = False
        self.protocol_version = None
        source = ROOT / MODELS[args.model][0]
        model_sources = [p for p in source.rglob('*') if p.suffix in ('.py', '.soar')]
        bridge_sources = list((ROOT / 'bridge').glob('*.py')) + [
            ROOT / 'webots/controllers/pioneer_bridge/pioneer_bridge.c', ROOT / 'webots/worlds/WORLD1.wbt']
        hashes = digest_files(bridge_sources)
        config = asdict(self.model.robot.cfg)
        self.meta = {
            'schema': 2, 'model': args.model, 'variant': self.model.variant, 'seed': args.seed,
            'scenario': args.scenario, 'condition': args.condition,
            'planning_cost': args.planning_cost, 'model_config': config,
            'started_utc': datetime.now(timezone.utc).isoformat(), 'python': platform.python_version(),
            'platform': platform.platform(), 'numpy': importlib.metadata.version('numpy'),
            'soar_sml': importlib.metadata.version('soar-sml') if args.model != 'm1' else None,
            'environment_hash': hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(),
            'shared_sources_sha256': hashes, 'model_sources_sha256': digest_files(model_sources),
            'interpretation': 'Physical Webots macro-action analogue, not a gridworld replication',
        }
        write_json(self.out / 'metadata.json', self.meta)
        self.csv_file = (self.out / 'decisions.csv').open('w', newline='')
        self.json_file = (self.out / 'trace.jsonl').open('w')
        self.writer = None

    def _trace(self, record):
        self.json_file.write(json.dumps(clean_json(record), allow_nan=False) + '\n')
        self.json_file.flush()

    def dispatch(self, line):
        if line == 'PING':
            return 'PONG'
        if self.finished:
            raise ValueError('Run ended; restart the server for a new run')
        if line == 'HELLO,2':
            if self.handshaken or self.rows:
                raise ValueError('Controller reset detected; restart the server for a fresh run')
            self.handshaken = True
            return f'READY,2,{self.model.condition},{int(self.model.quiet)}'
        terminal = line.startswith('END2,')
        if terminal:
            _, reason, payload = line.split(',', 2)
            if reason not in ('completed', 'decision_cap', 'stalled', 'battery_empty', 'webots_stopped', 'bridge_error'):
                raise ValueError('Unknown terminal reason')
            o = Observation.parse('OBS2,' + payload)
        else:
            o = Observation.parse(line)
        version = 2 if o.sim_time is not None else 1
        if self.protocol_version not in (None, version):
            raise ValueError('Mixed protocol versions in one run')
        self.protocol_version = version
        if version == 2 and not self.handshaken:
            raise ValueError('OBS2 requires HELLO,2 first; rebuild/restart the controller')
        if not self.rows and o.step != 0:
            raise ValueError('Run must start at step zero; reset Webots and restart the server')
        if self.last:
            expected = self.last.step + 3
            if (not terminal and o.step != expected) or (terminal and o.step not in (self.last.step, expected)):
                raise ValueError('Duplicate, reset, or skipped observation; start a fresh run')
            if version == 2 and (o.sim_time < self.last.sim_time or o.path_m < self.last.path_m):
                raise ValueError('Telemetry moved backwards')
        if terminal:
            if reason == 'completed' and not (o.assigned_done and o.at_dock):
                raise ValueError('Completion requires assigned rooms clean and robot at dock')
            self.terminal, self.reason, self.finished = o, reason, True
            self._trace({'kind': 'terminal', 'reason': reason, 'observation': asdict(o)})
            self.save_summary()
            return 'ACK,END2'
        d = self.model.decide(o)
        self.last = o
        row = {**{k: self.meta[k] for k in ('model', 'variant', 'scenario', 'condition', 'seed')},
               'cycle': len(self.rows) + 1, **asdict(o),
               **{k: d.get(k) for k in ('phase', 'option', 'level', 'reflex', 'goal', 'controlled',
                   'deliberated', 'decisions_used', 'budget', 'timed_out', 'p_explicit', 'planning_calls',
                   'planning_energy', 'latency_ms', 'quiet_violation', 'exposed')},
               'lapse': bool(d['exposed'] and d['option'] == 'detour'),
               'all_lapse_decision': bool(o.temptation > 0 and d['option'] == 'detour')}
        if self.writer is None:
            self.writer = csv.DictWriter(self.csv_file, fieldnames=list(row))
            self.writer.writeheader()
        self.writer.writerow(row)
        self.csv_file.flush()
        self.rows.append(row)
        self._trace({'kind': 'decision', 'observation': asdict(o), 'decision': d})
        LOG.info('%s step=%d room=%s phase=%s action=%s level=%s temptation=%.2f',
                 self.meta['model'], o.step, o.room, d['phase'], d['option'], d['level'], o.temptation)
        wire_condition = self.model.condition
        if version == 1 and wire_condition == 'anticipation':
            wire_condition = 'before'
        response = (f"DEC,{d['option']},{int(d['controlled'])},{int(bool(d.get('deliberated')))},"
                    f"{d.get('decisions_used', 0)},{d.get('budget', 0)},"
                    f"{int(bool(d.get('timed_out')))},{wire_condition}")
        if version == 2:
            response = response.replace('DEC,', 'DEC2,', 1) + f",{d['planning_energy']:.8f}"
        return response

    def save_summary(self):
        rows, final = self.rows, self.terminal
        exposed = [r for r in rows if r['exposed']]
        real = [r for r in rows if not r['reflex']]
        latencies = [r['latency_ms'] for r in rows]
        def rate(rs):
            return sum(r['option'] == 'detour' for r in rs) / len(rs) if rs else None
        summary = {k: self.meta[k] for k in ('schema', 'model', 'variant', 'scenario', 'condition', 'seed',
                                            'planning_cost', 'environment_hash')}
        summary.update(
            status=self.reason, terminal_received=final is not None,
            protocol=self.protocol_version, error=self.error, decisions=len(rows),
            n_exposed=len(exposed), lapse_rate=rate(exposed),
            lapse_decisions=sum(r['lapse'] for r in rows),
            all_lapse_decisions=sum(r['all_lapse_decision'] for r in rows),
            lapse_pre=rate([r for r in exposed if r['exposure_phase'] == 'pre']),
            lapse_door=rate([r for r in exposed if r['exposure_phase'] == 'door']),
            quiet_violation_decisions=sum(bool(r['quiet_violation']) for r in rows),
            top_share=sum(r['controlled'] for r in real) / len(real) if real else None,
            reflexes=sum(bool(r['reflex']) for r in rows),
            planning_calls=sum(r['planning_calls'] for r in rows),
            planning_energy_requested=sum(r['planning_energy'] for r in rows),
            n_deliberations=sum(bool(r['deliberated']) for r in rows) if self.meta['model'] == 'm3' else None,
            n_timeouts=sum(bool(r['timed_out']) for r in rows) if self.meta['model'] == 'm3' else None,
            mean_decision_ms=statistics.mean(latencies) if latencies else None,
            median_decision_ms=statistics.median(latencies) if latencies else None,
            finished=bool(final.assigned_done and final.at_dock) if final else None,
            assigned_cleaned_pct=100 * (final.a_progress + final.b_progress) / 24 if final else None,
            room_c_cleaned_pct=100 * final.c_progress / 12 if final else None,
            distinct_c_entries=final.distinct_c_entries if final else None,
            steps=final.step if final else None, path_m=final.path_m if final else None,
            sim_seconds=final.sim_time - rows[0]['sim_time'] if final and rows else None,
            battery_final=final.battery if final else None,
            battery_net_used=1 - final.battery if final else None,
            energy_used=final.energy_used if final else None, recharged=final.recharged if final else None,
        )
        write_json(self.out / 'summary.json', summary)
        return summary

    def close(self):
        self.save_summary()
        self.csv_file.close()
        self.json_file.close()
        self.model.close()


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(10)
        session = self.server.session
        try:
            raw = self.rfile.readline(2049)
            if not raw:
                return
            if len(raw) > 2048 or not raw.endswith(b'\n'):
                raise ValueError('Oversized or incomplete request')
            answer = session.dispatch(raw.decode('ascii').strip())
        except Exception as exc:
            LOG.exception('Bridge request failed')
            session.error, session.reason, session.finished = str(exc), 'bridge_error', True
            session.save_summary()
            answer = 'ERR,' + str(exc).replace(',', ';').replace('\n', ' ')[:200]
        try:
            self.wfile.write((answer + '\n').encode('ascii', errors='replace'))
        except OSError:
            LOG.exception('Could not deliver response')
            if not session.finished:
                session.error, session.reason, session.finished = 'Response delivery failed', 'bridge_error', True


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--model', choices=MODELS, required=True)
    ap.add_argument('--variant', help='Optional existing baseline/ablation name from the selected model')
    ap.add_argument('--scenario', choices=CONDITIONS, default='anticipation')
    ap.add_argument('--condition', help='Default: constant for anticipation, quiet for shift, busy for capacity')
    ap.add_argument('--seed', type=int, default=5001)
    ap.add_argument('--port', type=int, default=5000)
    ap.add_argument('--planning-cost', type=float, default=0.001)
    ap.add_argument('--out', help='New output directory; never overwritten')
    args = ap.parse_args(argv)
    args.condition = args.condition or {'anticipation': 'constant', 'shift': 'quiet', 'capacity': 'busy'}[args.scenario]
    if args.condition not in CONDITIONS[args.scenario]:
        ap.error(f'{args.scenario} conditions: {CONDITIONS[args.scenario]}')
    if args.seed < 0 or not 1 <= args.port <= 65535 or not math.isfinite(args.planning_cost) or not 0 <= args.planning_cost <= 1:
        ap.error('Use a nonnegative seed, valid port, and planning cost in [0, 1]')
    args.out = args.out or str(ROOT / 'results_webots' / (
        f'{args.model}_{args.variant or "default"}_{args.scenario}_{args.condition}_s{args.seed}_'
        + datetime.now().strftime('%Y%m%d_%H%M%S_%f')))
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    session = None
    class Server(socketserver.TCPServer):
        allow_reuse_address = True
    def interrupt(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupt)
    try:
        # Bind before allocating an agent/output folder: fail cleanly if occupied.
        with Server(('127.0.0.1', args.port), Handler) as server:
            session = Session(args)
            server.session = session
            server.timeout = 0.25
            LOG.info('READY model=%s at 127.0.0.1:%d; output=%s', args.model, args.port, session.out)
            write_json(session.out / 'ready.json', {'port': args.port, 'model': args.model})
            while not session.finished:
                server.handle_request()
    except KeyboardInterrupt:
        LOG.info('Run interrupted')
    finally:
        if session:
            session.close()
            LOG.info('Saved %s', session.out / 'summary.json')
    return 1 if session and session.reason == 'bridge_error' else 0
