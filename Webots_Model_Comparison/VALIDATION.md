# Original validation record

Validated using Python 3.12, NumPy and real `soar-sml==9.6.5` on Linux.

- 6 connector regression tests passed. The TCP integration test starts each
  real model in its own server process, exchanges observations over sockets,
  checks baseline actions and confirms final completion telemetry is recorded.
- 18 model/scenario combinations passed (3 models × 6 standard conditions),
  checking real decision outputs, anticipation stimuli, quiet-zone configuration,
  capacity ranges/budgets and battery reflexes.
- Original model tests passed: M1 5/5, M2 4/4, M3 8/8. The original M3 habit-table
  reader emits a non-failing unclosed-file ResourceWarning; it was left unchanged.
- The supplied C source compiled in the regression harness with
  `-std=c11 -Wall -Wextra -Werror`. C assertions passed for shared checkpoints,
  before/after visibility, room-specific coverage credit, no-motion actions and
  battery accounting. The harness supplies stub Webots API functions.
- All delivered original model `.py` and `.soar` files were compared against
  the uploaded archives and are byte-for-byte unchanged.

Not validated here: compilation against an installed Webots SDK, real Webots
physics/graphics, wall clearance, the GUI/batch application lifecycle, or paper
performance outcomes. Webots is not installed in this environment. The mock
observations and stub API checks establish connector behavior, not navigation
success. Rebuild in Webots, inspect one run per model, then run a small pilot batch.

No synthetic smoke-test measurements are included as experimental results.

## Packaging checks

The GitHub version adds platform-specific socket handling and normalizes path separators in source fingerprints. The model source files are unchanged. On Linux with Python 3.12, the six bridge tests, 18 model-condition checks and the C stub harness passed. The download and offline setup modes were exercised. Windows, macOS, the hosted workflow and live Webots remain unverified.

To repeat the checks from an activated environment on Linux or macOS, run

```bash
python scripts/setup.py --check
cc -std=c11 -Wall -Wextra -Werror -Itests/stubs tests/check_controller.c -lm -o check_controller
./check_controller
```
