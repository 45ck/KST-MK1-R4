# Kestrel Mark I — Genesis

![Three views of the Kestrel R4 model, from the clothed wearer through the exposed frame to the complete shell](images/kestrel.png)

**R5 clears the wearer at rest. The right shoulder still touches the flight garment as soon as the arm starts to rise.** In the normal simulation, the first contact we found occurs at 1.223 s, after just 0.32° of rotation.

[Download the offline lab](https://github.com/45ck/KST-MK1-R4/raw/refs/heads/main/Kestrel-Lab.html) · [Download R5 in GLB format](https://github.com/45ck/KST-MK1-R4/raw/refs/heads/main/assets/Kestrel-HX-R5.glb) · [Print the paper display](observations/display/Kestrel-Tabletop.pdf) · [Get the full source](https://github.com/45ck/KST-MK1-R4/archive/refs/heads/main.zip)

Kestrel is an open-source study of a human-scale powered space suit. **Mark I** is the first design generation. **Genesis** is its codename. The repository keeps its R4 name so existing links work. Earlier drawings use **HX** for the suit.

Rust simulates a tabletop display with two powered pivots. The [R5 rig](docs/RIG.md) maps those angles to the digital shoulders and checks the full drawing for contacts. The rest of the body stays still. The simulation does not apply contact forces. **No physical suit has been built or worn. Fit, strength and protection remain unverified.**

## Try it in a minute

Save [Kestrel-Lab.html](Kestrel-Lab.html) and open it in a browser. The downloaded file works offline.

1. Open **R5 rig**. At zero seconds, choose **Wearer**, **Frame** and **Full suit**. Drag the model to turn it.
2. Select **First flagged sample**. The viewer isolates the garment and right shoulder dome at 1.3 s. A separate search at 1 ms intervals finds this contact earlier.
3. Select **Power cut**, then **Largest error**. At 4.7 s the arms are 83.4° from the target. Drag the time control past 7 s to see recovery.
4. In **Motion lab**, replay **R4 cuff · J114**. The total falls from 134 to 132, yet the cuff touches two new helmet groups. [R5 clears these two pairs](docs/R5.md) while other contacts remain.
5. Open **Motor test** and choose **More load**. Compare 10 s with 20 s to see how heat affects speed in the single-motor experiment.

The static [R5 GLB](assets/Kestrel-HX-R5.glb) has 74 named groups and 66,732 triangles. The [R4 GLB](assets/Kestrel-HX-R4.glb) has the same groups and 56,432 triangles. The offline lab supplies the motion.

## Run the engineering studies

Software 0.3 includes R5 and preserves the earlier drawings. The Rust core uses only the standard library. With Rust 1.85 or later installed, run these commands from the extracted source folder.

```sh
cargo run --release --locked --offline -- check
cargo run --release --locked --offline -- motor load
cargo run --release --locked --offline -- rig outage
cargo run --release --locked --offline -- turn r5 1000 2100 10 0 90
```

| Question | How to check it | What the model shows |
| --- | --- | --- |
| How far can the pivots follow the target? | [Rust, SciPy and mesh replay](docs/RIG.md) | Peak sampled error is 11.54° in the normal run, 49.36° with limited energy and 83.39° during the outage. |
| Does the display clear the opening during the entire turn? | [Rust and Python](docs/ENGINEERING.md) | Both endpoints clear. The right side overlaps by 1.11 mm near 12.21°. |
| Does a slower motor run cooler? | [Rust and OpenModelica](modelica/README.md) | Under the heavier load, speed falls 36% and temperature rise increases 27% against the steady case at 20 s. |
| Does the pivot complete three cycles? | [Rust and SciPy](docs/PENDULUM.md) | Changing the assumed drag can leave too few crossings to time. |
| Can a contact calculation give the right speed but the wrong bounce? | [Project Chrono](chrono/README.md) | A deliberately poor setting predicts an 18.04 mm apex where the reference is 6.25 mm. |
| Does a finite element mesh reproduce a known deflection? | [Open CASCADE and CalculiX](mechanics/README.md) | In a separate beam model, refinement cuts the error from 66.7% to 0.195%. |
| What happens when a playback sample arrives late? | [TLA+](formal/README.md) and [SystemVerilog](hdl/README.md) | Both agree with the JavaScript timeline across 79,244 transitions. A stale sample freezes the cursor until reset. |

[Run all engineering checks](docs/ENGINEERING.md) or [inspect the software checks](docs/checked-0.3.json). The tabletop studies use hypothetical inputs. Their results cannot establish how a person in a suit would move, what loads the shell could carry or how long a battery would last.

HTML packages the offline interface, fonts and model data. The browser can render the display with WebGL or the CPU. The motor and rig charts replay Rust output. [Git attributes](.gitattributes) mark generated pages for exclusion from language statistics. The editable templates remain visible.

## What would the suit let someone do?

In *Relay 2050*, six cabins on Ceres go dark. A rescue pilot has one power cell left. Then an arm of the suit locks. The design starts with the pilot’s next decision. Can they reach the controls, turn through the hatch and get back with enough energy?

| In the imagined suit | What you can test today | What remains unknown |
| --- | --- | --- |
| Carry tools for a long shift with powered assistance | Compare a virtual joint with a simple passive desktop model | Whether assistance would reduce fatigue or transfer uncomfortable loads to the wearer |
| Reach overhead, bend an elbow and turn through tight spaces | Inspect the clothed reference, move the arm groups and rotate the outline through an opening | Continuous movement, comfort and clearance for different bodies |
| See remaining power and make a return decision | Change demand in the [energy calculator](power/original/reality.html) and compare [heat scenarios](power/summary.md) | Real runtime, heat removal and useful work |
| Use a visor and a digital companion to coordinate a rescue | Compare changing inputs and replay a stale frame in the [timing demo](control/timeline.html) | A working visor, assistant, sensors and physical controls |
| Work outside a habitat in a sealed shell | Inspect how the helmet and body panels sit around the wearer | Sealing, breathable air, environmental protection and survival |

The rechargeable shield appears as a visual effect. Superhuman strength, double jumps, compact fusion power and automatic medical recovery belong to the fiction. There is no evidence here for ballistic, blast or radiation protection.

## Where the design came from

**Halo is the main influence.** The starting point was the silhouette of [MJOLNIR Mark VI in Halo 2](https://www.halowaypoint.com/news/halo-2-twentieth-anniversary) and the way *Halo 2* and *Halo 3* frame a human inside heavy armour. That led to the full shell, mirrored visor, broad shoulders and a visible human layer inside the model.

- **[Call of Duty: Advanced Warfare](https://www.callofduty.com/advancedwarfare)** prompted the first question about a wearable exoskeleton. How much can the frame move with a person?
- **[Titanfall](https://www.ea.com/games/titanfall/titanfall-2)** is a reference for the relationship between pilot and machine. Kestrel stays at human scale.
- **[Destiny](https://www.bungie.net/7/en/Destiny/NewLight)** informs the direction for a lived-in solar system, distinctive equipment and a recognisable explorer silhouette.
- **The space marine tradition** suggests the weight of an industrial shell. The person still has to fit through the door.

The last three are creative references for future development. The measurements come from Kestrel’s own digital models. This independent project has no official connection to the games or their publishers.

## What changed

The same clothed reference appears in every revision. A strict crossing means a triangle edge passes through another triangle’s interior. A contact also includes touching. Each pair of groups counts once.

| Drawing | Strict crossings at rest | Contacts at rest | What the comparison exposed |
| --- | ---: | ---: | --- |
| Original HX | 59 | 61 | Two ankle touches explain the difference. |
| R1 | 25 | 25 | Two pieces lost every contact with other equipment. |
| R2 | 55 | 57 | All 1,174 original contacts between equipment pieces remained at rest. |
| R3 | 32 | 34 | The first 112 positions hid the shin problem in C067. |
| R4 | 36 | 38 | Restoring both lower-leg groups cleared C067. Four crossings returned at rest. |
| **R5** | **0** | **0** | All 123 pairs between equipment groups remained at rest. C067 and the two specific J114 pairs are clear. |

**R5 compared with R4.** Of 752 matched positions, 718 had fewer wearer contacts, 27 had the same count and 7 had more. Only four were clear, including rest. [See the seven regressions and the limits of this comparison](docs/R5.md).

R4 had fewer wearer contacts than the original in all **512 additional positions** with movement and alignment varied separately. Every position retained contact. In a separate **128-case** study that varied both together, J114 introduced two equipment contacts. These are sampled positions, not an estimate of real-world reliability.

[Read the test record](docs/RESEARCH.md) · [Run the checks](docs/REPLAY.md) · [Review open work](docs/RESEARCH.md#open-work)

## Contribute

A useful first contribution is a reproducible correction for pair 1/49 at the start of the reach or a method for detecting contact between samples. Include the group IDs, the input pose, expected and observed pairs, and a command that reproduces the result. Preserve the original reference for comparison.

## Licences

The software and technical documentation use [Apache 2.0](LICENSE). The original Kestrel visual assets and numerical datasets use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The included fonts retain their SIL Open Font Licences. See [NOTICE](NOTICE) for attribution and scope.

## Research purpose

This project separates two questions. **What explains the behaviour, and where does that explanation fail?** A reproducible finding, including a null result, has scientific value even without an immediate application.

**Who benefits, and who can retain that value?** Follow the evidence across industries. Treat software as one possible tool. Demand for it can grow, shift to a service or disappear. The evidence can justify changing the business model or pursuing no opportunity.

Two changes that improve static clearance may worsen contact during motion. Compare simpler geometry with added complexity and keep claims within the digital model.

## Emergent properties

**Can two clearance improvements jointly create earlier contact?** [DISC-001 · #6](https://github.com/45ck/KST-MK1-R4/issues/6) is an open research question. Cross two geometry adjustments under identical digital motion paths. Compare the first contact with a separate mesh check.

Rank virtual designs by worst-case clearance. Simulation grants no wearable qualification. See the [discovery protocol](emergence/README.md) and [evidence register](emergence/register.json).
