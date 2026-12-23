"""Fit paired short-horizon returns from snapshots of the native M3 grid world."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

import numpy as np

from pyclarion_sc.robot.controller import make_config
from pyclarion_sc.robot.gridworld import GridWorld

ACTIONS = ("next_room", "detour")
FEATURES = ("row", "column", "temptation", "temptation_distance",
            "assigned_remaining", "battery")
MODEL = Path(__file__).resolve().parent / "opportunity_cost.json"


def features(p):
    return [*p["pos"], *(p[k] for k in FEATURES[2:])]


def eligible(p):
    return (p["next_room"] == "B" and p["room"] in ("corridor", "door")
            and p["temptation"] > 0)


def rollout(original, action, cfg, horizon):
    world = deepcopy(original)
    for step in range(min(horizon, cfg.max_steps - world.t)):
        if world.battery <= 0 or world.assigned_remaining() == 0:
            break
        if world.battery < cfg.reflex_battery:
            option = "dock"
        else:
            option = action if step < cfg.decide_every else "next_room"
        event = world.step(option)
        if event["stuck"]:
            action = "next_room"
    return world.cleaned["assigned"] - original.cleaned["assigned"]


def samples(first_seed, count, horizon):
    cfg = make_config("anticipation", "constant")
    x, y = [], []
    for seed in range(first_seed, first_seed + count):
        world = GridWorld(cfg.world, seed)
        for _ in range(cfg.max_steps):
            p = world.perceive()
            if eligible(p):
                x.append(features(p))
                y.append([rollout(world, action, cfg, horizon) for action in ACTIONS])
            if p["assigned_done"] or world.battery < cfg.reflex_battery:
                break
            world.step("next_room")
    if not x:
        raise ValueError("No eligible A-to-B doorway snapshots")
    return np.array(x), np.array(y)


def design(x, model):
    z = (np.asarray(x) - model["mean"]) / model["scale"]
    return np.column_stack((np.ones(len(z)), z))


def predict(p, model):
    return design([features(p)], model)[0] @ model["weights"]


def train(args):
    if min(args.seeds, args.test_seeds, args.horizon) < 1:
        raise ValueError("Seed counts and horizon must be positive")
    x, y = samples(args.seed, args.seeds, args.horizon)
    xt, yt = samples(args.seed + args.seeds, args.test_seeds, args.horizon)
    scale = x.std(axis=0)
    model = dict(features=FEATURES, actions=ACTIONS, horizon=args.horizon,
                 first_seed=args.seed, training_seeds=args.seeds,
                 mean=x.mean(axis=0).tolist(), scale=np.where(scale > 1e-8, scale, 1).tolist())
    d = design(x, model)
    penalty = np.diag([0.] + [1.] * len(FEATURES))
    model["weights"] = np.linalg.solve(d.T @ d + penalty, d.T @ y).tolist()
    predicted = design(xt, model) @ model["weights"]
    delta = yt[:, 0] - yt[:, 1]
    fit_delta = predicted[:, 0] - predicted[:, 1]
    model["held_out"] = dict(first_seed=args.seed + args.seeds, seeds=args.test_seeds,
                             train_rows=len(x), test_rows=len(xt),
                             return_mae=np.abs(yt - predicted).mean(axis=0).tolist(),
                             gap_mae=float(np.abs(delta - fit_delta).mean()),
                             constant_gap_mae=float(np.abs(delta - (y[:, 0]-y[:, 1]).mean()).mean()))
    args.out.write_text(json.dumps(model, indent=2))
    print(json.dumps(model["held_out"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=40)
    parser.add_argument("--test-seeds", type=int, default=10)
    parser.add_argument("--seed", type=int, default=21000)
    parser.add_argument("--horizon", type=int, default=24)
    parser.add_argument("--out", type=Path, default=MODEL)
    train(parser.parse_args())
