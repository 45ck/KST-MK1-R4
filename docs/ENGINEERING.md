# Run the engineering studies

Kestrel 0.3 adds the [R5 display geometry](R5.md) and a [shared-source pivot simulation](RIG.md). Software versions and suit revisions have separate numbers. The experiments cover selected equations, simulated contacts, file conversion and playback. No model here establishes real fit, strength or protection.

## Start with Rust

Install Rust 1.85 or later, including Cargo. Run these commands in the project root. The core uses the standard library and the checked-in reference tables. It needs no registry access, C++ solver, browser or Python installation.

```sh
cargo run --release --locked --offline -- check
cargo run --release --locked --offline -- rig limited
cargo run --release --locked --offline -- turn r5 1000 2100 10 0 90
cargo run --release --locked --offline -- pendulum 0.3 0.025 5
cargo run --release --locked --offline -- motor load
cargo run --release --locked --offline -- motor brake --csv > brake.csv
cargo test --release --locked --offline
```

- **Rig** accepts `nominal`, `limited` or `outage` and optionally `--csv`. Its rows describe a stationary tabletop base with two moving arms.
- **Turn** accepts an optional revision (`r4` by default or `r5`), then opening width, opening height and horizontal shift in millimetres. Optional start and end angles are in degrees. For the example above, the display clears both endpoints and overlaps the right edge by 1.106630 mm at 12.2085°. Try the same command with a zero shift.
- **Pendulum** accepts dry resistance in mN·m, viscous damping ratio and release angle in degrees. The example gives seven crossings. Change 0.025 to 0.05. Only five crossings remain, so the three-cycle measurement is inconclusive. See the [desk study](PENDULUM.md).
- **Motor** accepts `steady`, `load` or `brake` and an optional `--voltage` argument. At 10 s the load case triples the external drag coefficient. The brake case sets the applied voltage to zero while keeping a closed circuit. The synthetic motor is separate from the suit.

### Where the display data comes from

[footprints.py](../aperture/footprints.py) reads 169,296 vertex records per historical drawing and 200,196 for R5. The six outlines contain 197 planar hull points. R5 has the same 31 extreme points as R4. The vertical span comes from the full mesh. The support of a linear projection lies on the convex hull. Rust tests each arc endpoint and each interior stationary point of each vertex projection. It accepts ascending angles within −360° to +360° spanning at most one turn.

The [Rust check](../src/turn.rs) compares all three margins and the verdict against each of the 2,000 [original mesh cases](../aperture/cases.csv). It also checks R5 against the 400 R4 rows. Python checks all 400 projections again from the full R5 mesh and sweeps all 29,892 distinct planar coordinates at 9,001 angles. It restricts identifiers to the original grid. A planted duplicate that spells zero as 0.0 must fail even when it replaces another case with the same verdict. A clean result covers the stationary, upright model projected onto a plane of zero depth. It excludes wearer motion and physical tolerances.

## Cross-check with the other tools

Use Python 3.12 on Linux for the reference workflow. Install rustfmt and Clippy with the Rust toolchain. The default runner checks formatting, lints, tests and the release binary. The remaining suites are explicit so a missing simulator produces a failure in any selected suite.

```sh
python engineering.py
python engineering.py --suite rust --suite modelica
python engineering.py --suite rig
python engineering.py --all --report output/engineering.json
```

The full run records commands, timings, standard output, errors and exit codes. Keep reports private if they contain local paths. A failed release build blocks checks that could reuse an old executable. See the [0.3 check record](checked-0.3.json) and the [historical 0.2 run](checked-run.json).

| Suite | Install or configure | What it checks |
| --- | --- | --- |
| rust | Rust 1.85.1, Cargo, rustfmt and Clippy | CLI, numerical studies, missing inputs, reference data and deliberate faults |
| python | [Python dependencies](../requirements.txt) via `python -m pip install -r requirements.txt` | R4 record integrity, failure cases, runner behaviour and footprint regeneration |
| rig | Cargo, Python dependencies and `python -m pip install PyMuPDF==1.26.6` for the PDF check | Rebuild R5, replay 752 positions, check GLB and paper scale, compare solvers, repeat 363 samples and refine the first contact |
| viewer-data | Python dependencies and Cargo | All Rust chart samples and a fresh, byte-identical HTML build |
| modelica | [OpenModelica](../modelica/README.md) and its simulation toolchain. Set `OMC` if needed | IDA against Rust RK4 on 6,003 states, seven fields each |
| mechanics | [Open CASCADE and CalculiX](../mechanics/README.md). Set `CCX` if needed | STEP export and import, then six mesh refinements on a synthetic beam |
| chrono | [PyChrono 9.0.1](../chrono/README.md). Set `PYCHRONO_PYTHON` to the interpreter or launcher for its environment | Free swing and first bounce compared with analytic references |
| formal | [Java and TLC](../formal/README.md), Node.js 24. Set `TLA2TOOLS_JAR` to the pinned jar | TLA+ invariants, conditional progress and agreement with the JavaScript timeline |
| hdl | [Icarus Verilog 12](../hdl/README.md), vvp and Node.js 24 | Clocked SystemVerilog timeline against the JavaScript event model |
| browser | Playwright 1.62, Chromium with SwiftShader. Set `CHROMIUM` to the executable | Offline use, charts, timeline, both renderers and forced WebGL loss |

Run the instructions on the linked pages first to install optional tools. The original [Python replay](REPLAY.md) also rebuilds the longer geometry studies. It writes into a working copy. The engineering runner checks the released records without refitting the geometry.

## Follow the evidence

**Rendering.** The offline viewer uses WebGL when available and falls back to a CPU renderer if the context fails. Append `?gpu=0` to the file URL to request CPU rendering or `?gpu=1` to request WebGL even for a software graphics driver. The test compares masks and colours after position, revision and layer changes. It uses SwiftShader, so hardware frame rate remains unmeasured.

**Motion.** The Rust and Chrono studies share a passive pivot reference. The recorded tests found that a correct first rebound velocity could coexist with an incorrect apex. The beam study also showed that an apparently balanced coarse mesh can underestimate displacement. Each example has a regression test.

**Timing.** The TLA+ and SystemVerilog checks cover the 1,200-frame linkage replay. Both use the same 22 input classes. They do not verify the motor chart, physical electronics or real-time control. Progress assumes valid frames arrive and the user eventually resets a fault.

**Dependencies.** There is no first-party C++ in this release. Python bindings to FCL, Open CASCADE Manifold and Chrono use existing native engines. OpenModelica generates simulation code, and CalculiX runs as a separate executable. Their implementation languages and licences are independent of this repository.

## Refresh after an intentional model change

Run `python aperture/footprints.py --write` only if the source meshes changed. To refresh the nominal motor traces and viewer, run the following from the root with the default Cargo target directory.

```sh
cargo build --release --locked --offline
python viewer/motor_data.py --binary target/release/kestrel --write
python viewer/build.py
python viewer/build.py --check
python engineering.py --all --report output/engineering.json
```

Inspect changed pairs, maxima, residuals and charts before accepting an updated reference. The next measurements are independent off-body observations of the passive pivot, motor and beam. The [observations workflow](../observations/README.md) reports missing data separately from any numerical comparison. The [R5 study](R5.md) records the remaining motion problems.
