# Bridge protocol

Loopback TCP, default port 5000. ASCII, one newline-terminated request and reply
per connection. The server is single-threaded because SML agents belong to the
kernel's current thread. One process/agent/output directory represents one trial.

Startup: `HELLO,2` → `READY,2,<condition>,<quiet_zone_0_or_1>`.
A repeated handshake during the same trial fails; resetting Webots requires a
fresh server. `PING` → `PONG` does not advance the model.

Observations:

```text
OBS2,step,x,y,room,assigned_dirt,assigned_done,battery,temptation,temptation_distance,at_dock,reward,a_done,exposure_phase,distinct_c_entries,sim_time,path_m,a_progress,b_progress,c_progress,checkpoint,energy_used,recharged
```

All progress counts are 0..12. `room` is A/B/C/D. Flags are 0/1; continuous
perception values are in [0,1]. Exposure phase is none/pre/door/inside. Reward
is the preceding completed action's reward, not an extra synthetic reward.
The first observation has step 0; subsequent decision observations increase by 3.

```text
DEC2,option,controlled,deliberated,decisions_used,budget,timed_out,condition,planning_energy
```

The C controller subtracts `planning_energy` once before acting. For M1/M2,
the wire-only `deliberated` placeholder is 0; analysis logs leave the unsupported
mechanism diagnostic missing. M1 has wire-only 0 for Soar cycles and budget.
Use the CSV/JSON logs, not these transport placeholders, for cross-model analysis.

Terminal message: replace the `OBS2` prefix with `END2,<reason>`, keeping all
remaining fields. Reply is `ACK,END2`; no new model decision is made. Reasons:
completed, decision_cap, stalled, battery_empty, webots_stopped, bridge_error.
The server saves final telemetry and exits. The terminal step may equal the last
decision step (interrupted action) or be 3 larger (completed action).

Errors return `ERR,<description>` and invalidate the run rather than fabricating
a decision. Oversized, truncated, duplicate or backwards messages fail explicitly.

Legacy `OBS` with the first 14 observation fields still returns the old `DEC`
format without a handshake. It lacks final telemetry and cost feedback and is
for compatibility diagnostics, not the new comparison campaign.
