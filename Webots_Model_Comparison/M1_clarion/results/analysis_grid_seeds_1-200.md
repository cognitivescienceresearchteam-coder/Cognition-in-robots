# M1 CLARION: analysis of grid_seeds_1-200.csv

## Confirmatory tests, variant `clarion`

| Test | What | n seeds | Mean difference [95% CI] | d_z | p | p (Holm) | Supported |
|---|---|---|---|---|---|---|---|
| H1a | lapse after - before door (anticipation) | 200 | 0.095 [0.041, 0.148] | 0.25 | < .001 | < .001 | yes |
| H1b | anticipation effect (H1a, anticipation - constant) | 200 | 0.198 [0.156, 0.242] | 0.63 | < .001 | < .001 | yes |
| H2 | motivational shift (after room A, quiet - free) | 200 | 0.171 [0.146, 0.195] | 0.95 | < .001 | < .001 | yes |
| H3 | capacity (while busy, busy - free) | 200 | 0.269 [0.239, 0.299] | 1.24 | < .001 | < .001 | yes |

## Manipulation checks (did each manipulation change the model's internal state?)

- Explicitness before minus after the door (anticipation): 0.225 [0.200, 0.249]
- Achievement deficit entering room B, quiet minus free: -0.386 [-0.392, -0.380]

## Condition means

|                                  |   lapse_rate |   lapse_approach |   lapse_past |   lapse_busy |   p_explicit_approach |   p_explicit_past |   deficit_entering_B |   room_c_cleaned_pct |   steps |   planning_calls |   quiet_violations |
|:---------------------------------|-------------:|-----------------:|-------------:|-------------:|----------------------:|------------------:|---------------------:|---------------------:|--------:|-----------------:|-------------------:|
| ('anticipation', 'anticipation') |        0.347 |            0.226 |        0.321 |      nan     |                 0.728 |             0.503 |                0.7   |               11.65  | 208.265 |           41.375 |              0     |
| ('anticipation', 'constant')     |        0.331 |            0.328 |        0.225 |      nan     |                 0.615 |             0.623 |                0.7   |                4.984 | 184.49  |           38.11  |              0     |
| ('capacity', 'busy')             |        0.358 |            0.407 |        0.293 |        0.392 |                 0.5   |             0.498 |                0.7   |               10.305 | 203.185 |           38.085 |              0     |
| ('capacity', 'free')             |        0.234 |            0.138 |        0.072 |        0.124 |                 0.851 |             0.855 |                0.7   |                1.776 | 170.095 |           41.66  |              0     |
| ('shift', 'free')                |        0.174 |            0.163 |        0.107 |      nan     |                 0.797 |             0.791 |                0.765 |                0.772 | 164.555 |           44.71  |              0     |
| ('shift', 'quiet')               |        0.345 |            0.448 |        0.299 |      nan     |                 0.507 |             0.544 |                0.38  |               10.41  | 255.305 |           56.24  |              6.385 |

## Every variant in the file (exploratory, uncorrected)

| Variant | Mean lapse | H1b [95% CI] | H2 [95% CI] | H3 [95% CI] | Steps | Planning calls |
|---|---|---|---|---|---|---|
| A1_fixed_drives | 0.243 | 0.000 [0.000, 0.000] | 0.002 [-0.019, 0.022] | 0.269 [0.239, 0.299] | 184 | 43.8 |
| A2_no_cost | 0.136 | 0.034 [0.018, 0.053] | 0.057 [0.036, 0.077] | 0.270 [0.240, 0.300] | 175 | 49.1 |
| A3_fixed_p25 | 0.609 | 0.007 [0.002, 0.012] | -0.011 [-0.040, 0.018] | 0.305 [0.275, 0.336] | 367 | 35.3 |
| A3_fixed_p50 | 0.377 | -0.000 [-0.003, 0.003] | -0.012 [-0.037, 0.013] | 0.308 [0.276, 0.339] | 202 | 35.9 |
| A3_fixed_p75 | 0.205 | 0.000 [0.000, 0.000] | -0.001 [-0.025, 0.024] | 0.298 [0.267, 0.330] | 175 | 43.7 |
| A4_random_explicitness | 0.378 | 0.000 [-0.001, 0.002] | 0.002 [-0.023, 0.027] | 0.293 [0.262, 0.323] | 205 | 36.5 |
| A5_no_goal_persistence | 0.298 | 0.177 [0.136, 0.220] | 0.184 [0.161, 0.206] | 0.269 [0.241, 0.297] | 265 | 56.9 |
| clarion | 0.299 | 0.198 [0.156, 0.242] | 0.171 [0.146, 0.195] | 0.269 [0.240, 0.299] | 198 | 43.4 |
| clarion_habit_only | 0.992 | 0.000 [0.000, 0.000] | -0.003 [-0.012, 0.005] | 0.000 [0.000, 0.000] | 336 | 0.0 |
| clarion_plan_only | 0.000 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 167 | 56.5 |
