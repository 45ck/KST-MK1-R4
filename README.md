# Kestrel Mark I — Genesis

![Three views of the Kestrel R4 model, from the clothed wearer through the exposed frame to the complete shell](images/kestrel.png)

**Could a person inside a suit this big raise an arm without the wrist hitting the helmet?** In one of our tests the total number of equipment contacts went down, yet the right cuff touched two parts of the helmet. You can replay that exact pose.

[Download the motion lab](https://github.com/45ck/KST-MK1-R4/raw/refs/heads/main/Kestrel-Lab.html) · [Download the R4 model](https://github.com/45ck/KST-MK1-R4/raw/refs/heads/main/assets/Kestrel-HX-R4.glb) · [Get the full source](https://github.com/45ck/KST-MK1-R4/archive/refs/heads/main.zip)

Kestrel is an open-source study of a human-scale, powered space suit. **Mark I** is the first design generation. **Genesis** is its codename. **R4** is the fourth revision of the digital model. Earlier files use **HX** for the suit.

The code tests geometry, movement and a few simplified physics models. No physical suit has been built or worn. **Fit, strength and protection remain unverified.**

## Try it in a minute

Save [Kestrel-Lab.html](Kestrel-Lab.html) and open it in a browser. GitHub’s file preview cannot run the lab. The downloaded file works offline.

1. Select **Wearer**, then **Frame**, then **Full suit**. Drag either view to turn both models together.
2. Select **R3 shin · C067**. The right foot touches the revised shin. Switch to **R4 · Retest** to see the same pair clear.
3. Select **R4 cuff · J114**. The equipment count falls from 134 to 132. Under **Inspect a pair**, compare 22/70 and 22/72. Both are new contacts.
4. Select **Rest** and **Highlight pairs**. Orange marks entire groups with contact. The colour cannot tell you the depth or severity of a crossing.

The [GLB](assets/Kestrel-HX-R4.glb) has 74 named groups and 56,432 triangles. It opens as a static model in Blender. The motion lab applies the poses.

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
| **R4** | **36** | **38** | Restoring both lower-leg groups cleared C067. Four crossings returned at rest. |

R4 had fewer wearer contacts than the original in all **512 additional positions** with movement and alignment varied separately. Every position retained contact. In a separate **128-case** study that varied both together, J114 introduced two equipment contacts. These are sampled positions, not an estimate of real-world reliability.

[Read the test record](docs/RESEARCH.md) · [Run the checks](docs/REPLAY.md) · [Review open work](docs/RESEARCH.md#open-work)

## Contribute

A useful first contribution is a smaller example of J114 or a test that catches a missed position between samples. Include the group IDs, the input pose, expected and observed pairs, and a command that reproduces the result. Preserve the original reference for comparison.

## Licences

The software and technical documentation use [Apache 2.0](LICENSE). The original Kestrel visual assets and numerical datasets use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The included fonts retain their SIL Open Font Licences. See [NOTICE](NOTICE) for attribution and scope.
