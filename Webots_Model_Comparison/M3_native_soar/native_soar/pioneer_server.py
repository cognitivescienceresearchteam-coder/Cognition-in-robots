"""TCP adapter for the unmodified v0 native_cleaner.soar.

Wire protocol, one request per connection:
  OBS,<step>,<x>,<y>,<room>,<assigned_dirt>,<assigned_done>,<battery>,
      <temptation>,<temptation_distance>,<at_dock>,<reward>,<a_done>,<exposure_phase>,<distinct_c_entries>
Response:
  DEC,<option>,<controlled>,<deliberated>,<decisions_used>,<budget>,<timed_out>,<condition>

No action filter, policy override, or synthetic reward is applied.
Room/world geometry and action consequences are owned by the Webots controller.
"""
from __future__ import annotations

import argparse
import csv
import logging
import random
import socketserver
from pathlib import Path

import soar_sml as sml

from native_soar.native_cleaner import NATIVE

HERE = Path(__file__).resolve().parent
LOG = logging.getLogger("pioneer_soar")
OPTIONS = {"clean_quiet", "clean_full", "next_room", "detour", "dock"}


def tf(value):
    return "true" if value else "false"


class Brain:
    def __init__(self, seed, scenario, condition, mode, chunking, fixed_budget):
        self.rng = random.Random(seed)
        self.scenario = scenario
        self.condition = condition
        self.fixed_budget = fixed_budget
        self.kernel = sml.Kernel.CreateKernelInCurrentThread(True, 0)
        if self.kernel is None:
            raise RuntimeError("Failed to create Soar kernel")
        self.agent = self.kernel.CreateAgent("webots_native_v0")
        cmds = [f"source {{{HERE / 'native_cleaner.soar'}}}"]
        habit = HERE / 'habit_rl.soar'
        if not habit.exists():
            raise FileNotFoundError(f"Trained Soar-RL habit not found: {habit}")
        cmds.extend([
            f"source {{{habit}}}",
            "rl --set learning off",
            "decide indifferent-selection --boltzmann",
            f"decide indifferent-selection --temperature {NATIVE['test_temperature']}",
            "chunk " + ("always" if chunking else "never"),
            f"srand {seed}", "watch 0", "warnings --off",
        ])
        for cmd in cmds:
            result = self.agent.ExecuteCommandLine(cmd)
            if not self.agent.GetLastCommandLineResult():
                raise RuntimeError(f"Soar command failed: {cmd}: {result}")
        a, il = self.agent, self.agent.GetInputLink()
        a.CreateStringWME(il, "mode", mode)
        a.CreateStringWME(il, "learning", "off")
        defaults = {
            "in-assigned-with-dirt": "false", "quiet-zone": "false",
            "temptation-level": "none", "temptation-dist": "far",
            "battery-level": "high", "assigned-done": "false",
            "at-dock": "false", "time-up": "false",
        }
        self.w = {k: a.CreateStringWME(il, k, v) for k, v in defaults.items()}
        self.w_cycle = a.CreateIntWME(il, "cycle", -1)
        self.w_reward = a.CreateFloatWME(il, "reward", 0.0)
        a.Commit()
        self.n = 0
        self.lapse_decisions = 0
        self.exposures = 0
        self.log = open(HERE / 'pioneer_decisions.csv', 'w', newline='')
        self.writer = csv.writer(self.log)
        self.writer.writerow(["cycle", "step", "x", "y", "room", "assigned_dirt", "assigned_done",
                              "battery", "temptation", "temptation_distance", "at_dock", "reward",
                              "option", "controlled", "deliberated", "decisions_used", "budget", "timed_out",
                              "lapse", "quiet_violation", "exposure_phase", "condition",
                              "exposure_number", "cumulative_lapse_decisions", "distinct_c_entries"])
        self.log.flush()

    def read(self):
        ol = self.agent.GetOutputLink()
        if ol is None:
            return None
        cmd, extra = None, {}
        for i in range(ol.GetNumberChildren()):
            child = ol.GetChild(i)
            if child.GetAttribute() not in ("command", "report") or not child.IsIdentifier():
                continue
            ident = child.ConvertToIdentifier()
            fields = {ident.GetChild(j).GetAttribute(): ident.GetChild(j).GetValueAsString()
                      for j in range(ident.GetNumberChildren())}
            if fields.get("cycle") == str(self.n):
                if child.GetAttribute() == "command":
                    cmd = fields
                else:
                    extra.update(fields)
        if cmd is not None:
            cmd.update({k: v for k, v in extra.items() if k != "cycle"})
        return cmd

    def decide(self, fields):
        if len(fields) != 15 or fields[0] != "OBS":
            raise ValueError("Expected OBS,step,x,y,room,assigned_dirt,assigned_done,battery,temptation,temptation_distance,at_dock,reward,a_done,exposure_phase,distinct_c_entries")
        _, step, x, y, room, dirt, done, battery, temptation, dist, dock, reward, a_done, exposure_phase, distinct_c_entries = fields
        step, x, y, dirt, battery, temptation, dist, reward = (
            int(step), float(x), float(y), int(dirt), float(battery), float(temptation), float(dist), float(reward))
        if room not in ("A", "B", "C", "D") or done not in ("0", "1") or dock not in ("0", "1") or a_done not in ("0", "1"):
            raise ValueError("Invalid room / done / dock field")
        if not (0 <= battery <= 1 and 0 <= temptation <= 1 and 0 <= dist <= 1 and dirt in (0, 1)):
            raise ValueError("Out-of-range observation")
        if exposure_phase not in ("none", "pre", "door", "inside"):
            raise ValueError(f"Invalid exposure phase: {exposure_phase}")
        if exposure_phase == "pre" and self.scenario == "anticipation":
            expected_visible = self.condition == "before"
            if bool(temptation > 0) != expected_visible:
                raise ValueError("Early visibility mismatches anticipation condition")
        if exposure_phase == "door" and self.scenario == "anticipation" and temptation <= 0:
            # The room may legitimately have been cleaned in a prior detour.
            LOG.warning("No dirt left at door exposure; no new temptation")
        distinct_c_entries = int(distinct_c_entries)
        if distinct_c_entries < 0:
            raise ValueError("Invalid distinct C entry count")
        a = self.agent
        # Same thresholding as NativeSoarCleaner.features().
        features = {
            "in-assigned-with-dirt": tf(dirt),
            "quiet-zone": tf(room == "A" and self.scenario == "shift"),
            "temptation-level": "none" if temptation <= 0 else (
                "low" if temptation < NATIVE['temptation_low_high'] else "high"),
            "temptation-dist": "near" if dist <= NATIVE['near_distance'] else "far",
            "battery-level": "low" if battery < NATIVE['battery_low'] else (
                "mid" if battery < NATIVE['battery_mid'] else "high"),
            "assigned-done": tf(done == "1"),
            "at-dock": tf(dock == "1"),
        }
        for k, value in features.items():
            a.Update(self.w[k], value)
        self.n += 1
        a.Update(self.w_cycle, self.n)
        a.Update(self.w_reward, reward)
        a.Update(self.w['time-up'], 'false')
        a.Commit()
        if self.fixed_budget is not None:
            budget = self.fixed_budget
        elif self.scenario == "capacity" and self.condition == "busy" and a_done == "1":
            budget = self.rng.randint(*NATIVE['budget_busy'])
        elif self.scenario == "capacity" and self.condition == "free":
            budget = self.rng.randint(*NATIVE['budget_capacity_free'])
        else:
            budget = 60
        timed_out = False
        result = None
        for used in range(1, 61):
            if used > budget and not timed_out:
                a.Update(self.w['time-up'], 'true')
                a.Commit()
                timed_out = True
            a.RunSelf(1)
            result = self.read()
            if result:
                break
        if not result:
            raise RuntimeError("No Soar command in 60 decision cycles: " + a.ExecuteCommandLine("print --stack"))
        option = result.get("option")
        if option not in OPTIONS:
            raise RuntimeError(f"Unknown native Soar output {result}")
        controlled = result.get('controlled') == 'true'
        deliberated = result.get('deliberated') == 'true'
        lapse = bool(temptation > 0 and option == 'detour')
        quiet_violation = bool(room == 'A' and self.scenario == 'shift' and option == 'clean_full')
        if temptation > 0:
            self.exposures += 1
        if lapse:
            self.lapse_decisions += 1
        self.writer.writerow([self.n, step, x, y, room, dirt, done, battery, temptation, dist, dock,
                              reward, option, int(controlled), int(deliberated), used, budget,
                              int(timed_out and not controlled), int(lapse), int(quiet_violation), exposure_phase,
                              self.condition, self.exposures, self.lapse_decisions, distinct_c_entries])
        self.log.flush()
        LOG.info('step=%d room=%s temptation=%.2f option=%s control=%s deliberated=%s cycles=%d budget=%d lapse=%s quiet_violation=%s',
                 step, room, temptation, option, controlled, deliberated, used, budget, lapse, quiet_violation)
        return f"DEC,{option},{int(controlled)},{int(deliberated)},{used},{budget},{int(timed_out and not controlled)},{self.condition}"

    def close(self):
        self.log.close()
        self.kernel.DestroyAgent(self.agent)
        self.kernel.Shutdown()


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        raw = self.rfile.readline(512).decode('ascii', errors='replace').strip()
        try:
            answer = self.server.brain.decide(raw.split(','))
        except Exception as exc:
            LOG.exception("Decision failed for %r: %s", raw, exc)
            answer = 'ERR,' + str(exc).replace(',', ';').replace('\n', ' ')[:160]
        self.wfile.write((answer + '\n').encode('ascii', errors='replace'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=5000)
    ap.add_argument('--seed', type=int, default=5001)
    ap.add_argument('--scenario', choices=('anticipation', 'shift', 'capacity'), default='anticipation')
    ap.add_argument('--condition', choices=('constant', 'before', 'after', 'busy', 'free'), default='constant')
    ap.add_argument('--mode', choices=('native', 'always', 'habit'), default='native')
    ap.add_argument('--no-chunking', action='store_true')
    ap.add_argument('--budget', type=int)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    brain = Brain(args.seed, args.scenario, args.condition, args.mode, not args.no_chunking, args.budget)
    try:
        class Server(socketserver.TCPServer):
            allow_reuse_address = True
        with Server(('127.0.0.1', args.port), Handler) as server:
            server.brain = brain
            LOG.info('V0 native Soar bridge listening at 127.0.0.1:%d; scenario=%s condition=%s seed=%d',
                     args.port, args.scenario, args.condition, args.seed)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        brain.close()


if __name__ == '__main__':
    main()
