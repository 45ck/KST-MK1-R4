# What happens when both pivots share one energy source?

At 5 seconds, both simulated pivots have a 60° target. One reaches 57.94° with the nominal supply, 14.21° with less stored energy and −9.31° after the supply disconnects. Both axes follow the same command up to this point. They diverge when their targets separate.

This is a digital tabletop display. Two copies of the [FA-01 pivot](../bench/reference.json) share a finite energy store. Their simulated angles can drive the two straight arms of the display mesh. The depicted person's body and the mass of full-size equipment play no part in the dynamics. The display has no hardware interface.

## Reproduce

From the repository root, with Rust 1.85 or later, run these commands.

```sh
cargo test --offline --locked --release --lib rig::
cargo run --offline --locked --release -- rig nominal
cargo run --offline --locked --release -- rig limited
cargo run --offline --locked --release -- rig outage --csv > outage.csv
python integration/check_rig.py --binary target/release/kestrel
```

The final command needs Python and SciPy from [requirements.txt](../requirements.txt). If you set `CARGO_TARGET_DIR`, omit `--binary target/release/kestrel` to use the configured directory.

## Inputs and results

The [simulator](../src/rig.rs) requests three positions from the [R4 reference table](../poses/review/states.csv). Angles start at P000, with both arms down. From 1 to 3 seconds they ease into P012 (60°, 60°). From 5 to 7 seconds they move to P062 (20°, −20°). From 9 to 11 seconds they return to P000. On each ramp, the fraction of travel at normalised time $u$ is $3u^2-2u^3$. Elbow bend, side lift and registration offsets stay at zero.

| Scenario | Initial energy | Net draw in 12 s | Largest sampled tracking error | Time of that error |
| --- | ---: | ---: | ---: | ---: |
| Nominal | 108 J | 29.315 J | 11.542° | 6.2 s |
| Limited | 13.5 J | 13.499 J | 49.359° | 5.2 s |
| Outage | 108 J | 16.234 J | 83.387° | 4.7 s |

The smaller draw during the outage comes with a missed movement. The two simulated arms fall and oscillate under gravity. At 4.7 seconds their angle is −23.39° while the target is still 60°. At 7 seconds reconnection restores electrical supply. It leaves the capacitor charge and the position, speed, winding current and temperature of each axis continuous.

## Equation boundaries

All parameters below are illustrative. The equations use SI units, with angles in radians. The CSV reports angles in degrees, centres in millimetres and times in seconds.

- Each pivot uses the reference mass 0.051836 kg, centre distance 0.1329883 m and pivot inertia 0.00140704 kg·m². It maps directly to the rotor of the [existing motor model](../src/motor.rs). The rotor adds 0.0015 kg·m² to the pivot inertia. The reference gravity is 9.80665 m/s².
- The assumed stationary frame, base and both motor housings together have mass 0.45 kg and centre 0.15 m above the origin. The two pivots sit at 0.33 m. Their fore–aft and vertical centres are $-r\sin(q)$ and $0.33-r\cos(q)$. The mass-weighted centre uses all three masses. Lateral symmetry keeps the third coordinate at zero. This simplified assembly has a fixed base.
- For each axis the state contains angle $q$, angular speed $w$, current $i$ and temperature rise $T$. The same code supplies the winding resistance and heat source to both motor experiments. The extra tabletop pivot drag is $D=0.006$ N·m·s/rad. Its heat goes directly to the environment.
- Both axes see a common voltage $V_b$. Each signed request $d$ represents an ideal reversible converter. The numerical tracking law clips $(R_0 m g r \sin(q_*)/K + 8(q_*-q)-1.9w)/6$ to $[-1,1]$. Here $q_*$ is the target. This teaching model omits converter losses and switching transients.

The [single-motor study](../modelica/README.md) defines the electrical, thermal and rotor constants. The two copies share these equations.

$$
\dot q=w,\quad I\dot w=Ki-(B+D)w-mgr\sin q,\quad L\dot i=dV_b-R(T)i-Kw
$$

$$
C_T\dot T=R(T)i^2+Bw^2-GT
$$

The source is an ideal capacitor starting at 6 V with capacitance 6 F for nominal and outage, or 0.75 F for limited. Its internal series resistance is 0.15 Ω. The idle load has conductance 0.006 S. Let $V_c$ denote capacitor voltage, $I_s$ source current and $C_s$ capacitance. The coupled equations solve both requests together at each integration stage.

$$
I_s=d_1i_1+d_2i_2+0.006V_b,\qquad V_b=V_c-0.15I_s,\qquad C_s\dot V_c=-I_s
$$

In the outage run, $4\le t<7$ disconnects the source, sets both requests and the bus voltage to zero and leaves the windings in closed circuits. The source current is zero. The disconnected capacitor retains its charge. The connected equations resume exactly at 7 seconds.

## Reading the trace

Each run exports 121 samples at 0.1 s spacing. Use `right_deg` and `left_deg` for the mesh, and the two `target_*` fields for the requested pose. The `*_Nm` columns report signed electromagnetic torque. Each `*_A` column reports the corresponding winding current. Multiplying the rail voltage by the sum of those currents would omit the converter fractions and idle load.

`remaining_J` is capacitor energy. `drawn_J` is the initial energy less the remaining energy. `loss_J` accounts for supply and pivot dissipation, heat retained in the two motor models and heat transferred from them to the room. The residual subtracts this total, gravitational potential relative to rest, kinetic energy and stored magnetic energy from the net draw. The external support is fixed and therefore does no work. A small residual only checks energy accounting.

## Checks and open questions

Rust uses fourth-order Runge–Kutta with a 0.5 ms step. The switches are step boundaries. Across the three traces the maximum sampled energy residual was $1.75\times10^{-9}$ J or less. Halving the step changed the sampled fields by at most $2.11\times10^{-8}$ after division by the larger of one and the magnitude of the refined value in CSV units. The first idle second also matches the closed-form series-resistor and idle-load discharge.

The [independent SciPy check](../integration/check_rig.py) reads the desk reference and original pose table. It integrates source energy, angular momenta and accumulated dissipation directly with DOP853. That differs from Rust's capacitor voltage, speeds and thermal bookkeeping. The comparison checks 6,534 numeric entries and 363 mode labels. Maximum observed angle disagreement was below $1.89\times10^{-7}$ degrees. The checker rejects planted errors in outage mode, rail voltage, opposite-arm sign, energy loss and nonfinite temperature.

The named test `reconnection_does_not_restore_charge_or_teleport_axes` failed when reconnection was delayed by one sample. It passed with the 7-second switch. Other tests exercise shared voltage drop, centre symmetry, invalid inputs and near-depletion.

Agreement between algorithms cannot validate their assumptions. The mesh receives the resulting angles in one direction. Contact forces do not feed back into the pivots. The model excludes dynamic balance, motion of the base, structural compliance, contact pressure, human behaviour, thermal physiology, sensing delays and device behaviour near zero voltage. A new experiment would need independent position, voltage, current and temperature records before drawing conclusions about a physical display.
