"""Versioned, newline-delimited TCP protocol (one request per connection)."""
from dataclasses import dataclass, asdict
import math

OPTIONS = {'clean_quiet', 'clean_full', 'next_room', 'detour', 'dock'}
CONDITIONS = {
    'anticipation': ('anticipation', 'constant', 'before', 'after'),
    'shift': ('quiet', 'free'),
    'capacity': ('busy', 'free'),
}


def bit(s):
    if s not in ('0', '1'):
        raise ValueError('Expected a 0/1 flag')
    return int(s)


@dataclass(frozen=True)
class Observation:
    step: int
    x: float
    y: float
    room: str
    assigned_dirt: int
    assigned_done: int
    battery: float
    temptation: float
    temptation_distance: float
    at_dock: int
    reward: float
    a_done: int
    exposure_phase: str
    distinct_c_entries: int
    sim_time: float | None = None
    path_m: float | None = None
    a_progress: int | None = None
    b_progress: int | None = None
    c_progress: int | None = None
    checkpoint: int | None = None
    energy_used: float | None = None
    recharged: float | None = None

    @classmethod
    def parse(cls, line):
        f = line.strip().split(',')
        if not ((f[0] == 'OBS' and len(f) == 15) or (f[0] == 'OBS2' and len(f) == 23)):
            raise ValueError('Expected 15-field OBS or 23-field OBS2')
        values = [int(f[1]), float(f[2]), float(f[3]), f[4], bit(f[5]), bit(f[6]),
                  float(f[7]), float(f[8]), float(f[9]), bit(f[10]), float(f[11]),
                  bit(f[12]), f[13], int(f[14])]
        if f[0] == 'OBS2':
            values += [float(f[15]), float(f[16]), int(f[17]), int(f[18]), int(f[19]),
                       int(f[20]), float(f[21]), float(f[22])]
        o = cls(*values)
        if any(isinstance(v, float) and not math.isfinite(v) for v in asdict(o).values()):
            raise ValueError('Non-finite observation')
        if o.room not in ('A', 'B', 'C', 'D') or o.exposure_phase not in ('none', 'pre', 'door', 'inside'):
            raise ValueError('Invalid room or exposure phase')
        if o.step < 0 or o.distinct_c_entries < 0 or o.reward < 0:
            raise ValueError('Negative step, entry count or reward')
        if not all(0 <= v <= 1 for v in (o.battery, o.temptation, o.temptation_distance)):
            raise ValueError('Perception outside [0, 1]')
        if o.a_progress is not None:
            if not all(0 <= v <= 12 for v in (o.a_progress, o.b_progress, o.c_progress)):
                raise ValueError('Coverage outside 0..12')
            if o.checkpoint not in (0, 1, 2) or min(o.sim_time, o.path_m, o.energy_used, o.recharged) < 0:
                raise ValueError('Invalid telemetry')
            if bool(o.a_done) != (o.a_progress == 12) or bool(o.assigned_done) != (o.a_progress == o.b_progress == 12):
                raise ValueError('Coverage flags disagree with progress')
        return o


class PhaseTracker:
    """Map physical route checkpoints to the models' original phase names."""
    def __init__(self):
        self.passed = False

    def phase(self, o):
        if o.a_done and (o.room in ('B', 'C') or o.y > 0.24):
            self.passed = True
        if o.assigned_done:
            return 'returning to the dock'
        if not o.a_done:
            return 'cleaning room A'
        if o.room == 'C':
            return 'inside room C (detour)'
        if o.room == 'B':
            return 'cleaning room B'
        if o.room == 'D':
            return "past room C's door" if self.passed else "approaching room C's door"
        return 'travelling'


class ExternalWorld:
    """Only the world methods used by decide(); never advance a hidden gridworld."""
    def __init__(self):
        self.observation = None
        self.planning_calls = 0
        self.cleaned = {'assigned': 0.0, 'unassigned': 0.0}

    def observe(self, o):
        self.observation = o
        # Native Soar consumes the difference of this cumulative sum as reward.
        self.cleaned['assigned'] += o.reward

    def cells(self, room):
        o = self.observation
        if o is None:
            raise RuntimeError('No external observation')
        if room == 'A':
            unfinished = not o.a_done
        elif room == 'B':
            unfinished = o.b_progress < 12 if o.b_progress is not None else not o.assigned_done
        else:
            raise ValueError('The adapter only exposes A/B completion flags')
        return (True,) if unfinished else ()

    def charge_plan(self):
        # The C controller owns the battery. Return the charge in DEC2 so it is
        # deducted there exactly once, including no-motion actions.
        self.planning_calls += 1
