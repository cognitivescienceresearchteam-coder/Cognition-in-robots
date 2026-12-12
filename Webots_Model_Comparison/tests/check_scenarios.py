"""Run in its own process per model; assertions use real model outputs."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bridge.models import Model
from bridge.protocol import Observation
from test_bridge import obs

model_name = sys.argv[1]
conditions = [('anticipation', 'anticipation'), ('anticipation', 'constant'),
              ('shift', 'quiet'), ('shift', 'free'), ('capacity', 'busy'), ('capacity', 'free')]
for scenario, condition in conditions:
    model = Model(model_name, scenario, condition, 5001)
    try:
        initial = model.decide(Observation.parse(obs(room='A', dirt=1)))
        approach = model.decide(Observation.parse(obs(step=3, a=12, temp=.92, y=-1.7, phase='pre', checkpoint=1)))
        past = model.decide(Observation.parse(obs(step=6, a=12, temp=.92, y=.8, checkpoint=2)))
        reflex = model.decide(Observation.parse(obs(step=9, a=12, battery=.01)))
        assert reflex['reflex'] and reflex['option'] == 'dock'
        assert reflex['planning_energy'] == 0
        assert model.quiet == (scenario == 'shift' and condition == 'quiet')
        if model_name in ('m1', 'm2'):
            if scenario == 'anticipation':
                expected = (.8, .5) if condition == 'anticipation' else (.65, .65)
                assert (approach['drives']['achievement']['stimulus'], past['drives']['achievement']['stimulus']) == expected
            if scenario == 'capacity':
                lo, hi = (.4, .6) if condition == 'busy' else (.7, 1)
                assert lo <= approach['p_explicit'] <= hi
        elif scenario == 'capacity':
            assert initial['budget'] == 60
            lo, hi = (3, 8) if condition == 'busy' else (12, 16)
            assert lo <= approach['budget'] <= hi
        print(model_name, scenario, condition, 'PASS')
    finally:
        model.close()
