# M3 native Soar: analysis of m3_restricted_docking_dev_5001-5020.csv

H4a: largest difference between the anticipation and constant conditions over 20 seeds and 6 measures = 0.0 -> identical

| Test | What | n seeds | Mean difference [CI] | p (Holm) | Supported |
|---|---|---|---|---|---|
| H4b | no shift (quiet - free < +0.05) | 20 | 0.000 [0.000, 0.000] | < .001 | yes |
| H4c | no capacity effect, chunking on (within +/-0.05) | 20 | 0.300 [0.210, 0.390] | 1.000 | no |
| H4d | capacity effect, no chunking (busy - free > 0) | 20 | 0.593 [0.475, 0.698] | < .001 | yes |

## Every variant

| Variant | Mean lapse | Room C % | Steps | Planning calls | Deliberations | Time-outs | H1b | H2 | H3 |
|---|---|---|---|---|---|---|---|---|---|
| N1_no_chunking | 0.083 | 9.5 | 200 | 21.9 | 21.9 | 7.7 | 0.000 | 0.000 | 0.593 |
| native_always_deliberate | 0.000 | 0.0 | 168 | 56.9 | 56.9 | 0.0 | 0.000 | 0.000 | 0.000 |
| native_habit_only | 1.000 | 100.0 | 301 | 0.0 | 0.0 | 0.0 | n/a | 0.000 | 0.000 |
| native_soar | 0.028 | 0.9 | 169 | 12.3 | 12.3 | 0.5 | 0.000 | 0.000 | 0.300 |

## Deliberations and time-outs per episode, capacity scenario

|                                      |   n_deliberations |   n_timeouts |   lapse_busy |
|:-------------------------------------|------------------:|-------------:|-------------:|
| ('N1_no_chunking', 'busy')           |             66.15 |        46    |         0.59 |
| ('N1_no_chunking', 'free')           |              6    |         0    |         0    |
| ('native_always_deliberate', 'busy') |             53.8  |         0    |         0    |
| ('native_always_deliberate', 'free') |             53.8  |         0    |         0    |
| ('native_habit_only', 'busy')        |              0    |         0    |         1    |
| ('native_habit_only', 'free')        |              0    |         0    |         1    |
| ('native_soar', 'busy')              |              8.85 |         2.75 |         0.3  |
| ('native_soar', 'free')              |              6    |         0    |         0    |
