# Project Kestrel · FA-01 bench motion

**Decision.** Time three full cycles from the first to seventh crossing in the same six-second record. Use 60 frames per second or faster. The model predicts 0.906894 seconds per ideal cycle. No physical observation is available yet.

## What could prevent a useful result?

A 51.836 g desktop model released from 5° crosses vertical 13 times without resistance. At 0.3 mN·m it crosses nine times. At 0.5 mN·m it crosses five times, leaving only two complete cycles. The three-cycle timing limit is 0.421211 mN·m at these nominal inputs. A release can start and still fail the timing test. The separate no-start threshold is 5.891985 mN·m.

The limits change with the assumed construction and release. Across the grid, the ideal period spans 0.90375–0.90999 seconds. The three-cycle resistance limit spans 0.2975–0.5647 mN·m. At 0.4 mN·m, only 48 of the 81 simulated assemblies and angles reach seven crossings. Actual pivot resistance is unknown.

| Timing method | Inside ±5% | Timing margin insufficient | Too few crossings |
|---|---:|---:|---:|
| One cycle, 30 fps | 0 | 810 | 0 |
| One cycle, 60 fps | 727 | 83 | 0 |
| Three cycles, 30 fps | 472 | 44 | 294 |
| Three cycles, 60 fps | 495 | 21 | 294 |
| Three cycles, 120 fps | 506 | 10 | 294 |

Each row reuses the same 810 deterministic cases. Counts show sensitivity to the chosen inputs. They do not estimate success probabilities. The timing margin reserves one frame of uncertainty at each end. At 30 fps a single cycle carries a ±0.0667 s allowance, larger than the nominal ±0.0453 s tolerance even when the period matches exactly. At 60 fps over three cycles, that allowance falls to ±0.0111 s per cycle.

## Method and checks

- The solver checks the SHA-256 digests of [the reference geometry](design.json) and [seven numerical examples](reference.json) before use.
- Hold geometry fixed. Multiply both nominal side masses together by 0.9, 1 or 1.1 and both cover masses together by a separately chosen factor from the same set. Assign seams 2, 3 or 4 g. Release at 4°, 5° or 6° from vertical. Test resistance of 0, 0.1, 0.2, 0.3, 0.35, 0.4, 0.42, 0.45, 0.5 and 0.6 mN·m. All ranges are assumptions.
- Treat the model as a rigid pendulum with a fixed axis, no initial push and equal constant sliding and static friction limits. Use gravity of 9.80665 m/s². For angular travel s from amplitude a in radians, the kinetic energy is K × [cos(a − s) − cos(a)] − τ × s. K is the weight times the pivot-to-mass-centre distance. At each turn the solver finds the next zero of kinetic energy, then integrates reciprocal angular speed to obtain time.
- A separate energy-integral calculation reproduces every crossing count from the seven included differential-equation cases. The largest time difference was below 0.000001 s. Increasing quadrature from 24 to 48 nodes kept every grid count unchanged. These checks share the assumed geometry and friction model.
- The test_three_cycles regression catches a deliberately defective estimator that treats direction changes as complete cycles. Five crossings must yield an inconclusive three-cycle result. The corrected estimator passes. Further assertions cover both sides of the three-cycle limit, missing samples, timing resolution and the friction sweep.

## Next measurement

Measure the completed desk model's masses and balance. Lock the predicted period before examining the three trial videos. Use one pilot recording to establish whether three cycles are observable, then retain three new independent releases with the same cycle count. Record failures and use the original timestamps. If seven crossings are unavailable, report the short run and plan a separate single-cycle trial at 60 fps or faster.

The table checks only the simulated timing tolerance. The proposed criteria also require three physical trials, repeatability within 3% of the median, axial balance within 5 mm and mass agreement within the greater of 1 g or 3%. The timing calculation does not model clock drift, camera perspective, changing friction or flex. No conclusion about a worn device follows from this off-body model.

## Reproduce

Run `python run.py` with Python 3.10 or newer and NumPy. The script writes results.json and sweep.csv. A blank period in the CSV means that the required number of cycles was unavailable. The recorded run used Python 3.12.16 and NumPy 2.3.5.
