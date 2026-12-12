# Desktop dynamics in Project Chrono

How closely does a constrained rigid body follow the existing R4 pendulum calculation? Can a test miss a wrong rebound even when the first velocity ratio looks right?

[check.py](check.py) runs two independent, headless simulations through the Python bindings to Project Chrono. The engine is a prebuilt C++ dependency. No C++ build, display or GPU is required. The inputs describe idealised bench models. No hardware measurements entered either test.

## Replay

Use the [conda-forge package](https://anaconda.org/conda-forge/pychrono) in a separate environment. The recorded run used CPython 3.12.16 on Linux x86-64 with the core shared libraries from the following package builds. The commands start in the repository root.

```sh
conda create -n kst-chrono --override-channels -c conda-forge python=3.12 \
    pychrono=9.0.1=py312h754de07_4 chrono=9.0.1=py312h14c7f5c_4
conda run -n kst-chrono python chrono/check.py
conda run -n kst-chrono python chrono/check.py --json
```

Use the first command only on Linux x86-64. On other platforms first check for available builds. Keep the engine version fixed when comparing the negative controls. The checks run single-threaded, use the Bullet collision backend, non-smooth contact (NSC) and projected successive over-relaxation. The script restores collision defaults after shape creation. Run it in its own process.

[results.json](results.json) is an example report. The executable computes acceptance using the physical equations, time-step limits and [R4 input file](../bench/reference.json). It never reads this example report. A missing package, unexpected solver behaviour or undetected fault produces a nonzero exit status.

## Free pivot

The model has a fixed base, a revolute joint and a rigid body. The pivot axis is perpendicular to the plane of motion. The rigid body uses the R4 total mass, centre offset and pivot inertia. For the unused body axes we assign the same central inertia. Gravity is 9.80665 m/s². The release angle is 5°. This comparison covers the unresisted R4 case.

The parallel-axis relation gives the required central inertia `I_center = I_pivot − m d²`. The analytic period follows from the arithmetic–geometric mean (AGM).

```text
T = 2π sqrt(I_pivot / (m g d)) / AGM(1, cos(angle / 2))
```

Linear interpolation locates each crossing of the vertical. The first and thirteenth crossings span six complete cycles. All four runs reproduced the 13 crossings in the six-second reference. The analytic period is 0.906894282 s.

| Step (ms) | Period (s) | Absolute period error (µs) | Max crossing error (ms) | Max energy drift |
| ---: | ---: | ---: | ---: | ---: |
| 2.00 | 0.906887235 | 7.047 | 1.044 | 0.698% |
| 1.00 | 0.906892520 | 1.762 | 0.511 | 0.348% |
| 0.50 | 0.906893842 | 0.440 | 0.253 | 0.174% |
| 0.25 | 0.906894172 | 0.110 | 0.126 | 0.087% |

The replay requires a period error below 10 µs, crossing errors within one step, energy drift below 0.8% and radius drift below 0.11 µm. Period, crossing and energy errors must decrease with each halving. Deliberately assigning the pivot inertia at the centre counts the offset twice. The period check rejects this change.

## Desktop bounce

A 10 mm radius sphere starts 100 mm above a fixed level table. Both surfaces have zero friction. For gravitational acceleration `g`, initial clearance `h` and restitution coefficient `e`, the expected arrival time is `sqrt(2 h / g)` and the rebound height is `e² h`. The simulation runs to the first apex, which occurs when upward motion ends. It checks for contact when velocity reverses and records how far the numeric position sinks into the table.

| Restitution | Predicted apex (mm) | Simulated at 0.25 ms (mm) |
| ---: | ---: | ---: |
| 0.25 | 6.250 | 6.196 |
| 0.50 | 25.000 | 24.974 |
| 0.75 | 56.250 | 56.242 |

The checks cover all three coefficients at each of the four step sizes. They require arrival within two steps, a velocity ratio error below 0.00001 and sink within one step of travel at the predicted impact speed. Apex error must be below two such steps and below 1 mm, tightened to 0.1 mm at 0.25 ms. These are numerical regression limits. Contact errors depend on where the collision falls within a step. They do not decrease monotonically.

**A velocity check alone missed a wrong rebound.** At 1 ms and restitution 0.25, setting the maximum numerical penetration recovery speed to 0.6 m/s produced a first velocity ratio of 0.25 to eight decimal places. The sphere still overlapped the table. Later contact resolution lifted the apex to 18.037 mm, well above 6.250 mm. The apex test rejects that run. Setting the recovery speed to zero isolates the first bounce and gives 5.474 mm at the same step, with 0.969 mm of numerical sink. This choice applies only to this short example. It leaves persistent contact and settling untested.

Both comparisons exercise the equations and solver settings. They establish no measured material properties, performance under load or suitability for human use.
