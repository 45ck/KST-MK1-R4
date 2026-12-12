# SystemVerilog playback sequencer

A stale sample must leave the animation on the last accepted frame. The player must stay in the fault state until reset. After reset, a new play event must let the timeline start again.

Run the check from the repository root with Node.js, Icarus Verilog and its `vvp` runtime on your path. The recorded run used Node.js 24.24.0 and Icarus Verilog 12.0 on Linux. No npm packages are needed.

```sh
node hdl/verify.cjs
```

## What runs

[The runner](verify.cjs) walks the reachable states of the actual [JavaScript player](../control/scene.js) in breadth-first order. For each state it sends reset, seek, play or invalid seek events as needed to reach that state on the clocked [SystemVerilog module](playback.sv). It then tests each of the 22 event classes used in the [software comparison](../control/verify.cjs). The [testbench](playback_tb.sv) compares mode and frame index after every rising edge. It never writes the module's internal state.

A separate trace tests the 100 ms age boundary, a stale frame, a retry without reset, recovery after reset, a skipped frame, all 1,200 sequential updates and a seek to each of the 1,201 positions. The same input vectors run against four deliberate faults in temporary copies before the unchanged module runs.

| Injected error | First differing clock | Expected mode and frame | Defective output |
| --- | ---: | --- | --- |
| Accept a sample aged 101 ms | 3 | Fault 0 | Playing 1 |
| Treat play after a fault as reset | 4 | Fault 0 | Paused 0 |
| Accept a jump from frame 1 to 3 | 8 | Fault 1 | Playing 3 |
| Miss completion at frame 1,200 | 1,210 | Complete 1,200 | Playing 1,200 |

The unchanged module matched 79,244 transitions from 3,602 reachable states. The runner checked 292,901 clock edges including setup and trace events. The command exits with an error if a mutation escapes detection, fails for a different reason or the unchanged module disagrees.

## Interface and limits

The command codes are reset (0), play (1), pause (2), seek (3) and sample (4). A reset event must occur on the first rising edge. Mode codes are paused (0), playing (1), complete (2) and fault (3).

The input adapter supplies integer frame indices, whole milliseconds, hundredths of a degree and hundredths of a kilopascal for the classroom diagram. A missing or unrepresentable frame clears the frame flag. A missing or unrepresentable sample value clears the values flag. The test covers the listed events and grid values. It makes no equivalence claim for arbitrary JavaScript numbers, untested bit patterns or unknown logic values.

This is a simulation of playback state only. One clock edge stands for one event. Clock timing, circuit synthesis, silicon and physical motion have no measured result here.
