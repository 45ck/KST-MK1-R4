# Project Kestrel · Display silhouette

**A single angle can conceal a collision.** In a 1,000 × 2,100 mm rectangle, the centred display keeps 8.89 mm of space at its closest side during a 0–90° turn. Shift the rotation axis 10 mm right and the display clips the right edge by 1.11 mm near 12.21°. Both end positions still clear.

The original, large, linked, stable and review files each span 960.00 mm wide, 629.74 mm deep and 2,034.00 mm high. Their detailed profiles vary but all five give the following limiting gaps with the model’s vertical axis centred in the opening. Negative gaps indicate overlap.

| Opening, mm | Yaw | Closest side gap, mm | Top gap, mm |
|---|---|---:|---:|
| 950 × 2,100 | 0° | −5.00 | 66 |
| 950 × 2,100 | 15° | −15.98 | 66 |
| 950 × 2,100 | 45° | 43.49 | 66 |
| 950 × 2,100 | Full 0–90° turn | −16.11 | 66 |
| 1,000 × 2,000 | Full 0–90° turn | 8.89 | −34 |
| 1,050 × 2,100 | Full 0–90° turn | 33.89 | 66 |

At 15° the original profile is only 930.78 mm wide, but the pivot lies off-centre in that profile. Comparing width alone would give a false pass in the 950 mm case. A continuous quarter-turn requires a width of 982.21 mm just to touch the limiting side when the pivot is centred. A fixed 5.55 mm shift to the left reduces this geometric threshold to 971.11 mm. Neither figure includes a tolerance allowance.

## What was checked

Each file contributes 56,432 triangles. The bottom sits at the zero height datum. An orthographic projection maps each vertex to horizontal position x cos θ − y sin θ + d, where d is a fixed shift of the original XY origin and positive means right. The vertical coordinate stays fixed. The exact horizontal extremes of each triangle lie at its vertices. For a full turn, the calculation checks the angle endpoints and every interior stationary point of each vertex projection.

The 2,000 cases combine five files, four rectangular openings, five shifts (−25, −10, 0, 10 and 25 mm), 19 static angles in 5° increments and one continuous sweep. Of these, 1,260 cleared and 740 overlapped. The cases include repeated geometry and dependent angles. These counts are not probabilities.

This test measures a rigid display’s projected outline. The aperture has zero depth. There is no moving person, joint motion, contact, tilt, base clearance or physical assembly. It does not establish that the object could travel through a real doorway. A future test could compare measured outlines of a scale display against the same projections at 0°, 12.21°, 45° and 90°.

## Reproduce

With the five adjacent fit/*.npz files, run `python run.py` and `python -B test_aperture.py` in this folder. The calculation uses NumPy. Tests additionally require SciPy. Input hashes are in results.json. Five tests passed. Separate convex-hull projections at 9,001 angles per file matched the continuous limits within the theoretical sampling allowance. Two deliberate defects checked only projected width or turn endpoints. Each yielded a false clearance and failed its regression before the correct method passed.
