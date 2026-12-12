# Research record

**Start with [R5](R5.md) for the current model.** The following record preserves R4 as the comparison drawing. It fixes one reproducible shin contact, but the cuff can still reach the helmet. The model contains a single clothed, 1.95 m human reference. It does not establish that anyone could wear the assembly.

## What the lab counts

The test starts with 12 groups of wearer geometry and 62 groups of equipment. That gives 744 possible wearer–equipment pairs. The separate equipment comparison has 1,891 possible pairs. Each pair counts once per position, even if thousands of triangles cross.

- A **strict crossing** requires an edge of one triangle to pass through the interior of another. The [original reference](../fit/reference.json) records 59 crossing pairs at rest and 9,249 crossing triangle pairs.
- A **contact** includes touching surfaces. A second method found all 59 crossing pairs plus two ankle touches. The [pose study](../poses/summary.md) explains that difference.
- A **piece** is a connected region of the equipment mesh. The R4 input has 646 pieces. The test for a newly isolated piece asks whether it lost all contact with its equipment neighbours. Touching triangles cannot establish a working joint.
- A **new pair** compares two drawings at the same position. A pair can be new in one position even when it occurs elsewhere on both drawings.

## Why the selected drawing has more crossings than R1

| Revision | File | What changed | Result |
| --- | --- | --- | --- |
| HX | [mesh](../fit/mesh.npz) | Original pose and reference | 59 strict crossings and 61 contacts |
| R1 | [large](../fit/large.npz) | The solver moved 66 pieces | 25 strict crossings. Two pieces lost all equipment neighbours. |
| R2 | [linked](../fit/linked.npz) | Preserve the original 1,174 contacts between pieces at rest | 55 strict crossings. The improvement narrowed to four. |
| R3 | [stable](../fit/stable.npz) | Keep a subset of R1 group changes with no added pairs in the 112 selection positions | 32 strict crossings. A separate offset exposed C067. |
| R4 | [review](../fit/review.npz) | Restore two lower-leg groups | 36 strict crossings in 24 equipment groups. No additional isolated equipment pieces. |

The alternatives use the same triangle count and the same wearer coordinates at rest. An earlier [elastic trial](../fit/variants.json) reduced the count to 11 but turned 40 triangle normals by at least 90°. Another trial introduced two new strict crossings. Both remain in the data as rejected alternatives.

R4 moved 26 pieces. It lost 28 original contacts between pieces and added 76. All 23 wearer pairs that cleared at rest still occur somewhere in the 112 test positions. Two return during arm movement. See the [R4 edit list](../fit/review-edits.csv) and [matched results](../poses/review/matched.json).

## Two failures to reproduce

### C067 · right foot and shin

The initial 112 positions comprised rest, 81 prescribed arm movements and 30 equipment offsets. R3 introduced no additional pairs on those inputs. A later three-axis offset introduced pair 4/25. The total wearer count still fell from 70 to 64.

The [first challenge](../poses/challenge.csv) contains 128 arm positions and 128 offsets per revision. The [lower-leg test](../fit/review.json) reused the 128 offsets and added a 125-point grid. Restoring both lower-leg groups removed 19 cases with new pairs across those 253 offsets. This is a regression test, as its inputs helped select the change.

### J114 · right cuff and helmet

After R4 was fixed, the [fresh sample](../poses/holdout.csv) tested 256 arm configurations and 256 alignment offsets separately. The number of wearer contacts fell in every configuration. No new pair appeared against the original at the same input.

The [joint study](../poses/mixed.csv) combined the two changes in 128 additional positions. Case 114 produced two additional equipment contacts, 22/70 and 22/72. In this pose, four existing contacts disappeared, so the total dropped from 134 to 132. A second calculation moved the reference in the opposite direction to check the contact sets.

The [cuff experiment](../poses/wrist_test.json) restored both original cuffs in memory. Those two contacts disappeared, but four wearer contacts returned at rest. R4 retains the fault so others can test a better change. A passing regression test here means the known behaviour was reproduced.

## Other experiments

| Study | Finding | Limit |
| --- | --- | --- |
| [Doorway projection](../aperture/summary.md) | With a 10 mm shift, the upright display clips an opening by 1.11 mm during a quarter-turn. Both endpoints clear. | A rigid projection onto a rectangle of zero depth |
| [Passive joint](../bench/summary.md) | The ideal desktop cycle is 0.906894 s. In 294 of 810 cases there were too few crossings to time three cycles. | Assumed geometry and resistance, no observed motion |
| [Energy and heat](../power/summary.md) | Reducing the assumed available energy by 10% changes the example from 65.83 to 59.25 minutes. | A hypothetical bench load and one equipment temperature, no human thermal model |
| [Playback](../control/summary.md) | 79,244 transitions matched the independent player model across 3,602 states and 22 event classes. | Software playback and screen effects only |

Every grid is deterministic. The case counts are not probabilities. A surface test can miss complete containment. Samples also leave intermediate motion untested. Other body shapes, deformation, loads, pressure and fatigue remain outside the model.

## Open work

| Priority | Question | Evidence that would help |
| --- | --- | --- |
| 1 | Can the right shoulder clear the garment when the display pivots? | Recheck 1/49 at 1.222 and 1.223 s, then replay all three traces, C067 and J114 |
| 2 | Can the seven worse R5 positions improve without moving a problem elsewhere? | Retest all 752 positions and the individual equipment pieces. Keep the digital wearer unchanged |
| 3 | Can the coarse motion grid miss an earlier contact? | A continuous or adaptively sampled path checked against an independent reference |
| 4 | Do the tabletop calculations predict a real observation? | Independent off-body measurements taken after fixing the simulated inputs and prediction |
| 5 | Does the viewer work for more people and devices? | Observed tasks on physical touch devices and additional browsers, plus keyboard and assistive-technology review |

No working powered wearable, life-support system, personal protection or medical capability has been demonstrated.
