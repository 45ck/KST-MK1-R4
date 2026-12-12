# R5 tabletop display at 1:10

[Print the three-page PDF](Kestrel-Tabletop.pdf) on A4 card in portrait orientation. Select **Actual size** or **100%**. Disable shrinking, fit-to-page and borderless enlargement. Use a printer that can reach within 10 mm of every edge. Print one side only.

This is an unbuilt paper model. The numbers below are projections of the digital reference. There are no observations of printed or assembled cards.

## Compare two views

1. Check the two 50 mm rulers on each sheet. Record their actual length. A discrepancy over 0.25 mm is a suggested reason to reprint. Smaller errors can still change a near-zero result.
2. Trim the three outside rectangles. Remove the centre window from sheet 03 along the centre of the orange line. Measure its actual width and height. Keep the two printed images intact.
3. Lay the gauge on card A. Align the bottom of the opening with the floor line and match both pairs of teal axis marks. Repeat on card B. Reset and repeat with each card's teal marks aligned to the orange marks on the gauge. That moves the image 5 mm to the right.
4. Record the narrowest right gap on sheet 03. An overlap is negative. To measure hidden ink, measure the distance from the card axis to the rightmost ink with the gauge off. Subtract that distance from the measured distance between the chosen gauge axis and its right edge. Report uncertain if alignment or measurement error could change the sign.
5. For an upright display after measuring, fold the 15 mm tabs back on the dashed lines. Tape each tab to a flat surface. The card is a flat projection at a single angle. Turning the paper itself cannot reproduce the next printed angle.

| Digital prediction on paper | A, front | B, turned 12.21° |
| --- | ---: | ---: |
| Width | 96.00 mm | 94.08 mm |
| Height | 203.40 mm | 203.40 mm |
| Centred right gap | 2.00 mm | 0.89 mm |
| Right gap with a 5 mm shift | −3.00 mm | −4.11 mm |
| Top gap | 6.60 mm | 6.60 mm |

Card B is narrower, yet its rightmost point extends further from the pivot. This is why a width-only check misses the limiting edge. The opening is 100 × 210 mm. Both cards share the same axis and floor. Keep the marked record locally with the date, paper, print settings and the mesh identifier in the page footer.

## Rebuild and check

Run from the repository root. The tested versions were Python 3.12, NumPy 2.3.5, Pillow 13.0.0, ReportLab 4.4.9 and PyMuPDF 1.26.6.

```sh
python observations/display/build.py
python observations/display/verify.py
```

The generator projects all triangle vertices in [the R5 mesh](../../fit/r5.npz). Horizontal position is x cos θ − y sin θ. It divides coordinates by ten and uses the actual model minimum and maximum to set each PDF image box. The interior uses a depth-sorted colour illustration. Fine surface occlusion and shading are approximate. The pixel spacing is about 0.063 mm at page size. Calibration rules, alignment marks, fold lines and the opening use PDF vectors.

The separate check reformulates the projection as complex rotation. It reads back page coordinates, confirms the ink reaches all four sides of each image, checks cut paths, ruler lengths and registration marks to 0.001 mm in PDF coordinates, and rejects a deliberate 1 mm page-size change. This tolerance describes the PDF coordinate check only. No paper, assembly, printer or physical clearance has been tested.
