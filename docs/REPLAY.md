# Run the Kestrel studies

For the Rust core and cross-tool checks, see [Run the engineering studies](ENGINEERING.md).

## Explore the model

Download the [source archive](https://github.com/45ck/KST-MK1-R4/archive/refs/heads/main.zip) and extract it. Open `Kestrel-Lab.html` in a desktop browser. The motion comparison covers five historical drawings, 112 shared positions and two extra examples. Select **R5 rig** to see the latest model and three motion traces. No server or account is required.

The historical viewer uses a 0.05 mm drawing grid. The R5 rig uses 32-bit coordinates in millimetres. The tests use the original floating-point coordinates. The colours refer to groups. They cannot indicate penetration depth. The [R5 GLB](../assets/Kestrel-HX-R5.glb) uses metres and Y up. The [input meshes](../fit/) use millimetres and Z up.

## Check saved results

Run commands from the repository root. The reference environment used Linux, Python 3.12, NumPy 2.3.5, SciPy 1.17.0 and python-fcl 0.7.0.11. The collision library is a native dependency. The following commands use a POSIX shell.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python verify.py
python -m unittest discover -s tests -v
```

The verifier checks the stored group identities, counters, input hashes and known failures. It does not rerun the entire solver. Keep Python assertions enabled. The tests also reject altered records to exercise the failure paths.

## Recompute the original through R4 experiments

Use a working copy. The study scripts write their tables and summaries alongside their inputs. Install Node.js for the JavaScript calculations. The recorded environment used Node.js 24.24.0 with no npm packages.

```sh
python replay.py
```

This reruns the strict reference test and all four neutral revisions, the matched-pose checks, the J114 experiment, the doorway study, the passive joint, the timing and energy models and the R4 model decoder. It checks the stored pose tables.

To rerun the optimisation and regenerate the arm, alignment, shoulder and mixed-position tables first, run the longer command.

```sh
python replay.py --all
```

The order matters. R1 and R2 use the alternative drawings produced by `fit/reshape.py` and `fit/affine.py`. R3 uses the selected group changes. R4 replays the C067 counterexample from the challenge data. Solver and collision-library versions can affect exact choices. For a changed result, compare group IDs and coordinates before updating the expected values.

## Test R5

Install the [rig dependencies](ENGINEERING.md) and run `python engineering.py --suite rig`. The [R5 record](R5.md) describes exact comparisons and separate regeneration commands. The legacy replay above preserves the earlier tests.

## Regenerate the public files

```sh
python glb/build_r4.py
python glb/check_r4.py
python glb/build_r4.py --r5
python glb/check_r4.py --r5
python viewer/build.py
```

The GLB reader checks each vertex, mesh name, triangle order, colour and normal. It deliberately changes one vertex by 1 mm and confirms the check fails. To verify the import independently, use Blender 4.3.2.

```sh
blender -b --factory-startup -t 1 --python-exit-code 1 -P glb/import_check_r4.py -- --r5
```

## Check the browser controls

Playwright is optional. With Chromium on your path, run the following commands. Set the two environment variables to the browser executable if it has a different name.

```sh
python -m pip install playwright==1.62.0
export CHROMIUM="$(command -v chromium)"
export CHROME_BIN="$CHROMIUM"
python viewer/test_view.py
python control/ui.py
python viewer/test_motor.py
python viewer/test_rig.py
python viewer/test_webgl.py
python docs/overview.py
```

The first test checks the motion lab at five viewport widths. The second checks the timeline, abstract joint diagram and energy calculator at four widths. The last command draws the README illustration from the actual R4 mesh. Browser emulation leaves physical touch and usability untested.
