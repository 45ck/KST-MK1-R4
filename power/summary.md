# Project Kestrel | Bench energy and heat

**A 10% reduction in available energy changes the one-hour result.** With an assumed 800 W of continuous shaft output, 80% efficiency and 50 W of auxiliary demand, the bench model runs for 65.83 minutes. At 90% of the assumed usable energy, it reaches the reserve after 59.25 minutes. The requested hour would need another 13.2 Wh.

## What changed

The [constant-load calculator](original/reality.html) models an imaginary constant-load motor. Its example assigns 8 kg at 180 Wh/kg and holds 20% in reserve. This leaves 1,152 Wh above reserve. This study retains those assumptions, adds auxiliary demand, varies the available fraction of that budget and follows repeated load changes. The numbers describe a hypothetical off-body rig. No physical energy, efficiency or heat measurements entered the model.

| Example | Mean electrical input | Time to reserve | Energy margin at 60 min |
|---|---:|---:|---:|
| Original HX example, 800 W output, zero auxiliaries | 1,000 W | 69.12 min | +152 Wh |
| Add a constant 50 W overhead | 1,050 W | 65.83 min | +102 Wh |
| Same demand, 90% available | 1,050 W | 59.25 min | −13.2 Wh |
| Full availability, 60% efficiency and 50 W overhead | 1,383.33 W | 49.97 min | −231.33 Wh |
| 800 W for 30 seconds on, 30 seconds off | 550 W | 125.35 min | +602 Wh |
| Steady 400 W output | 550 W | 125.67 min | +602 Wh |

Both 550 W examples use the 50 W overhead and 80% conversion efficiency. They perform equal shaft work in a full hour. The pulsed case draws 1,050 W at its peak versus 550 W continuously. Its last cycle ends early because the active half comes first. The model assumes the supply can deliver the peak. It has no independent measurement of peak capacity.

**What to measure first.** For the continuous 1,050 W example to reach one hour, the available fraction of the 1,152 Wh budget must be at least 91.15%. The current model has no evidence for that assumption. A future instrumented off-body study would need independent delivered-energy, input-power, auxiliary-power and output-work traces from the same duty cycle. Record the prediction before comparing it with a separate repeat. A discrepancy should trigger a review of the measured loss and supply assumptions.

## Energy accounting

Each 60-second cycle starts with the active phase. The idle phase retains the auxiliary load. Input equals shaft demand divided by efficiency, plus overhead. The ledger stops at 60 minutes or reserve, whichever comes first. Runtime continues separately until reserve. The margin compares the full requested hour with available energy, so a negative value is unmet demand.

The thermal estimate uses one lumped equipment node. The default heat capacity is 6,000 J/K and the conductance to the room is 8 W/K. Both are examples. All power that does not leave as mechanical work becomes heat in this node. Its initial temperature equals the fixed room temperature. For each phase, the node’s temperature difference from the room approaches loss power divided by conductance, with a time constant of heat capacity divided by conductance.

At 1,050 W continuous input for one hour, the model allocates 800 Wh to shaft work and 250 Wh to heat. The equipment retains 51.65 Wh of that heat and the room receives 198.35 Wh. The model omits battery self-heating, changing material properties, thermal limits, spatial hot spots, body contact, cooling control, friction changes and real motion. Very large calculated rises indicate extrapolation. These values cannot establish operating temperatures, wearer exposure or safety.

## Stress cases and checks

The sweep covers all combinations below. The three values for each variable are deliberate sensitivity cases. They carry no likelihood weights.

| Input | Values |
|---|---|
| Fraction of available energy | 80%, 90%, 100% |
| Active output | 400, 600, 800 W |
| Active share of each minute | 25%, 50%, 100% |
| Conversion efficiency | 60%, 70%, 80% |
| Auxiliary power | 0, 50, 100 W |
| Thermal capacity | 3,000, 6,000, 12,000 J/K |
| Conductance | 4, 8, 16 W/K |

Of 243 distinct electrical cases, 28 missed one hour. All 28 ran continuously, with 22 at 800 W and six at 600 W. Each electrical case has nine thermal variants. The resulting 2,187 rows include 252 one-hour shortfalls. Heat has no feedback into power in this model.

Run `python simulate.py` from this folder with Python 3.10+ and Node.js 18+. The recorded run used Python 3.12.16 and Node.js 24.24.0. No third-party packages are required. Keep Python assertions enabled.

- The original HX test suite reproduced the reference result across 972 numerical cases and seven invalid inputs. The interactive calculator covers the original constant-load example. The Python model adds auxiliary demand and duty cycles.
- An independent complete-cycle calculation matched the new event simulation across 2,187 cases to within 0.0000001 minute. The maximum absolute energy residual was below 0.0000001 Wh.
- Five one-hour profiles matched a separate one-second Runge–Kutta integration within 0.000001 K and 0.000001 Wh. The model generates no heat in the lossless check. The extended model rejected eight invalid inputs.
- The reserve test failed as expected when the code dropped the 50 W auxiliary load in the reduced-energy example. Restoring that demand correctly predicted a shortfall.

See `results.json` for exact values and source hashes, `sweep.csv` for every case and `traces.csv` for phase-end observations. Test agreement checks implementation. Physical validation remains open.
