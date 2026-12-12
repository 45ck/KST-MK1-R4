# FA-01 desk pendulum

**Will six seconds of motion give us three complete cycles?** At the default settings the pendulum crosses vertical seven times. Doubling only the assumed damping ratio leaves five crossings, so the three-cycle measurement becomes inconclusive.

Run these commands from the repository root.

```sh
cargo run --offline -- pendulum
cargo run --offline -- pendulum 0.3 0.05 5
cargo test --offline --lib pendulum
cargo run --offline --release -- check
```

Supply positional inputs from left to right. The limits define the input range of this numerical experiment. No hardware tolerances have been measured.

| Input | Unit | Default | Accepted range |
| --- | --- | ---: | ---: |
| Dry resistance | mN·m | 0.3 | 0–20 |
| Damping ratio | Fraction of critical damping at small angles | 0.025 | 0–0.1 |
| Release angle | Degrees from vertical | 5 | 1–15 |

| Example | Crossings | Mean of three cycles | Time to rest |
| --- | ---: | ---: | ---: |
| Default | 7 | 0.936606 s | 3.174088 s |
| Damping ratio 0.05 | 5 | Inconclusive | 2.723159 s |

The mean uses the elapsed time between the first and seventh crossings divided by three. Each pair of consecutive crossings spans half a cycle. The output also lists crossing times, dissipated energy and the maximum energy balance error. Rest at zero seconds means that static resistance prevented motion.

## How Rust calculates motion

The [solver](../src/pendulum.rs) uses the symmetric part pairs from the [desk geometry](../bench/design.json) and rounded masses from the [reference](../bench/reference.json). The nominal rotational inertia is 0.00140704 kg·m². The coefficient of the gravitational torque is 0.06760295 N·m.

During each sliding interval the equation is

```text
I θ″ = −K sin(θ) − τ sign(θ′) − c θ′
c = 2 ζ √(K I)
```

Here I is the rotational inertia, K the gravity coefficient, τ the dry torque magnitude, ζ the damping ratio and c the viscous coefficient. The pendulum starts at rest. A fourth-order Runge–Kutta step advances the solution by at most 1 ms. The solver locates turns and centre crossings by bisection. At a turn it compares the restoring torque against the same dry resistance used during sliding. It restarts motion only if the restoring torque exceeds that limit by more than 10⁻¹⁴ N·m.

To separate a grazing touch from a crossing, the reported crossing speed must exceed 2 × 10⁻⁶ rad/s. Very slow crossings near a threshold may be omitted. At every accepted step the solver checks that mechanical energy decreases or stays constant, accumulated loss never falls, and the sum stays within 10⁻¹¹ J of the initial energy. Those checks allow for floating-point error.

## What was compared

The Rust executable embeds both saved CSV tables for verification. The interactive command calculates each trajectory from its inputs. To regenerate the tables, run `python bench/run.py` and `python bench/drag.py` in the [Python environment](REPLAY.md), then rebuild with Cargo.

| Reference | Cases | Comparison |
| --- | ---: | --- |
| [Energy quadrature](../bench/sweep.csv) | 810 | Grid identity, crossing counts, ideal periods, one- and three-cycle means when available, and six timing classifications per row |
| [SciPy DOP853](../bench/drag.csv) | 40 | Grid identity, viscous coefficients, crossing counts, three-cycle means when available, and timing classification at 60 fps |

The grids overlap in eight nominal cases. A Linux run with Rust 1.85.1 matched every stored count and timing classification. The largest observed period difference was 2.214 × 10⁻¹¹ s. The permitted difference is 10⁻⁷ s. All three methods share modelling assumptions, so this comparison establishes numerical agreement only.

The tests also halve the time step in nine scenarios and check a frictionless case against a small-amplitude series. A deliberate defect used crossing number four to end the third cycle. The test `no_invented_cycles_when_only_five_crossings` failed because the faulty code returned a mean with only five crossings. It passed with the seventh-crossing rule.

The next independent evidence would be measured crossing times and peak angles from a passive tabletop model. See the [measurement plan](../bench/summary.md#next-measurement). This calculation does not predict the behaviour of a wearable device.
