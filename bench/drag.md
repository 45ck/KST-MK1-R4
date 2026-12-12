# Could drag change the answer?

**Yes, in this model.** The nominal FA-01 desk pendulum starts at 5°. Keep dry resistance fixed at 0.3 mN·m. Adding speed-dependent drag changes how many times the model crosses vertical in six seconds.

| Assumed viscous damping ratio | Crossings | Mean of first three cycles |
|---|---:|---:|
| 0% | 9 | 0.91133 s |
| 1% | 8 | 0.91543 s |
| 2.5% | 7 | 0.93661 s |
| 5% | 5 | Insufficient crossings |
| 7.5% | 5 | Insufficient crossings |

In the last two cases the assembly moves, but the proposed measurement cannot finish. A high frame rate cannot recover cycles that never occur. The ratio is a fraction of critical viscous damping for the linearised pendulum. It is an assumed scenario input. No loss per cycle has been measured.

Measure the peak angle after each half swing as well as crossing times during a pilot. Compare observed amplitudes and timestamps with both laws. Reserve subsequent runs for checking any fitted parameters. A single cycle time cannot uniquely identify dry and speed-dependent resistance.

## Numerical checks

Run `python -B drag.py` with SciPy and NumPy in the bench folder. The script writes drag.csv with 40 combinations of dry resistance and viscous ratio. It uses the same geometry as run.py. The independent DOP853 time integration restarts at each turn and checks whether gravity can restart motion. The restoring torque is −K sin θ. During sliding, the resistive torque is −τ sign ω − cω with c = 2ζ√(KI), where I is rotational inertia, K is weight times mass-centre distance and ζ is the viscous ratio.

All eight zero-viscosity cases agreed with the energy calculation on crossing counts and times to within one microsecond. Reducing the maximum integration step from 55 to 25 milliseconds preserved all 40 crossing counts and kept timing changes below one microsecond. The replay used SciPy 1.17.0. Both laws remain uncalibrated. The model counts mathematical crossings, including late swings that a camera might not resolve.
