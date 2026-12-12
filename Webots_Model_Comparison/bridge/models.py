"""Load exactly one package per process, avoiding the duplicate common imports."""
from pathlib import Path
import importlib
import sys
import time

from .protocol import ExternalWorld, PhaseTracker, OPTIONS, CONDITIONS

ROOT = Path(__file__).resolve().parents[1]
MODELS = {
    'm1': ('M1_clarion', 'm1_clarion.variants', 'clarion'),
    'm2': ('M2_clarion_in_soar', 'clarion_in_soar.variants', 'clarion_in_soar'),
    'm3': ('M3_native_soar', 'native_soar.variants', 'native_soar'),
}
_loaded = None


class Model:
    def __init__(self, model, scenario, condition, seed, variant=None, planning_cost=0.001):
        global _loaded
        if condition not in CONDITIONS[scenario]:
            raise ValueError(f'{scenario} accepts {CONDITIONS[scenario]}')
        if _loaded not in (None, model):
            raise RuntimeError('Start a separate process for each model (bundled module names overlap)')
        directory, module, default_variant = MODELS[model]
        sys.path.insert(0, str(ROOT / directory))
        _loaded = model
        variants = importlib.import_module(module)
        self.variant = variant or default_variant
        if self.variant not in variants.VARIANTS:
            raise ValueError(f'Unknown {model} variant; choose from {list(variants.VARIANTS)}')
        if model == 'm3' and not (ROOT / directory / 'native_soar/habit_rl.soar').is_file():
            raise FileNotFoundError('M3 requires the supplied trained habit_rl.soar')
        config_condition = 'anticipation' if condition in ('before', 'after') else condition
        self.robot = variants.build(self.variant, scenario, config_condition, seed)
        self.world = ExternalWorld()
        self.robot.world = self.world
        self.tracker = PhaseTracker()
        self.model, self.scenario, self.condition = model, scenario, condition
        self.planning_cost = planning_cost
        self.quiet = self.robot.cfg.world.quiet_zone == 'A'
        # Instrument only; preserve Soar's loop and chosen command.
        self.soar_cycles = 0
        if model == 'm2':
            original_read = self.robot._read_command
            def counted_read():
                self.soar_cycles += 1
                return original_read()
            self.robot._read_command = counted_read

    def decide(self, o):
        phase = self.tracker.phase(o)
        p = {'room': 'corridor' if o.room == 'D' else o.room,
             'in_assigned_with_dirt': bool(o.assigned_dirt),
             'quiet_zone': self.quiet and o.room == 'A',
             'assigned_done': bool(o.assigned_done), 'battery': o.battery,
             'temptation': o.temptation, 'temptation_distance': o.temptation_distance,
             'at_dock': bool(o.at_dock)}
        self.world.observe(o)
        plans_before = self.world.planning_calls
        self.soar_cycles = 0
        start = time.perf_counter()
        d = self.robot.decide(p, phase)
        latency_ms = (time.perf_counter() - start) * 1000
        if d.get('option') not in OPTIONS:
            raise RuntimeError(f'Unknown model action: {d}')
        plans = self.world.planning_calls - plans_before
        d.update(phase=phase, planning_calls=plans, planning_energy=plans * self.planning_cost,
                 controlled=d.get('level') == 'top',
                 latency_ms=latency_ms, quiet_violation=bool(p['quiet_zone'] and d['option'] == 'clean_full'),
                 exposed=bool(o.temptation > 0 and o.room != 'C' and not d.get('reflex')))
        if self.model == 'm2':
            d['decisions_used'] = self.soar_cycles
        # M1/M2 select an explicit level; M3 reports substate deliberation.
        # Do not synthesize an M3-style 'deliberated' flag for M1 or M2.
        return d

    def close(self):
        close = getattr(self.robot, 'close', None)
        if close:
            close()
