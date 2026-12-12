# Kestrel HX · Linkage and playback

**The setting history matters.** In one 12-second virtual movement the linkage does 14.546 mJ of ideal work. Applying the final setting to the entire movement gives 28.251 mJ. That is 94.2% higher. The constant-input diagram states its constant-setting assumption. The error occurs only if someone treats that display as a historical total after changing the setting.

Open [the standalone replay](timeline.html). Choose **At change** and **At end** to compare the two curves. **Test stale frame** deliberately freezes the replay at the current sample. Choose **Reset** to clear the example. The page runs offline.

## Findings

| Check | Result | Scope |
| --- | --- | --- |
| Original tests | 20,417 linkage points and 972 energy cases passed | Equations and simulated interface actions |
| Independent geometry | 40,817 input pairs agreed to within 10⁻⁹ in the displayed units | Six outputs of the ideal diagram |
| Changing setting | Integrated work and the angular torque integral differ by 0.00000127 mJ | One imposed movement with a step at 6 seconds |
| Virtual playback | 79,244 transitions matched a separate state model | All 3,602 reachable states and 22 selected event classes |
| Fictional visual effect | 1,201 time samples and 102,282 projected path points passed the original checks | Visual timing and finite drawing coordinates only |
| Offline page | Play, pause, change, fault, reset and end passed in headless Chromium at 320, 390, 768 and 1,250 pixel widths | Browser simulation only |

## What was tested

The [constant-input diagram](source/linkage.html) and [power calculator](../power/original/reality.html) run offline. The visual-effect test checks curve projection using the bounding boxes of the 74 original groups. The results file records source digests. Keep the sibling viewer and power directories when running the numerical tests. The browser script checks all three pages, including calculator reset, linkage controls and local navigation.

The second calculation uses Cartesian coordinates in metres, a unit force direction and a moment about the pivot. It checks length, force, torque, travel, volume and ideal work from 0° to 120° in 0.05° steps at 17 pressure settings. The original calculation uses millimetres and trigonometric identities. Both use the same teaching geometry. Agreement verifies software consistency. No physical data were available.

The replay imposes a change from 120° to 0° in 1,200 equal intervals. The setting is 2 kPa until 6 seconds, then 6 kPa. Each interval uses its initial setting. The reference result adds two constant-setting segments. A third calculation sums torque against angle. The illustrative frame-age limit of 100 ms applies only to the local animation. No actual sensor, controller or hardware time requirement is implied.

## Failure checks

- A deliberate tenfold unit error failed the independent force check.
- Reusing the final pressure throughout failed the historical-work check.
- A deliberate change allowing 1,000 ms instead of 100 ms failed after **Play** and **Stale sample**. Breadth-first search found this shortest difference. The correct player enters the fault state at frame 0. The altered player advances to frame 1.
- Every reachable player state returns to paused frame 0 on reset. All valid consecutive samples reach frame 1,200 and stop. The graph covers the stated event classes. It excludes arbitrary browser scheduling and physical systems.
- The original visual regression rejects a fictional glow that remains visible at the return frame. There is no physical shielding calculation.

## Reproduction

Run `node verify.cjs` from this directory. It requires Node.js, tested with v24.24.0, and no external packages. It reruns the source tests, writes results.json and trace.csv, and rebuilds timeline.html. An optional browser check uses Python with Playwright and a Chromium installation. Set CHROME_BIN to the browser executable if necessary and run `python ui.py`.

The next useful observation is a timestamped angle trace from the separate passive tabletop study. It can test the playback and timing assumptions only. It cannot validate the pressure model. That would require independent measurements of input, displacement and work from an appropriate laboratory demonstrator. Friction, compliance, mass, wear, changing loads and user interaction remain unknown.
