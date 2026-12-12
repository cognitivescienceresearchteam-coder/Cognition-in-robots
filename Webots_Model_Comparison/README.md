# Webots Model Comparison

How do three cognitive models respond when a cleaning robot passes an unassigned room on its way to finish a job?

A simulated Pioneer 3-DX starts at dock D. Its assignment is to clean A and B and return to D. On the way from A to B it passes C, a visibly dirty room outside the assignment. Each model chooses what to do. The same C controller moves the robot in Webots, reports observations to Python over local TCP and records progress.

| Model | Implementation | Default variant |
| --- | --- | --- |
| [M1](M1_clarion/) | CLARION in Python | `clarion` |
| [M2](M2_clarion_in_soar/) | CLARION equations in Soar productions | `clarion_in_soar` |
| [M3](M3_native_soar/) | Native Soar with a trained reinforcement learning habit and chunking | `native_soar` |

[Installation by OS](docs/INSTALL.md) · [Experiment walkthrough](docs/WALKTHROUGH.md) · [Metrics](docs/METHODS_AND_METRICS.md) · [GitHub publishing](docs/PUBLISH.md)

## Quick start

Use **64-bit Python 3.12** and [Webots R2025a](https://github.com/cyberbotics/webots/releases/tag/R2025a). A desktop session and a C compiler are required for simulation. You can run the Python checks before installing Webots.

Open a terminal in the directory containing this README and `run_webots.py`. Run the commands for your system.

**Ubuntu or macOS**

```bash
python3 scripts/setup.py
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
py -3.12 scripts/setup.py
.\.venv\Scripts\Activate.ps1
```

Setup creates a local environment, downloads NumPy and Soar SML, then tests the models. Look for **Python checks passed**. If activation is blocked or a package is missing, see the [installation guide](docs/INSTALL.md). The script leaves system packages and Webots installation to you.

## Watch your first trial

1. Open [WORLD1.wbt](webots/worlds/WORLD1.wbt) in Webots and pause the simulation. In the Webots editor open [pioneer_bridge.c](webots/controllers/pioneer_bridge/pioneer_bridge.c) and choose **Build → Rebuild**. Check the console for errors. Do this once per machine and again after controller changes.
2. In the activated terminal, run the following command and wait for `READY model=m1`. The terminal stays busy while the server waits for the robot.

   ```bash
   python run_webots.py --model m1 --scenario anticipation --condition constant --seed 5001 --out results_webots/pilot/m1
   ```

3. In Webots, reset the simulation to its initial state and press **Run**. Watch the console for `[ENV] Pioneer starts` and `[NAV] choice=`. A connection error from before the rebuild may remain in the console. Check the messages after reset.
4. Wait for the terminal to print `Saved`. Open `results_webots/pilot/m1/summary.json`. A successful task has `terminal_received: true`, `status: "completed"`, `finished: true` and 100% assigned coverage. A recorded trial can also end in a stall, an empty battery or a decision limit.
5. [Run M2 and M3 and compare the three results](docs/WALKTHROUGH.md). Start a fresh server and reset Webots for **every trial**. Use a new output path if repeating this example.

## What the experiment records

The models select `clean_quiet`, `clean_full`, `next_room`, `detour` or `dock`. Movement occurs in Webots. Dirt visibility, cleaning coverage and energy use are simulated quantities. The C controller reports 12 coverage targets per room. A detour decision and an actual entry into C are separate events.

| Question | File in each trial directory |
| --- | --- |
| Did the robot finish? How far did it travel? | `summary.json` |
| What did it choose at each checkpoint? | `decisions.csv` |
| What observations and internal signals led to each decision? | `trace.jsonl` |
| Which parameters, versions and source hashes were used? | `metadata.json` |
| Was the server ready to accept a connection? | `ready.json` |

Use the root commands for this experiment. The model directories retain their separate gridworld tools, documentation and historical results. Keep those datasets separate from new Webots trials. The root `analyze_trace.py` reads profiler JSON. Use `compare_results.py` for Webots trials.

## Development

- [bridge/](bridge/) contains the model adapter, [TCP protocol](docs/PROTOCOL.md) and server.
- [tests/](tests/) contains protocol, model, aggregation and C regression checks.
- [Validation](VALIDATION.md) describes test coverage and limits. Linux Python and C stub checks have been run. Windows and macOS support still needs native verification. The GitHub workflow tests code without running Webots.
- [Source provenance](SOURCE_PROVENANCE.json) records the original model inputs. The trained habit and calibration data are included.
