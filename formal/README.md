# Playback verification

**A stale frame must leave the cursor where it was.** In the offline linkage replay, a sample aged 101 ms should put a playing animation into fault. A 100 ms sample is still valid. Only Reset can leave the fault state.

## Run the check

Use Node.js, Java and the [TLA+ tools v1.7.4 release](https://github.com/tlaplus/tlaplus/releases/tag/v1.7.4). Download [tla2tools.jar](https://github.com/tlaplus/tlaplus/releases/download/v1.7.4/tla2tools.jar) outside the checkout. From the repository root, supply its path.

```sh
node formal/check.cjs /path/to/tla2tools.jar
```

The checker also accepts the path in `TLA2TOOLS_JAR`. It checks the jar's SHA-256 before invoking Java. No package installation or network connection is required during the run. It creates the graph in a temporary directory and removes it after the check.

## What passed

On Linux with Node.js 24.24.0, OpenJDK 21 and TLC 2.19, [Playback.tla](Playback.tla) with [Playback.cfg](Playback.cfg) reached 3,602 distinct states. Each state has a mode and a frame. Paused and playing use frames 0–1,199. Complete uses only frame 1,200. Fault can occur at any of the 1,201 frames.

TLC checked five invariants. The state stays in range, Reset works from every state, faults persist until Reset, invalid samples freeze a playing frame, and accepted samples advance exactly one frame.

TLC also checked two conditional progress properties. A playing session eventually leaves play if valid samples keep arriving while playback is active. A fault eventually returns to paused frame zero if the user eventually presses Reset. Playback can end through pause, seek or a fault. The first property does not require every session to reach the last frame.

The [checker](check.cjs) reads the labelled transitions that TLC emitted. It rejects missing edges and conflicting successors. It gives the same events to the [JavaScript controller](../control/scene.js) and checks its source is present in the [offline page](../control/timeline.html).

| Check | Observed result |
| --- | --- |
| Reachable states × input classes | 3,602 × 22 = 79,244 transitions with matching mode and frame |
| Separate slider check in JavaScript | 3,602 states × 1,201 integer targets = 4,326,002 matching outcomes |
| Three deliberately broken JavaScript variants | Each differed from the model after two events |
| Model with eventual user reset removed | TLC found an execution that remains in fault forever |

## Reproduce the failures

The same command first checks the negative cases in temporary copies, then compares the shipped player. Breadth-first search finds a shortest disagreement for each changed implementation. The test fails if the named disagreement disappears.

| Introduced defect | Shortest sequence | Expected | Faulty result |
| --- | --- | --- | --- |
| Accept 101 ms | Play, stale sample | Fault at 0 | Playing at 1 |
| Reject 100 ms | Play, limit sample | Playing at 1 | Fault at 0 |
| Ignore Reset in fault | Seek to 1,201, Reset | Paused at 0 | Fault at 0 |

The TLA+ model uses three valid seek positions and representative invalid inputs. The separate slider check covers every integer target. The 22 classes sample numeric boundaries and malformed data. They do not enumerate all possible JavaScript values. This verification excludes scheduling, DOM event handling, actual elapsed time and physical hardware.
