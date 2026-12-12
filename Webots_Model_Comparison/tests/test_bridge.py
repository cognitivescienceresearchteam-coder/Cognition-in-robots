"""Regression tests and real SML/TCP smoke tests; no Webots installation required."""
import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bridge.protocol import Observation, PhaseTracker, ExternalWorld
from compare_results import summarize


def obs(step=0, room='D', dirt=0, done=0, battery=1, temp=0, a=0, b=0, c=0,
        phase='none', checkpoint=0, dock=0, y=-4, reward=0):
    return (f'OBS2,{step},1.5,{y},{room},{dirt},{done},{battery},{temp},0.2,{dock},'
            f'{reward},{int(a == 12)},{phase},0,{step + 1},{step * 0.5},{a},{b},{c},{checkpoint},0.1,0')


class ProtocolTests(unittest.TestCase):
    def test_reject_bad_and_nonfinite_observations(self):
        for line in ('OBS', obs(battery=1.1), obs(battery='nan'), obs(a=13), obs(done=1), obs(room='Z')):
            with self.assertRaises(ValueError, msg=line):
                Observation.parse(line)

    def test_legacy_supported(self):
        o = Observation.parse('OBS,0,1.5,-4,D,0,0,1,0,1,1,0,0,none,0')
        self.assertIsNone(o.sim_time)

    def test_phases_follow_actual_world(self):
        tracker = PhaseTracker()
        self.assertEqual(tracker.phase(Observation.parse(obs())), 'cleaning room A')
        self.assertEqual(tracker.phase(Observation.parse(obs(a=12, phase='pre', y=-1.7))), "approaching room C's door")
        self.assertEqual(tracker.phase(Observation.parse(obs(a=12, phase='door', y=0))), "approaching room C's door")
        self.assertEqual(tracker.phase(Observation.parse(obs(a=12, room='C', y=0))), 'inside room C (detour)')
        self.assertEqual(tracker.phase(Observation.parse(obs(a=12, y=0))), "past room C's door")
        self.assertEqual(tracker.phase(Observation.parse(obs(a=12, room='B', y=3))), 'cleaning room B')
        self.assertEqual(tracker.phase(Observation.parse(obs(a=12, b=12, done=1))), 'returning to the dock')

    def test_external_world_reward_and_capacity(self):
        world = ExternalWorld()
        world.observe(Observation.parse(obs(a=12, reward=1.95)))
        self.assertFalse(world.cells('A'))
        self.assertTrue(world.cells('B'))
        world.observe(Observation.parse(obs(a=12, b=12, done=1, reward=2.55)))
        self.assertFalse(world.cells('B'))
        self.assertAlmostEqual(sum(world.cleaned.values()), 4.5)
        world.charge_plan()
        self.assertEqual(world.planning_calls, 1)


class NetworkTests(unittest.TestCase):
    def talk(self, port, line):
        with socket.create_connection(('127.0.0.1', port), timeout=10) as connection:
            connection.sendall((line + '\n').encode())
            return connection.makefile('r').readline().strip()

    def test_all_models_over_real_tcp(self):
        variants = {'m1': 'clarion_plan_only', 'm2': 'M2_plan_only', 'm3': 'native_always_deliberate'}
        for model, variant in variants.items():
            with self.subTest(model=model), tempfile.TemporaryDirectory() as td:
                if model != 'm1' and importlib.util.find_spec('soar_sml') is None:
                    self.skipTest('Install soar-sml for M2/M3 integration tests')
                out = Path(td) / 'run'
                with socket.socket() as s:
                    s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]
                with (Path(td) / 'server.log').open('w+') as log:
                    process = subprocess.Popen([sys.executable, str(ROOT / 'run_webots.py'), '--model', model,
                        '--variant', variant, '--out', str(out), '--port', str(port)], stdout=log, stderr=log)
                    try:
                        deadline = time.monotonic() + 60
                        while not (out / 'ready.json').exists() and process.poll() is None and time.monotonic() < deadline:
                            time.sleep(0.05)
                        if not (out / 'ready.json').exists():
                            log.seek(0); self.fail(log.read())
                        self.assertEqual(self.talk(port, 'HELLO,2'), 'READY,2,constant,0')
                        observations = [obs(dock=1), obs(step=3, room='A', dirt=1),
                            obs(step=6, a=12, temp=.92, phase='pre', checkpoint=1, y=-1.7),
                            obs(step=9, a=12, temp=.92, phase='door', checkpoint=2, y=0),
                            obs(step=12, room='B', dirt=1, a=12, checkpoint=2, y=3),
                            obs(step=15, room='B', a=12, b=12, done=1, checkpoint=2, y=3)]
                        for line, expected in zip(observations, ['next_room', 'clean_full', 'next_room', 'next_room', 'clean_full', 'dock']):
                            reply = self.talk(port, line).split(',')
                            self.assertEqual(reply[0], 'DEC2', reply)
                            self.assertEqual(reply[1], expected, reply)
                            self.assertGreaterEqual(float(reply[8]), 0)
                        terminal = obs(step=18, a=12, b=12, done=1, dock=1, checkpoint=2)
                        self.assertEqual(self.talk(port, 'END2,completed,' + terminal.split(',', 1)[1]), 'ACK,END2')
                        self.assertEqual(process.wait(timeout=10), 0)
                        summary = json.loads((out / 'summary.json').read_text())
                        self.assertTrue(summary['finished'])
                        self.assertEqual(summary['assigned_cleaned_pct'], 100)
                        self.assertEqual(summary['n_exposed'], 2)
                        self.assertEqual(summary['lapse_rate'], 0)
                        self.assertEqual(summary['steps'], 18)  # terminal, not last decision's 15
                        self.assertEqual(summary['sim_seconds'], 18)
                    finally:
                        if process.poll() is None:
                            process.terminate(); process.wait(timeout=10)


class SummaryTests(unittest.TestCase):
    def test_missing_exposure_and_aborted_runs_not_zero_filled(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base = dict(schema=2, environment_hash='same', planning_cost=.001, scenario='anticipation',
                        condition='constant', seed=1, terminal_received=True, status='completed', finished=True)
            for name, row in [('a', dict(base, model='m1', variant='clarion', n_exposed=0, lapse_rate=None)),
                              ('b', dict(base, model='m2', variant='clarion_in_soar', n_exposed=1, lapse_rate=1)),
                              ('c', dict(base, model='m1', variant='clarion', seed=2, terminal_received=False,
                                         status='interrupted', n_exposed=2, lapse_rate=0, finished=None))]:
                d = root / name; d.mkdir(); (d / 'summary.json').write_text(json.dumps(row))
            _, groups, pairs = summarize(root, root / 'tables')
            m1 = next(g for g in groups if g['model'] == 'm1')
            self.assertIsNone(m1['lapse_rate_mean'])
            self.assertEqual(m1['runs_aborted'], 1)
            self.assertEqual(m1['finished_n'], 1)
            lapse_pair = next(p for p in pairs if p['metric'] == 'lapse_rate')
            self.assertEqual(lapse_pair['n_matched'], 0)


if __name__ == '__main__':
    unittest.main()
