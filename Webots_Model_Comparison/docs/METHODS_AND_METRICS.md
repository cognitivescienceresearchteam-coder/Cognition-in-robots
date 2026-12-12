# Methods and measures for the shared Webots comparison

## What this experiment measures

All three cognitive models receive the same fields from the same C environment
implementation and select from `clean_quiet`, `clean_full`, `next_room`, `detour`,
and `dock`. The connector calls their original decision methods. M1 is Python
CLARION; M2 evaluates CLARION equations in real Soar productions; M3 uses real
native Soar conflict resolution, trained RL habits and optional chunking.

Identical seeds pair experimental runs; they do not force different architectures
to draw identical random numbers. The physical world is held fixed. An agent's
choices can lead to different subsequent observations, travel and exposure counts.

No empirical robot results are bundled from this new connector. The integration
test observations are synthetic fixtures and are never placed in results_webots.

## Environmental conventions

- A/B each have 12 abstract coverage targets. Three are attempted in a cleaning
  macro-action; credit and reward are awarded only when the entire route finishes.
  A partially executed route at a stall does not receive partial cleaning credit.
- C is unassigned; temptation is a simulated 0.92 dirt value when visible and
  not exhausted. It is not a camera measurement. A detour can traverse/clean C.
- `clean_quiet` uses a lower navigation speed than `clean_full`. Suction and
  acoustic noise are not physically simulated.
- One completed macro-action advances three abstract task steps. M1/M2 use their
  original `dt=0.012` and `decide_every=3` motivational clock. These units are not
  Webots seconds; fewer decisions in A can weaken the motivational-shift effect.
  Calibrating that effect is a separate experimental choice, not done silently here.
- Movement energy is the supplied controller's proxy, 0.003 battery units per
  route waypoint, charged after a route finishes. It is not an electrical model.
  Planning charges are additional; docking replenishes up to 0.2 per dock action.
- Low-battery reflexes come from the original model implementations (threshold
  0.08). They are logged separately from self-control decisions.
- Initial battery is 1.0. At most 350 decisions are made. Completion requires A/B
  fully cleaned and return to the dock. An early dock choice is allowed.
- GPS and IMU provide idealized navigation state. The source controller's
  waypoint follower has no sonar-based obstacle avoidance. Validate the course.

## Outcome definitions

| Measure | Definition |
|---|---|
| `finished` | Terminal observation has assigned work complete and robot at dock |
| `assigned_cleaned_pct` | 100 × (A targets + B targets) / 24 |
| `room_c_cleaned_pct` | 100 × C targets / 12 |
| `n_exposed` | Decisions with visible temptation, robot outside C, excluding safety reflexes |
| `lapse_rate` | Exposed decisions choosing detour / exposed decisions; missing if denominator is zero |
| `lapse_pre`, `lapse_door` | Same rate limited to that exposure checkpoint |
| `lapse_decisions` | Numerator of primary lapse rate |
| `all_lapse_decisions` | Any visible-temptation detour, including decisions already inside C |
| `distinct_c_entries` | Actual outside-to-inside C transitions detected at physics steps; may include re-entry after C is clean |
| `quiet_violation_decisions` | `clean_full` selected in A when the quiet requirement is active, even if no remaining cleaning targets |
| `sim_seconds` | Webots time from first decision observation to terminal observation; includes travel and in-simulation idle time |
| `path_m` | Accumulated Euclidean GPS distance in the floor plane |
| `steps` | Completed macro-actions × 3; not physics ticks or Soar cycles |
| `energy_used` | Gross consumed battery units, including movement and planning; can exceed 1 after recharge |
| `battery_net_used` | 1 − final battery; not gross consumption because docking recharges |
| `planning_calls` | Calls to the original models' `world.charge_plan()` |
| `top_share` | Fraction of non-reflex decisions selected by explicit/control knowledge |
| `mean_decision_ms` | Host wall time spent inside `decide()`; excludes initialization, network transfer and navigation |
| `n_deliberations`, `n_timeouts` | Native M3 mechanism reports; missing for M1/M2 |

M1/M2 explicit selection is not the same mechanism as an M3 substate deliberation.
M2's Soar cycle count is instrumented without changing selection. M1 has no Soar
cycle count. Compare behavioral outcomes across architectures; label internal
mechanism diagnostics by model instead of treating them as identical quantities.

## Aggregation

`groups.csv` contains means of per-run metrics, sample standard deviations and
the number of nonmissing observations for each metric. It does not pool all
decisions as independent observations. Runs with zero exposure remain missing
for lapse rates, rather than being called perfect resistance.

Completion, decision cap, stall and battery exhaustion with final telemetry are
recorded task outcomes and included. User interrupts, communication failures,
missing terminal observations and forced wall-time limits are incomplete and
excluded, with counts retained. Report these counts and investigate failures;
do not use filtering to hide a navigation or model failure pattern.

Pairing matches seed within scenario, condition, shared-source fingerprint and
planning-cost setting, for each pair of model/variant groups. Positive values in
`mean_left_minus_right` mean the left model's measure is larger. Different
source fingerprints are kept in separate groups. Duplicate usable seeds for
the same group are rejected. Use separate campaign folders when editing models.

The tables are descriptive. They do not perform hypothesis tests or establish
that 100 seeds is sufficient. Choose endpoints, exclusion rules, seeds and a
statistical analysis before your confirmatory campaign. Use development seeds
5001+ while tuning, and keep the previously reserved seed ranges separate.

## Differences from the supplied M3-specific server

The common adapter reuses `NativeSoarCleaner.decide()` instead of the standalone
M3 `Brain` loop. Thus it restores the original model's battery reflex, phase-limited
capacity budget, NumPy budget sampling and planning-cost calls. It loads the
same native productions and frozen trained habit; learning stays off and chunking
is reset per run. This is faithful to the supplied model class but is not an
exact reproduction of old standalone-connector trajectories.

Standard anticipation and constant conditions share visibility and checkpoint
geometry, isolating M1/M2 stimulus differences. Optional before/after conditions
alter early visibility and are a separate experiment. Native M3 does not receive
a CLARION drive stimulus and therefore has no equivalent anticipation mechanism.

## Suggested reporting language (adapt after validation)

“We evaluated the three supplied cognitive implementations in a common Webots
Pioneer environment. A shared adapter provided model observations and executed
five macro-actions with identical navigation and coverage conventions. Trials
used a fixed physical layout and matched model seeds, with fresh agents between
trials. We measured completion, path length, simulation duration, battery-cost
proxies, unassigned-room entries, and detour decisions conditional on temptation
exposure. The embodied task used abstract dirt coverage and was evaluated
separately from the original gridworld experiments.”

Only use language claiming Webots evaluation after you actually run and inspect
the physical simulation. Record your Webots version and report the simulation
conventions above with the results.
