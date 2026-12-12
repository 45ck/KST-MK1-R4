# A beam with a known answer

A mesh of 20 bricks predicted only a third of the expected deflection. With 640 bricks, the error fell to **0.195%**. Even the coarse calculation balanced the applied moment. Checking equilibrium alone would have missed the error.

This is a synthetic, off-body software benchmark. No dimensions or material constants come from the suit. It tests a narrow path from a parametric solid through STEP into a finite element calculation.

## Run the checks

Use Python 3.12 and install CalculiX with the `ccx` executable on your path. For a separate installation set `CCX` to the absolute path to the executable. The reference run used the Debian `calculix-ccx` 2.23 package and the Open CASCADE Python bindings below. Run these commands from the repository root inside a Python virtual environment.

```sh
python -m pip install cadquery-ocp==7.8.1.1.post1
python mechanics/check.py
python mechanics/test_check.py -v
```

The default command works in a temporary directory. To examine the generated solid, input decks, solver logs and displacements, specify a new directory. The following example changes the width parameter.

```sh
python mechanics/check.py --width-mm 24 --out output/kestrel-beam --report output/kestrel-beam/result.json
```

Use `--length-mm`, `--width-mm` and `--depth-mm` to vary the prism. The mesh schedule stays fixed. A more slender prism may fail the accuracy check.

## What the calculation tests

1. Open CASCADE generates a 120 × 12 × 6 mm prism and reads the STEP file back. It checks the solid, extents, volume and the section moment of area derived from the centroidal inertia tensor.
2. The mesher reads the imported bounds. It supports only this generated prism. The x axis follows the length, y follows the width and z follows the depth.
3. CalculiX fixes the six nodes on the x = 0 face. A linear axial traction on the free face applies a 30 N mm bending moment. Integrating it against the bilinear end-face shape functions gives two forces of +2.5 N and two of −2.5 N at the four corners. The two middle nodes have zero resultant force.
4. Each solve uses one C3D8 brick across the width and two through the depth. Only the axial count changes. The script checks all six tip nodes, net support force and the balancing support moment. It also runs the reversed load and requires the displacement sign check to fail.
5. The final error must fall below 0.3%. Errors must decrease on every refinement. The last pair must give an observed order between 1.95 and 2.05. These criteria apply to this benchmark only.

## Independent reference

Use a hypothetical elastic modulus of 10,000 N/mm² and zero Poisson ratio. This special case removes lateral contraction. With z measured from mid-depth, the small-displacement field is

```text
I = width × depth³ / 12 = 216 mm⁴
curvature = moment / (modulus × I)
u_x = curvature × x × z
u_y = 0
u_z = −curvature × x² / 2
```

The only nonzero strain component is the axial strain, equal to curvature times z. This satisfies the clamp, unloaded side faces and the specified linear end traction. The exact vertical tip displacement is −0.100000 mm. The [moment and curvature relation](https://stuff.mit.edu/afs/athena/course/other/emech/dontindex-build/full-text/emechbk_8.pdf) gives the same result.

| Bricks | Vertical tip displacement (mm) | Absolute relative error |
| ---: | ---: | ---: |
| 20 | −0.03333333 | 66.667% |
| 40 | −0.06666667 | 33.333% |
| 80 | −0.08888889 | 11.111% |
| 160 | −0.09696970 | 3.030% |
| 320 | −0.09922481 | 0.775% |
| 640 | −0.09980507 | 0.195% |

The last two errors give an observed order of 1.992, computed as log₂(previous error / final error). The [CalculiX C3D8 notes](https://www.feacluster.com/CalculiX/ccx_2.18/doc/ccx/node28.html) explain why coarse linear bricks can appear too stiff in bending.

[Saved results](reference.json) record the tested software versions and mesh data. The five tests include a second geometry that doubles the width, a reversed moment, malformed solver records and invalid inputs. They check equations and file handling. Physical material behaviour, fatigue, large rotations, contacts, arbitrary CAD geometry and wearable performance remain outside this test.
