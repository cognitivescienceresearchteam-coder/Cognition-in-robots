# M2 CLARION-in-Soar: analysis of grid_seeds_1-200.csv

## 1. The three effects

| Effect | M2 mean [95% CI] | d_z | p | M1 mean [95% CI] |
|---|---|---|---|---|
| H1b anticipation | 0.177 [0.127, 0.228] | 0.48 | < .001 | 0.198 [0.156, 0.242] |
| H2 shift | 0.180 [0.155, 0.205] | 0.99 | < .001 | 0.171 [0.145, 0.195] |
| H3 capacity | 0.300 [0.268, 0.332] | 1.30 | < .001 | 0.269 [0.239, 0.298] |

## 2. Equivalence with M1 (H5): 20 of 24 tests pass

| Condition | Measure | M1 | M2 | 90% CI of M2 - M1 | Bounds | p (TOST) | Equivalent |
|---|---|---|---|---|---|---|---|
| anticipation/anticipation | lapse_rate | 0.347 | 0.326 | [-0.046, 0.003] | [-0.047, 0.047] | 0.048 | yes |
| anticipation/anticipation | room_c_cleaned_pct | 11.650 | 10.638 | [-3.877, 1.853] | [-4.976, 4.976] | 0.012 | yes |
| anticipation/anticipation | steps | 208.265 | 199.675 | [-19.794, 2.614] | [-20.613, 20.613] | 0.039 | yes |
| anticipation/anticipation | planning_calls | 41.375 | 39.640 | [-3.474, 0.004] | [-3.255, 3.255] | 0.075 | no |
| anticipation/constant | lapse_rate | 0.331 | 0.315 | [-0.041, 0.009] | [-0.044, 0.044] | 0.034 | yes |
| anticipation/constant | room_c_cleaned_pct | 4.984 | 4.534 | [-1.514, 0.614] | [-2.119, 2.119] | 0.005 | yes |
| anticipation/constant | steps | 184.490 | 180.500 | [-8.175, 0.195] | [-8.409, 8.409] | 0.041 | yes |
| anticipation/constant | planning_calls | 38.110 | 37.245 | [-1.678, -0.052] | [-1.525, 1.525] | 0.091 | no |
| capacity/busy | lapse_rate | 0.358 | 0.374 | [-0.007, 0.037] | [-0.040, 0.040] | 0.032 | yes |
| capacity/busy | room_c_cleaned_pct | 10.305 | 11.002 | [-1.912, 3.307] | [-4.353, 4.353] | 0.011 | yes |
| capacity/busy | steps | 203.185 | 202.835 | [-11.525, 10.825] | [-19.601, 19.601] | 0.002 | yes |
| capacity/busy | planning_calls | 38.085 | 37.445 | [-2.277, 0.997] | [-2.900, 2.900] | 0.012 | yes |
| capacity/free | lapse_rate | 0.234 | 0.226 | [-0.031, 0.015] | [-0.043, 0.043] | 0.006 | yes |
| capacity/free | room_c_cleaned_pct | 1.776 | 2.071 | [-0.293, 0.882] | [-1.040, 1.040] | 0.019 | yes |
| capacity/free | steps | 170.095 | 169.085 | [-3.066, 1.046] | [-4.848, 4.848] | 0.001 | yes |
| capacity/free | planning_calls | 41.660 | 41.165 | [-1.059, 0.069] | [-1.129, 1.129] | 0.032 | yes |
| shift/free | lapse_rate | 0.174 | 0.165 | [-0.028, 0.010] | [-0.040, 0.040] | 0.005 | yes |
| shift/free | room_c_cleaned_pct | 0.772 | 0.887 | [-0.213, 0.444] | [-0.548, 0.548] | 0.015 | yes |
| shift/free | steps | 164.555 | 163.320 | [-2.691, 0.221] | [-3.959, 3.959] | 0.001 | yes |
| shift/free | planning_calls | 44.710 | 44.570 | [-0.599, 0.319] | [-0.963, 0.963] | 0.002 | yes |
| shift/quiet | lapse_rate | 0.345 | 0.345 | [-0.025, 0.024] | [-0.043, 0.043] | 0.002 | yes |
| shift/quiet | room_c_cleaned_pct | 10.410 | 13.351 | [-0.205, 6.085] | [-5.148, 5.148] | 0.124 | no |
| shift/quiet | steps | 255.305 | 268.510 | [-3.029, 29.439] | [-28.964, 28.964] | 0.055 | no |
| shift/quiet | planning_calls | 56.240 | 58.220 | [-0.688, 4.648] | [-4.649, 4.649] | 0.050 | yes |

## 3. Exploratory variants (not in the protocol)

| Variant | Mean lapse | H1b [95% CI] | H2 [95% CI] | H3 [95% CI] | Steps | Planning calls | Equivalent to M1 |
|---|---|---|---|---|---|---|---|
| M2_A1_fixed_drives | 0.238 | 0.000 [0.000, 0.000] | 0.008 [-0.012, 0.029] | 0.300 [0.268, 0.331] | 183 | 43.3 |  |
| M2_A2_no_cost | 0.134 | 0.042 [0.023, 0.065] | 0.080 [0.059, 0.101] | 0.290 [0.258, 0.321] | 175 | 49.1 |  |
| M2_habit_only | 0.994 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 337 | 0.0 |  |
| M2_plan_only | 0.000 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 167 | 56.5 |  |
| clarion_in_soar_mlp | 0.296 | 0.172 [0.122, 0.222] | 0.173 [0.147, 0.198] | 0.293 [0.260, 0.325] | 197 | 43.1 | 22 of 24 |
