# Does a slower motor run cooler?

**The load step slows the simulated motor and increases its temperature rise.** In this example the heavier load demands more current. Extra winding losses outweigh the fall in internal drag losses. Speed alone is a poor proxy for motor temperature.

This is a hypothetical DC motor and inertial load on a desk. It has no connection to hardware. The constants are illustrative. They do not describe Kestrel’s joints or predict a wearable system’s performance.

## Reproduce the comparison

From the repository root, run the Rust implementation with the standard library alone.

```sh
cargo build --locked
cargo test --locked --lib motor::
cargo run --locked -- motor steady
cargo run --locked -- motor brake
cargo run --locked -- motor load
cargo run --locked -- motor load --voltage 3 --csv > motor.csv
```

The defaults are a steady 6 V input and a 20 s run. The command accepts initial voltages from −12 to 12 V for numerical exploration. Zero tests the rest state. A negative input reverses the current and motion. The CSV contains time in seconds, signed current and speed, temperature rise over ambient, three energy integrals and the balance error.

To run both implementations, install OpenModelica with its simulation runtime and a working C toolchain. The model uses built-in Modelica types. With Python 3.10+ and `omc` on your path, run the following command after `cargo build --locked`.

```sh
python modelica/check.py
```

For nonstandard paths, use `--binary /path/to/kestrel` and `--omc /path/to/omc`. The script runs [run.mos](run.mos) in a temporary directory and prints a JSON report. It selects GCC on Linux if Clang is missing and GCC is available. No third-party Python packages are required.

## Results at 20 seconds

All cases start at rest with zero current and no temperature rise. They use the same 6 V input and nominal load until 10 s.

| Case | Change at 10 s | Speed (rad/s) | Current (A) | Rise (K) | Input (J) | Load work (J) | Room heat (J) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| steady | None | 73.778545 | 1.310720 | 7.444244 | 166.173367 | 51.446687 | 21.278936 |
| brake | Drive voltage falls to zero | 0.000396 | −0.000009 | 3.772784 | 87.381627 | 25.305784 | 16.802439 |
| load | External viscous drag triples | 47.166771 | 1.885267 | 9.461692 | 199.100708 | 60.090859 | 23.729930 |

In the brake case, the ideal voltage source still closes the circuit. The spinning rotor induces reverse current. Source energy stays constant after 10 s as stored energy dissipates. Opening the circuit would require different equations.

## Physical model

[The Rust solver](../src/motor.rs) and [the Modelica equations](KestrelBench.mo) use the same assumptions. The electrical and mechanical terms follow the [University of Michigan motor model](https://ctms.engin.umich.edu/CTMS/index.php?example=MotorSpeed&section=SystemModeling). The thermal extension uses one heat capacity and a conductance to a fixed room, as in the [Modelica heat transfer components](https://doc.modelica.org/Modelica%204.0.0/Resources/helpWSM/Modelica/Modelica.Thermal.HeatTransfer.Components.html).

Let $i$ denote current, $\omega$ angular speed and $\theta$ temperature rise. The torque constant and the back EMF constant share the numerical value $k$ in SI units.

$$
\begin{aligned}
R(\theta) &= R_0(1+\alpha\theta) \\
L\dot{i} &= V-R(\theta)i-k\omega \\
J\dot{\omega} &= ki-(b+d)\omega \\
C\dot{\theta} &= R(\theta)i^2+b\omega^2-G\theta
\end{aligned}
$$

| Quantity | Assumption |
| --- | --- |
| Winding resistance and temperature coefficient | $R_0=2$ Ω and $\alpha=0.003$ per K |
| Inductance and motor constant | $L=0.04$ H and $k=0.045$ N m/A or V s/rad |
| Rotor and attached inertia | $J=0.0015$ kg m² |
| Internal drag and external load | $b=0.0003$ and initial $d=0.0005$ N m s/rad |
| Heat capacity and conductance | $C=12$ J/K and $G=0.25$ W/K |

The motor retains magnetic, kinetic and thermal energy. Internal drag heats the motor. Work on the external load leaves the system. Each implementation integrates source power, load power and heat exported to the room. The residual in joules should remain near zero.

$$
\epsilon = \int_0^t (Vi-d\omega^2-G\theta)\,dt - \tfrac12 Li^2-\tfrac12 J\omega^2-C\theta
$$

## Checks and limits

- Rust advances the six states with fourth-order Runge–Kutta at 0.5 ms. The two phases meet exactly at 10 s. Halving the step checks convergence. With temperature feedback disabled, the two real poles of the linear motor give an independent current and speed reference. For each value, divide the absolute difference by the larger of one and the reference magnitude in SI units. Both checks require that scaled difference to stay within $2 \times 10^{-8}$. The energy check allows $10^{-7}$ J at each 10 ms sample.
- OpenModelica uses IDA at a requested tolerance of $10^{-10}$. The cross-check compares 2,001 samples per case on the same 10 ms grid, including the switching instant and both endpoints. Each of seven fields must agree within $10^{-6}$ in its listed SI unit. Each energy residual must also be within $10^{-6}$ J of zero.
- The Rust tests show how a reversed speed can pass energy accounting and fail the independent reference. They also check a missing work term, voltage reversal, zero input, step timing, monotonic exported energy, malformed inputs and CSV length. Python rejects a missing sample, a repeated time, a nonfinite speed and an erased work value.

On Linux with Rust 1.85.1 and OpenModelica 1.28.0-dev.beta.1.19, all 42,021 scalar comparisons passed. The largest speed difference was $4.90 \times 10^{-8}$ rad/s. The largest difference in rise was $5.08 \times 10^{-9}$ K. The peak absolute Rust energy residual was $3.06 \times 10^{-9}$ J.

Both solvers can agree on the same incorrect assumptions. The example omits switching electronics, current limits, supply sag, magnetic saturation, spatial temperature gradients and changing ambient conditions. Hardware validation would require independently measured parameters and separate time histories of current, speed, load and temperature. This experiment supplies no measured values.
