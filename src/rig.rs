//! Two FA-01 tabletop pivots share one finite source.
//! No hardware I/O. The forward angles are inputs to the separate mesh replay.
use crate::motor::{resistance_and_loss, ALPHA, B, CAPACITY, COOLING, J, K, L, R0};
use std::fmt::Write;

const MASS: f64 = 0.051836;
const ARM: f64 = 0.13298830756762586;
const INERTIA: f64 = J + 0.0014070376118018788;
const GRAVITY: f64 = MASS * ARM * 9.80665;
const FIXED_MASS: f64 = 0.45;
const FIXED_Z: f64 = 0.15;
const AXIS_Z: f64 = 0.33;
const V0: f64 = 6.;
const SERIES: f64 = 0.15;
const FRICTION: f64 = 0.006;
const IDLE: f64 = 0.006;
const SAMPLES: usize = 120;
const STEPS: usize = 200;
const LIMIT: f64 = 1e-7;
const CSV: &str = "time_s,right_deg,left_deg,target_right_deg,target_left_deg,right_A,left_A,right_Nm,left_Nm,right_rise_K,left_rise_K,bus_V,remaining_J,drawn_J,loss_J,residual_J,com_y_mm,com_z_mm,mode";

#[derive(Clone, Copy, PartialEq, Debug)]
enum Case {
    Nominal,
    Limited,
    Outage,
}

impl Case {
    fn capacitance(self) -> f64 {
        if self == Self::Limited {
            0.75
        } else {
            6.0
        }
    }
    // The switch acts at the right-hand limit of the indicated sample.
    fn connected(self, n: usize) -> bool {
        self != Self::Outage || !(40..70).contains(&n)
    }
    fn mode(self, n: usize) -> &'static str {
        if n < 10 {
            "idle"
        } else if !self.connected(n) {
            "outage"
        } else if self == Self::Limited {
            "limited"
        } else {
            "tracking"
        }
    }
}

// Smooth ramps through reference positions P000, P012, P062, P000.
// Polynomials keep the target velocity zero at both ends of each ramp.
fn target(t: f64) -> [f64; 2] {
    let ramp = |start: f64| {
        let s = ((t - start) * 0.5).clamp(0., 1.);
        s * s * (3. - 2. * s)
    };
    let common = 60. * (ramp(1.) - ramp(5.));
    let opposite = 20. * (ramp(5.) - ramp(9.));
    [
        (common + opposite).to_radians(),
        (common - opposite).to_radians(),
    ]
}

// Arm state blocks [angle, speed, current, rise] followed by capacitor
// voltage, heat transferred to the room and supply-side dissipation.
type State = [f64; 11];
const SOURCE: usize = 8;
const ROOM: usize = 9;
const PASSIVE: usize = 10;

fn demand(position: f64, speed: f64, goal: f64) -> f64 {
    // Bounded dimensionless request for the ideal reversible converters.
    let hold = R0 * GRAVITY * goal.sin() / K;
    ((hold + 8. * (goal - position) - 1.9 * speed) / V0).clamp(-1., 1.)
}

struct Supply {
    request: [f64; 2],
    bus: f64,
    source_current: f64,
}

fn supply(y: State, goal: [f64; 2], connected: bool) -> Supply {
    if !connected {
        return Supply {
            request: [0.; 2],
            bus: 0.,
            source_current: 0.,
        };
    }
    let request = [demand(y[0], y[1], goal[0]), demand(y[4], y[5], goal[1])];
    let loads = request[0] * y[2] + request[1] * y[6];
    // Solve the instantaneous common rail before advancing either pivot.
    let bus = (y[SOURCE] - SERIES * loads) / (1. + SERIES * IDLE);
    Supply {
        request,
        bus,
        source_current: loads + IDLE * bus,
    }
}

fn rate(y: State, t: f64, c: f64, on: bool) -> State {
    let s = supply(y, target(t), on);
    let mut d = [0.; 11];
    for (axis, request) in s.request.iter().enumerate() {
        let j = 4 * axis;
        let (angle, w, i, rise) = (y[j], y[j + 1], y[j + 2], y[j + 3]);
        let (r, heat) = resistance_and_loss(i, w, rise, ALPHA);
        d[j] = w;
        d[j + 1] = (K * i - (B + FRICTION) * w - GRAVITY * angle.sin()) / INERTIA;
        d[j + 2] = (request * s.bus - r * i - K * w) / L;
        d[j + 3] = (heat - COOLING * rise) / CAPACITY;
        d[ROOM] += COOLING * rise + FRICTION * w * w;
    }
    d[SOURCE] = -s.source_current / c;
    d[PASSIVE] = SERIES * s.source_current.powi(2) + IDLE * s.bus.powi(2);
    d
}

fn advance(y: State, t: f64, h: f64, c: f64, on: bool) -> State {
    let shift = |d: State, s: f64| std::array::from_fn(|j| y[j] + s * d[j]);
    let a = rate(y, t, c, on);
    let b = rate(shift(a, h / 2.), t + h / 2., c, on);
    let e = rate(shift(b, h / 2.), t + h / 2., c, on);
    let f = rate(shift(e, h), t + h, c, on);
    std::array::from_fn(|j| y[j] + h * (a[j] + 2. * b[j] + 2. * e[j] + f[j]) / 6.)
}

#[derive(Clone, Copy)]
struct Ledger {
    remaining: f64,
    drawn: f64,
    loss: f64,
    residual: f64,
}

fn ledger(y: State, c: f64) -> Result<Ledger, String> {
    if !y.iter().all(|v| v.is_finite()) || y[SOURCE] < 0.0 || y[3] < -1e-9 || y[7] < -1e-9 {
        return Err("Invalid rig state".into());
    }
    let remaining = 0.5 * c * y[SOURCE].powi(2);
    let drawn = 0.5 * c * V0.powi(2) - remaining;
    let loss = y[PASSIVE] + y[ROOM] + CAPACITY * (y[3] + y[7]);
    let mut residual = drawn - loss;
    for j in [0, 4] {
        residual -= 0.5 * INERTIA * y[j + 1].powi(2)
            + 0.5 * L * y[j + 2].powi(2)
            + GRAVITY * (1. - y[j].cos());
    }
    if !residual.is_finite() || residual.abs() > LIMIT {
        return Err(format!("Unbalanced rig energy {residual:e} J"));
    }
    Ok(Ledger {
        remaining,
        drawn,
        loss,
        residual,
    })
}

fn centre(y: State) -> [f64; 2] {
    let scale = 1000. / (FIXED_MASS + 2. * MASS);
    let fore = -MASS * ARM * (y[0].sin() + y[4].sin());
    let above = FIXED_MASS * FIXED_Z + MASS * (2. * AXIS_Z - ARM * (y[0].cos() + y[4].cos()));
    [scale * fore, scale * above]
}

struct Frame {
    state: State,
    ledger: Ledger,
    bus: f64,
    target: [f64; 2],
}
impl Frame {
    fn row(&self) -> [f64; 17] {
        let y = self.state;
        let [cy, cz] = centre(y);
        [
            y[0].to_degrees(),
            y[4].to_degrees(),
            self.target[0].to_degrees(),
            self.target[1].to_degrees(),
            y[2],
            y[6],
            K * y[2],
            K * y[6],
            y[3],
            y[7],
            self.bus,
            self.ledger.remaining,
            self.ledger.drawn,
            self.ledger.loss,
            self.ledger.residual,
            cy,
            cz,
        ]
    }
}

fn simulate(case: Case, steps: usize) -> Result<Vec<Frame>, String> {
    if steps == 0 {
        return Err("Missing integration steps".into());
    }
    let c = case.capacitance();
    let h = 0.1 / steps as f64;
    let mut state = [0.; 11];
    state[SOURCE] = V0;
    let mut trace = Vec::with_capacity(SAMPLES + 1);
    for n in 0..=SAMPLES {
        let t = n as f64 / 10.;
        let on = case.connected(n);
        let goal = target(t);
        let s = supply(state, goal, on);
        if !s.bus.is_finite() || s.bus < 0. {
            return Err("Nonphysical rail voltage".into());
        }
        trace.push(Frame {
            state,
            ledger: ledger(state, c)?,
            bus: s.bus,
            target: goal,
        });
        if n == SAMPLES {
            break;
        }
        // Split exactly at command and outage edges. All four RK stages stay
        // on the same side of the electrical switch during one substep.
        for k in 0..steps {
            state = advance(state, t + h * k as f64, h, c, on);
        }
    }
    Ok(trace)
}

pub fn check() -> Result<String, String> {
    let mut peak: f64 = 0.;
    let mut diff: f64 = 0.;
    for case in [Case::Nominal, Case::Limited, Case::Outage] {
        let x = simulate(case, STEPS)?;
        let y = simulate(case, STEPS * 2)?;
        for (a, b) in x.iter().zip(&y) {
            peak = peak.max(a.ledger.residual.abs());
            for (u, v) in a.row().into_iter().zip(b.row()) {
                diff = diff.max((u - v).abs() / v.abs().max(1.));
            }
        }
        // Independent closed-form discharge with both drives idle.
        let expected = V0 * (-IDLE / ((1. + SERIES * IDLE) * case.capacitance())).exp();
        if (x[10].state[SOURCE] - expected).abs() > 1e-10 {
            return Err("Idle source discharge mismatch".into());
        }
    }
    if diff > 2e-6 {
        return Err(format!("Rig refinement difference {diff:e}"));
    }
    Ok(format!("Two-pivot display: 3 scenarios x 121 samples, max balance error {peak:.3e} J, scaled refinement difference {diff:.3e}"))
}

pub fn run(args: &[String]) -> Result<String, String> {
    const USAGE: &str = "rig [nominal|limited|outage] [--csv]";
    let mut case = None;
    let mut csv = false;
    for arg in args {
        match arg.as_str() {
            "nominal" if case.is_none() => case = Some(Case::Nominal),
            "limited" if case.is_none() => case = Some(Case::Limited),
            "outage" if case.is_none() => case = Some(Case::Outage),
            "--csv" if !csv => csv = true,
            "--help" if args.len() == 1 => return Ok(USAGE.into()),
            _ => return Err(format!("Invalid rig arguments. Usage: {USAGE}")),
        }
    }
    let case = case.unwrap_or(Case::Nominal);
    let trace = simulate(case, STEPS)?;
    if csv {
        let mut out = CSV.to_owned();
        for (n, f) in trace.iter().enumerate() {
            write!(out, "\n{:.1}", n as f64 / 10.).unwrap();
            for v in f.row() {
                write!(out, ",{v:.14e}").unwrap();
            }
            write!(out, ",{}", case.mode(n)).unwrap();
        }
        return Ok(out);
    }
    let max = |i: usize| {
        trace
            .iter()
            .map(|f| (f.state[i * 4] - f.target[i]).abs().to_degrees())
            .fold(0., f64::max)
    };
    let last = &trace[SAMPLES].ledger;
    let peak = trace
        .iter()
        .map(|f| f.ledger.residual.abs())
        .fold(0., f64::max);
    Ok(format!("{case:?} desktop simulation over 12 s\nPeak sampled error: right {:.3} deg, left {:.3} deg\nSource draw {:.5} J, remaining {:.5} J, losses {:.5} J\nPeak sampled balance error {peak:.3e} J. No hardware measurements.",
        max(0),max(1),last.drawn,last.remaining,last.loss))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn idle_analytic_discharge_and_refinement() {
        check().unwrap();
    }

    #[test]
    fn common_supply_couples_two_axes() {
        // Same right state and target. The only difference is the other winding.
        let mut y = [0.; 11];
        y[SOURCE] = V0;
        y[2] = 0.5;
        let command = target(3.);
        let single = supply(y, command, true);
        let alone = rate(y, 3., 6., true);
        y[6] = y[2];
        let both = supply(y, command, true);
        let coupled = rate(y, 3., 6., true);
        assert!(both.bus < single.bus);
        assert!(coupled[2] < alone[2]);
        assert_eq!(coupled[2], coupled[6]);
        let motor_power = both.bus * (both.request[0] * y[2] + both.request[1] * y[6]);
        assert!((V0 * both.source_current - coupled[PASSIVE] - motor_power).abs() < 1e-12);
    }

    #[test]
    fn dropped_losses_or_nonfinite_current_are_detected() {
        let f = &simulate(Case::Nominal, STEPS).unwrap()[40];
        let mut changed = f.state;
        changed[PASSIVE] = 0.;
        assert!(ledger(changed, 6.).err().unwrap().contains("Unbalanced"));
        changed = f.state;
        changed[6] = f64::NAN;
        assert!(ledger(changed, 6.).err().unwrap().contains("Invalid"));
        ledger(f.state, 6.).unwrap();
    }

    #[test]
    fn reconnection_does_not_restore_charge_or_teleport_axes() {
        let x = simulate(Case::Nominal, STEPS).unwrap();
        let cut = simulate(Case::Outage, STEPS).unwrap();
        assert_eq!(x[40].state, cut[40].state);
        assert!(x[40].bus > 5.);
        for frame in &cut[40..70] {
            assert_eq!(frame.bus, 0.);
            assert_eq!(frame.ledger.remaining, cut[40].ledger.remaining);
            assert_eq!(frame.state[0], frame.state[4]);
        }
        assert_eq!(cut[70].ledger.remaining, cut[40].ledger.remaining);
        assert!(cut[70].bus > 5.);
        assert_eq!(cut[70].state[0], cut[70].state[4]);
        assert!(cut[70].state[0].abs() < 0.05);
        assert!(cut[71].state[0] > cut[71].state[4]);
        assert!(cut[47].state[0] < 0.);
        assert!(cut[120].state[0].abs() < 1e-4);
    }

    #[test]
    fn a_smaller_source_budget_changes_motion() {
        let x = simulate(Case::Nominal, STEPS).unwrap();
        let small = simulate(Case::Limited, STEPS).unwrap();
        for (a, b) in x.iter().zip(&small) {
            assert_eq!(a.target, b.target);
        }
        assert!(x[50].state[0].to_degrees() > 55.);
        assert!(small[50].state[0].to_degrees() < 15.);
        assert!(small[120].ledger.remaining < 0.001);
        assert!(x[120].ledger.remaining > 70.);
    }

    #[test]
    fn opposed_motion_preserves_centreline_for_equal_deflections() {
        let mut y = [0.; 11];
        let original = centre(y);
        y[0] = 0.45;
        y[4] = -0.45;
        assert_eq!(centre(y)[0], 0.);
        assert!(centre(y)[1] > original[1]);
        y[4] = y[0];
        assert!(centre(y)[0] < 0.);
    }

    #[test]
    fn argument_contract_and_csv_switch_edges() {
        for bad in [
            "nominal limited",
            "none",
            "--csv --csv",
            "--help outage",
            "--outage",
        ] {
            let words = bad
                .split_whitespace()
                .map(str::to_owned)
                .collect::<Vec<_>>();
            assert!(run(&words).is_err());
        }
        let out = run(&["outage".into(), "--csv".into()]).unwrap();
        let records = out.lines().collect::<Vec<_>>();
        assert_eq!(records.len(), 122);
        assert_eq!(records[0], CSV);
        assert!(records.iter().all(|s| s.split(',').count() == 19));
        assert!(records[40].ends_with(",tracking"));
        assert!(records[41].ends_with(",outage"));
        assert!(records[70].ends_with(",outage"));
        assert!(records[71].ends_with(",tracking"));
    }
}
