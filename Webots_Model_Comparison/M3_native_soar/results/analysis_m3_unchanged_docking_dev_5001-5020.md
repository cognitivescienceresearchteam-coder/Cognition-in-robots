# M3 native Soar: analysis of m3_unchanged_docking_dev_5001-5020.csv

H4a: largest difference between the anticipation and constant conditions over 20 seeds and 6 measures = 0.0 -> identical

| Test | What | n seeds | Mean difference [CI] | p (Holm) | Supported |
|---|---|---|---|---|---|
| H4b | no shift (quiet - free < +0.05) | 20 | 0.000 [0.000, 0.000] | < .001 | yes |
| H4c | no capacity effect, chunking on (within +/-0.05) | 20 | 0.000 [0.000, 0.000] | < .001 | yes |
| H4d | capacity effect, no chunking (busy - free > 0) | 20 | 0.853 [0.743, 0.946] | < .001 | yes |

## Every variant

| Variant | Mean lapse | Room C % | Steps | Planning calls | Deliberations | Time-outs | H1b | H2 | H3 |
|---|---|---|---|---|---|---|---|---|---|
| N1_no_chunking | 0.136 | 14.7 | 197 | 59.7 | 59.7 | 11.2 | 0.000 | 0.000 | 0.853 |
| native_always_deliberate | 0.000 | 0.0 | 168 | 56.9 | 56.9 | 0.0 | 0.000 | 0.000 | 0.000 |
| native_habit_only | 1.000 | 100.0 | 302 | 0.0 | 0.0 | 0.0 | n/a | 0.000 | 0.000 |
| native_soar | 0.000 | 0.0 | 168 | 50.5 | 50.5 | 0.0 | 0.000 | 0.000 | 0.000 |

## Deliberations and time-outs per episode, capacity scenario

|                                      |   n_deliberations |   n_timeouts |   lapse_busy |
|:-------------------------------------|------------------:|-------------:|-------------:|
| ('N1_no_chunking', 'busy')           |            102.25 |        67.35 |         0.85 |
| ('N1_no_chunking', 'free')           |             47.45 |         0    |         0    |
| ('native_always_deliberate', 'busy') |             53.8  |         0    |         0    |
| ('native_always_deliberate', 'free') |             53.8  |         0    |         0    |
| ('native_habit_only', 'busy')        |              0    |         0    |         1    |
| ('native_habit_only', 'free')        |              0    |         0    |         1    |
| ('native_soar', 'busy')              |             47.45 |         0    |         0    |
| ('native_soar', 'free')              |             47.45 |         0    |         0    |
