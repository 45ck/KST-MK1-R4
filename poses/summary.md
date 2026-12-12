# Project Kestrel • arm poses and registration

## HX-R1 reduced contacts in all 112 matched states

HX-R1 uses the file `../fit/large.npz`. The separate folder named revision records a different trial. The counts below use the Flexible Collision Library and include touches. The strict surface test reported 59 → 25 neutral crossing pairs. Including the two original ankle contacts accounts for the different baseline here.

| Contact measure | Original | HX-R1 | Change |
|---|---:|---:|---:|
| Wearer pairs at rest | 61 | 25 | −36 |
| Median across 112 states | 61 | 29 | −32 |
| Median of the 112 individual changes | | | −34 |
| Worst wearer count, P101 at +20 mm Y | 77 | 65 | −12 |
| Median across 81 movements | 61 | 27 | −34 |
| Maximum across 81 movements | 65 | 33 | −32 |
| Equipment pair median | 128 | 120 | −8 |
| Equipment pair maximum | 134 | 126 | −8 |

**Where contacts returned.** All 36 wearer pairs removed at rest appeared in another HX-R1 state. Eight reappeared during arm movement. Every simulated pose still has at least one contact. Over all 112 states we counted 6,906 → 3,366 wearer pair occurrences. We counted each pair once per state.

**What a total hides.** Comparing each pose with the same original pose gives 3,546 removed and six introduced wearer pair occurrences. Both sleeves contact the bicep shells at a 90° bend (P036) and at 75° forward with 90° bend (P081). Shifting the artwork −10 mm along X adds the right-side pair 5/50 (P088). A +10 mm shift adds the left-side pair 9/54 (P089). Between equipment groups there were 842 removed and 36 introduced occurrences, the latter in 15 poses. The union across all states hides these changes because each newly observed pair existed in another original state.

## Original contact checks

A second contact method found all 59 strict crossing pairs in the original neutral pose. It also found two point contacts with zero reported depth. The right leg touched the ankle stirrup at displayed pair 3/26, and the left at 7/34. The contacts lay at x = ±236 mm, y = 0 and z = 94 mm. The original strict test excludes such touches by design. The result is 61 wearer and equipment pairs under the broader rule. A separate count found 128 contacts between different equipment groups. Some contacts may serve an intended visual joint.

In the original model, 51 of the 81 arm poses introduced a wearer pair absent from neutral. At 10° of forward lift, both sleeves met their chest shells, displayed pairs 5/35 and 9/38. At 65° of elbow bend the sleeves met the forearm shells, pairs 5/52 and 9/56. Separately, 18 of 30 offsets introduced new wearer contacts. Moving all equipment 2 mm in positive Y introduced three, and 2 mm down introduced one. These are first observations on a chosen grid. A smaller change could have a contact between samples.

## Repeat the study

Run these commands inside the poses folder. The reference and candidate use the same 74 groups and numbering. The original NPZ mesh and reference JSON are in the sibling fit folder.

    python -m pip install numpy==2.3.5 python-fcl==0.7.0.11
    python sweep.py
    python sweep.py --mesh ../fit/large.npz --out large
    python refine.py
    python refine.py --mesh ../fit/large.npz --out large
    python compare.py --revised large
    python matched.py
    python test_matched.py

The comparison scripts reconstruct the two event logs and check every pose parameter. In large, comparison.csv counts occurrences by pair. matched.csv and shoulder-matched.csv show the differences for each pose. matched.json summarises the changes. The named regression tests reject a changed angle and a count-only shortcut that conceals new contacts. Compare the **absolute** count in equivalent poses. A revised model with fewer contacts at rest has more opportunities to add a pair relative to its own neutral state. Pair-state totals give every grid sample equal weight. These counts do not estimate the likelihood or severity of a real event.

## Model and sampling

- The visual mesh uses millimetres, Z upward, negative Y forward. Display numbers are one-based. The first 12 groups represent a person and clothing. The next 62 represent equipment. Each pose covers 744 mixed pairs plus 1,891 equipment pairs. A pair whose groups travel together reuses the neutral result. Other pairs use the Flexible Collision Library triangle mesh query. One contact suffices.
- Shoulder centres were set to (±244, 0, 1588) and elbow centres to (±338, −22, 1248) mm. The sleeve follows a smooth blend across 120 mm centred at elbow height. Hand, wrist, elbow and forearm artwork follow the forearm as a rigid set. The shoulder rocker, shoulder dome and upper-arm pieces follow the upper arm. Hoses and joints have no compliance model.
- Starting from one neutral pose, the arm grid contains 18 forward lifts to 90°, 22 elbow bends to 110°, 14 lateral lifts to 70°, 12 opposite swings to ±30°, and 15 combined reaches with elbow angle 1.2 times shoulder angle to 75° of shoulder lift. The primary step is 5°. The 30 registration cases are separate translations of all equipment by ±1, 2, 5, 10 and 20 mm along each axis. They leave the wearer unchanged.
- In states.csv, each row is an independent sample from neutral. In pairs.csv, every added or cleared pair is relative to neutral. Repeated contacts in one pair count once. The first new pair in a family means the first sampled setting in script order, not a continuous threshold.
- The script rejects a planted surface crossing, accepts the translated version, counts a known tangent, checks rigid rotation matrices and joint centres, verifies registration invariance for equipment, and reruns neutral after the last perturbation.

## Limits and next test

The display model does not predict range of motion, fit, contact pressure, material deformation, attachment integrity or protection. Contacts between pieces within a single group, wearer self-contact and full containment without surface contact are outside the query. The test does not interpolate continuously between poses. The next step is to label intended joints, then check the resulting contact pairs against measured motion data if those become available.


## Why the shoulder centre matters

A supplemental forward-lift sweep in refine.py held both elbows straight. Each of three shoulder positions had 61 samples from 0° to 15° at 0.25° intervals. In the original mesh, the first additional sleeve and chest contacts appeared at 5.25° with the pivot moved forward 20 mm, 6.25° at the baseline pivot, and 9.25° with the pivot moved backward 20 mm. The same pairs appeared at all three settings. The assumed centre alone changed the first observed contact by 4°. The 10° result above is the first sample on the coarser grid.

Run `python refine.py` to regenerate original/shoulder.csv. This study screens new wearer pairs only, on top of the main 112-state grid. The three pivot settings are sensitivity assumptions. They do not define an anatomical range. At the common 0°, 5°, 10° and 15° samples, the central pivot results agree with the main sweep.


HX-R1 leaves the first additional sleeve-to-chest contact unchanged at each of the three pivots. Across 183 matched samples, the median number of wearer pairs fell from 63 to 27 and the maximum fell from 63 to 29. No HX-R1 wearer pair in this supplementary grid was absent at the same original pose. The extra two pairs at larger angles versus HX-R1’s own rest pose are the flight garment and bicep shells, 1/50 and 1/54. Those pairs were already present at original rest. The fine grid overlaps the main grid, so the sample counts cannot be added to claim independent validation.
