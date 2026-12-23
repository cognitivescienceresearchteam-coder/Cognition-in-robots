# M3 V1 · Self-control in a Soar cleaning robot

M3 is a native Soar model of a cleaning robot assigned to rooms A and B. As it drives down the corridor from A to B, it passes the open door of room C. Cleaning the visible dirt in C can satisfy its learned cleaning habit, but C is outside its assignment. This gives us one decision we can study under three conditions.

| Experiment | What changes at C’s door? | Main result |
|---|---|---|
| Anticipation | Soar can use predicted future cleaning outcomes when evaluating the detour. | At the 24-step horizon, 6 of 30 choices switched from continuing to detouring. |
| Motivational shift | Deliberation earlier in the mission can leave fewer planning cycles available at C. | With a 250-cycle cap, the robot detoured in 0 of 30 probes after the free history and 29 after the quiet history. |
| Capacity | A deadline limits how long Soar has to evaluate the current choice. | At 8 ticks all 30 agents started deliberating and detoured. At 10 ticks all 30 produced control and continued. |

## Test world

```mermaid
flowchart LR
    A["Room A · assigned"] --> D["Corridor at C’s door"]
    D -->|next_room| B["Room B · assigned"]
    D -->|detour| C["Room C · unassigned dirt"]
```

The experiments record both the selected action and the computations preceding it. Two robots can choose the same action even if one relied on habit and the other completed a deliberation. Each behavioral comparison below pairs the same simulated world across conditions.

## 1. Anticipation and opportunity cost

**Question.** Can forecasting the cost of giving in to a temptation change what the robot chooses? Can learning from those outcomes change how its habit values the detour?

Myrseth, Fishbach, and Trope found that gym users valued an available unhealthy snack less before choosing to forgo it than after the choice. Our interpretation is that anticipating what a tempting action might cost a longer-term goal is one possible mechanism worth testing in a robot. The human study measured valuation; the opportunity-cost computation is our modeling hypothesis. [Original study](https://doi.org/10.1111/j.1467-9280.2009.02268.x)

### Frozen habit and predicted outcomes

At the first eligible doorway decision, the predictor estimates how much assigned dirt the robot would clean by continuing toward B or taking a short detour and then resuming its mission. Both estimates cover the same horizon. Their difference, **continue minus detour**, is the predicted assigned dirt forgone by detouring.

In `observe` mode, M3 logs the predictions and uses its stock evaluation rules. In `apply` mode, it uses the predicted difference to score both actions. Habit learning and chunking are disabled. The model was trained on 360 snapshots from 40 worlds and evaluated for prediction accuracy on 90 snapshots from 10 other worlds. The behavioral test used 30 matched worlds (seeds 5101–5130).

![Stock-rule and prediction-enabled detour counts at three prediction horizons](figures/anticipation.png)

| Horizon | Stock detours | Predictor detours | Mean absolute cost error | Constant-baseline error |
|---|---:|---:|---:|---:|
| 10 steps | 0/30 | 26/30 | 0.097 | 0.140 |
| **24 steps (primary)** | **0/30** | **6/30** | **0.249** | **0.490** |
| 100 steps | 0/30 | 0/30 | 0.000 | 0.000 |

At 24 steps, all six switches were toward C (paired difference +20 percentage points; exact two-sided McNemar p = 0.03125). The predictor improved cost estimation while allowing some detours that stock M3 rejected. Stock M3 already continued toward B in every test world.

### Before and after commitment

At step 63 of seed 5001, we sampled the same doorway before and immediately after Soar committed to continuing, before the robot moved.

| Signal | Before | After |
|---|---:|---:|
| Frozen detour habit value | 5.792571 | 5.792571 |
| Predicted assigned dirt forgone | 0.510645 | 0.510645 |
| Live detour evaluation | −0.470447 | Absent |

The evaluation disappeared when the deliberation substate ended. Its absence is a missing reading. This single probe showed a stable frozen habit and supplied no evidence of a post-choice rebound.

### Retrained habit

We trained two habits from the same 540 paired snapshots across 60 worlds. Both learned from actual cleaning outcomes. Only the coupled habit received the predictor’s cost bin. Training estimated action values offline and loaded them into Soar as numerical operator preferences. We measured **detour preference = habit value of detour − habit value of continuing**.

At the same frozen doorway, changing the supplied cost from low to high shifted mean preference by **0.000** for the control and **−1.214** for the coupled habit across 30 test worlds. With the naturally occurring cost input, the two habits took 0/30 and 2/30 detours, respectively. A lower relative preference can arise because continuing becomes more attractive. The cost-bin comparison tests sensitivity to cost; the commitment probe above tests change across a choice.

## 2. Motivational shift and mission-wide planning budget

**Question.** Can the work a robot performs in room A affect its later willingness or ability to deliberate at C’s door? Schmeichel studied how prior executive-control demands influenced later task performance. Our robotic adaptation gives earlier deliberation a measurable cost that carries across the mission. [Original study](https://doi.org/10.1037/0096-3445.136.2.241)

In the **quiet** condition, room A requires low suction even when the habit favors full suction. In the **free** condition, the robot can use full suction. A planning cycle is charged while Soar’s deliberate operator is selected. We ran an unlimited baseline, a 250-cycle mission cap, and the same cap with a rule that protects the last 80 cycles at eligible doorway choices. Each matched probe transfers the reserve left by the earlier history to a fresh agent facing the same physical doorway state.

![Free and quiet history detour counts for unlimited, capped, and conservation policies](figures/shift.png)

| Policy | Deliberation starts, free → quiet | Detours, free → quiet |
|---|---:|---:|
| Unlimited | 30 → 30 | 0 → 0 |
| Cap only | 30 → 2 | 0 → 29 |
| Cap with conservation | 29 → 0 | 1 → 30 |

Across seeds 6201–6230, both capped policies had 29 pairs switch toward detouring and none switch back (exact two-sided McNemar p ≈ 3.73 × 10⁻⁹ for each quiet/free comparison). **Most of the effect was depletion.** Under conservation, 28 quiet-history probes had an empty reserve. Only two reached the protective gate with a positive reserve. The threshold is programmed; the observed result is how often earlier work crossed it and changed later behavior.

## 3. Capacity at the moment of choice

**Question.** Given the same doorway and mission history, does a tighter planning deadline make the selected action more likely to follow the habit? Friese, Hofmann, and Wänke’s Study 1 examined whether cognitive load changed how well implicit and explicit attitudes predicted food choices. M3 models concurrent load by varying the budget available for one decision. [Original study](https://doi.org/10.1348/014466607X241540)

For each seed we captured the first eligible doorway and replayed it with habit only, full deliberation, and seven deadline settings. There was no mission-wide cap. A deadline tick counts one bridge iteration, including setup. After the deadline signal, the bridge continues until Soar emits a command, so the analysis records both control visible by the deadline and the final action.

![Number of worlds with deliberation started and control produced by each deadline](figures/capacity.png)

All 30 worlds (seeds 7201–7230) had different habit-only and full-deliberation choices. At 2 ticks, deliberation never started. At 4, 6, and 8 ticks, every agent started deliberating but all 30 followed the habit and detoured. At 10, 12, and 16 ticks, every agent produced control by the deadline and continued toward B. The unrestricted run first showed control at tick 10 in every world. The paired 2-versus-16 comparison had 30 switches and zero reversals (exact two-sided McNemar p ≈ 1.86 × 10⁻⁹). These timings describe this rule set and doorway task.

## Code and results guide

| Experiment | Main scripts | Outputs to inspect |
|---|---|---|
| Anticipation | `opportunity_cost.py`, `run_opportunity_cost.py`, `probe_valuation.py`, `coupled_habit.py` | Held-out accuracy, per-seed doorway choices, paired valuation readings, habit preferences |
| Motivational shift | `mission_budget.py`, `summarize_shift.py` | `matched_doorways.csv`, `episodes.csv`, `paired_summary.csv` |
| Capacity | `capacity_sweep.py` | `decisions.csv`, `summary.csv`, `paired_test.json` |

Run these scripts from the M3 directory with its Python environment active. The following commands reproduce the principal shift and capacity comparisons with the local rules.

```bash
python mission_budget.py --total 250 --protect 80 --first-seed 6201 --seeds 30 --out shift_results
python summarize_shift.py shift_results
python capacity_sweep.py --first-seed 7201 --seeds 30 --budgets 2 4 6 8 10 12 16 --out capacity_results
```
