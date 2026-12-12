//! Transient DC motor on a hypothetical inertial bench. See modelica/README.md.
use std::fmt::Write;

pub(crate) const R0: f64 = 2.0;
pub(crate) const ALPHA: f64 = 0.003;
pub(crate) const L: f64 = 0.04;
pub(crate) const K: f64 = 0.045;
pub(crate) const J: f64 = 0.0015;
pub(crate) const B: f64 = 0.0003;
const LOAD: f64 = 0.0005;
pub(crate) const CAPACITY: f64 = 12.0;
pub(crate) const COOLING: f64 = 0.25;
const OUTPUT_DT: f64 = 0.01;
const OUTPUTS: usize = 2000;
const SWITCH: usize = OUTPUTS / 2;
const SUBSTEPS: usize = 20;
const BALANCE_LIMIT: f64 = 1e-7;
const USAGE: &str = "motor [steady|brake|load] [--voltage V] [--csv]";

#[derive(Clone, Copy, Debug, PartialEq)]
enum Case {
    Steady,
    Brake,
    Load,
}

impl Case {
    fn inputs(self, voltage: f64, after: bool) -> (f64, f64) {
        match (self, after) {
            (Self::Brake, true) => (0.0, LOAD),
            (Self::Load, true) => (voltage, 3.0 * LOAD),
            _ => (voltage, LOAD),
        }
    }
}

// Current, angular velocity, temperature rise, input energy,
// work on the external viscous load, heat rejected to the room.
type State = [f64; 6];

/// Shared constitutive law for the single-motor and coupled tabletop studies.
pub(crate) fn resistance_and_loss(i: f64, w: f64, rise: f64, alpha: f64) -> (f64, f64) {
    let r = R0 * (1.0 + alpha * rise);
    (r, r * i * i + B * w * w)
}

fn rate(y: State, voltage: f64, load: f64, alpha: f64) -> State {
    let [i, w, rise, ..] = y;
    let (r, heat) = resistance_and_loss(i, w, rise, alpha);
    [
        (voltage - r * i - K * w) / L,
        (K * i - (B + load) * w) / J,
        (heat - COOLING * rise) / CAPACITY,
        voltage * i,
        load * w * w,
        COOLING * rise,
    ]
}

fn advance(y: State, v: f64, load: f64, alpha: f64, h: f64) -> State {
    let shift = |k: State, step: f64| std::array::from_fn(|n| y[n] + step * k[n]);
    let slope = |state| rate(state, v, load, alpha);
    let a = slope(y);
    let b = slope(shift(a, h / 2.0));
    let c = slope(shift(b, h / 2.0));
    let d = slope(shift(c, h));
    std::array::from_fn(|n| y[n] + h * (a[n] + 2.0 * (b[n] + c[n]) + d[n]) / 6.0)
}

fn residual([i, w, rise, input, work, room]: State) -> f64 {
    input - work - room - CAPACITY * rise - 0.5 * (L * i * i + J * w * w)
}

fn audit(y: State, index: usize) -> Result<f64, String> {
    if !y.iter().all(|x| x.is_finite()) {
        return Err(format!("Nonfinite motor state at sample {index}"));
    }
    let error = residual(y).abs();
    if !error.is_finite() || error > BALANCE_LIMIT {
        return Err(format!(
            "Energy balance error at sample {index}: {error:e} J"
        ));
    }
    Ok(error)
}

fn simulate(case: Case, voltage: f64, alpha: f64, steps: usize) -> Result<Vec<State>, String> {
    if !voltage.is_finite() || voltage.abs() > 12.0 {
        return Err("Voltage must be finite and in the example range -12 to 12 V".into());
    }
    if steps == 0 {
        return Err("Substep count must be positive".into());
    }
    let dt = OUTPUT_DT / steps as f64;
    let mut y = [0.0; 6];
    let mut trace = Vec::with_capacity(OUTPUTS + 1);
    trace.push(y);
    for n in 0..OUTPUTS {
        // Split precisely on the event. The step ending at 10 s uses old inputs.
        let (v, load) = case.inputs(voltage, n >= SWITCH);
        for _ in 0..steps {
            y = advance(y, v, load, alpha, dt);
        }
        audit(y, n + 1)?;
        trace.push(y);
    }
    Ok(trace)
}

// Independent linear step response for the zero-temperature-coefficient case.
// The two real poles and initial derivative fix the amplitudes of each mode.
fn linear_response(voltage: f64, t: f64) -> [f64; 2] {
    let p = R0 / L;
    let q = (B + LOAD) / J;
    let half = -(p + q) / 2.0;
    let gap = (((p - q) / 2.0).powi(2) - K * K / (J * L)).sqrt();
    let (slow, fast) = (half + gap, half - gap);
    let step = |end: f64, initial_slope: f64| {
        let amplitude = (initial_slope + fast * end) / (slow - fast);
        end + amplitude * (slow * t).exp() - (end + amplitude) * (fast * t).exp()
    };
    let final_i = voltage / (R0 + K * K / (B + LOAD));
    [
        step(final_i, voltage / L),
        step(final_i * K / (B + LOAD), 0.0),
    ]
}

fn compare_linear(trace: &[State], voltage: f64) -> Result<f64, String> {
    let mut peak = 0.0_f64;
    for (n, y) in trace.iter().enumerate() {
        for (actual, expected) in y.iter().zip(linear_response(voltage, n as f64 * OUTPUT_DT)) {
            // Scale current by 1 A and angular speed by 1 rad/s near zero.
            let error = (actual - expected).abs() / expected.abs().max(1.0);
            if !error.is_finite() || error > 2e-8 {
                return Err(format!("Linear step response differs at sample {n}"));
            }
            peak = peak.max(error);
        }
    }
    Ok(peak)
}

/// Verify a linear limit, time-step convergence and energy accounting.
pub fn check() -> Result<String, String> {
    let reference = simulate(Case::Steady, 6.0, 0.0, SUBSTEPS)?;
    let linear = compare_linear(&reference, 6.0)?;
    let mut balance = 0.0_f64;
    let mut refinement = 0.0_f64;
    for case in [Case::Steady, Case::Brake, Case::Load] {
        let nominal = simulate(case, 6.0, ALPHA, SUBSTEPS)?;
        let fine = simulate(case, 6.0, ALPHA, 2 * SUBSTEPS)?;
        for (n, (a, b)) in nominal.iter().zip(fine.iter()).enumerate() {
            balance = balance.max(audit(*a, n)?);
            for (x, y) in a.iter().zip(b) {
                let error = (x - y).abs() / y.abs().max(1.0);
                if !error.is_finite() || error > 2e-8 {
                    return Err(format!(
                        "Motor step refinement failed in {case:?} at sample {n}"
                    ));
                }
                refinement = refinement.max(error);
            }
        }
    }
    Ok(format!(
        "DC bench: 3 scenarios x {} samples, max energy residual {balance:.3e} J, scaled step difference {refinement:.3e}, linear reference {linear:.3e}",
        OUTPUTS + 1
    ))
}

/// Return a human summary or a CSV trace. Voltage is the initial signed input.
pub fn run(args: &[String]) -> Result<String, String> {
    let mut case = None;
    let mut voltage = None;
    let mut csv = false;
    let mut args = args.iter().map(String::as_str);
    while let Some(arg) = args.next() {
        match arg {
            "steady" if case.is_none() => case = Some(Case::Steady),
            "brake" if case.is_none() => case = Some(Case::Brake),
            "load" if case.is_none() => case = Some(Case::Load),
            "--csv" if !csv => csv = true,
            "--voltage" if voltage.is_none() => {
                let value = args.next().ok_or("Missing voltage")?;
                voltage = Some(value.parse::<f64>().map_err(|_| "Invalid voltage")?);
            }
            "--help" => return Ok(USAGE.into()),
            _ => {
                return Err(format!(
                    "Unknown or repeated argument {arg}. Usage: {USAGE}"
                ))
            }
        }
    }
    let case = case.unwrap_or(Case::Steady);
    let voltage = voltage.unwrap_or(6.0);
    let trace = simulate(case, voltage, ALPHA, SUBSTEPS)?;
    if csv {
        let mut out =
            String::from("time_s,current_A,speed_rad_s,rise_K,input_J,work_J,room_J,residual_J");
        for (n, y) in trace.iter().enumerate() {
            write!(out, "\n{:.2}", n as f64 * OUTPUT_DT).unwrap();
            for value in y {
                write!(out, ",{value:.14e}").unwrap();
            }
            write!(out, ",{:.14e}", residual(*y)).unwrap();
        }
        return Ok(out);
    }
    let [i, w, rise, input, work, room] = trace[OUTPUTS];
    let peak = trace.iter().map(|y| residual(*y).abs()).fold(0.0, f64::max);
    Ok(format!(
        "{case:?} bench at 20 s, initial {voltage} V\nCurrent {i:.6} A, speed {w:.6} rad/s, rise {rise:.6} K\nInput {input:.6} J, external work {work:.6} J, room heat {room:.6} J\nPeak absolute energy residual {peak:.3e} J. Illustrative simulation only."
    ))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn independent_checks_pass() {
        check().unwrap();
    }

    #[test]
    fn control_detects_missing_energy_and_reversed_speed() {
        let mut reference = simulate(Case::Steady, 6.0, 0.0, SUBSTEPS).unwrap();
        let mut dropped = reference[OUTPUTS];
        dropped[4] = 0.0;
        assert!(audit(dropped, OUTPUTS)
            .unwrap_err()
            .contains("Energy balance"));
        audit(reference[OUTPUTS], OUTPUTS).unwrap();
        reference[1][1] *= -1.0;
        // A speed sign error leaves stored kinetic energy unchanged.
        audit(reference[1], 1).unwrap();
        assert!(compare_linear(&reference, 6.0)
            .unwrap_err()
            .ends_with("sample 1"));
        reference[1][1] *= -1.0;
        compare_linear(&reference, 6.0).unwrap();
    }

    #[test]
    fn step_inputs_change_only_after_ten_seconds() {
        let steady = simulate(Case::Steady, 6.0, ALPHA, SUBSTEPS).unwrap();
        let brake = simulate(Case::Brake, 6.0, ALPHA, SUBSTEPS).unwrap();
        let load = simulate(Case::Load, 6.0, ALPHA, SUBSTEPS).unwrap();
        assert_eq!(steady[..=SWITCH], brake[..=SWITCH]);
        assert_eq!(steady[..=SWITCH], load[..=SWITCH]);
        assert_eq!(brake[SWITCH][3], brake[OUTPUTS][3]);
        assert!(brake[SWITCH + 10][0] < 0.0);
        assert!(brake[OUTPUTS][1].abs() < 0.001);
        assert!(load[OUTPUTS][1] < steady[OUTPUTS][1]);
        assert!(load[OUTPUTS][2] > steady[OUTPUTS][2]);
        assert!(steady[OUTPUTS][0] < linear_response(6.0, 20.0)[0]);
    }

    #[test]
    fn symmetry_and_passivity_at_range_edges() {
        for case in [Case::Steady, Case::Load, Case::Brake] {
            let positive = simulate(case, 12.0, ALPHA, SUBSTEPS).unwrap();
            let negative = simulate(case, -12.0, ALPHA, SUBSTEPS).unwrap();
            for (a, b) in positive.iter().zip(&negative) {
                assert_eq!(a[0], -b[0]);
                assert_eq!(a[1], -b[1]);
                assert_eq!(a[2..], b[2..]);
                assert!(a[2] >= 0.0);
            }
            assert!(positive
                .windows(2)
                .all(|s| (3..6).all(|k| s[1][k] >= s[0][k])));
            assert!(simulate(case, 0.0, ALPHA, SUBSTEPS)
                .unwrap()
                .iter()
                .all(|y| *y == [0.0; 6]));
        }
    }

    #[test]
    fn cli_rejects_bad_inputs_and_exports_complete_trace() {
        for bad in [
            "coast",
            "load steady",
            "--voltage",
            "--voltage xyz",
            "--voltage NaN",
            "--voltage inf",
            "--voltage -12.01",
            "--csv --csv",
            "--voltage 3 --voltage 4",
        ] {
            let args = bad
                .split_whitespace()
                .map(str::to_owned)
                .collect::<Vec<_>>();
            assert!(run(&args).is_err(), "{bad}");
        }
        let csv = run(&["load".to_owned(), "--csv".to_owned()]).unwrap();
        assert_eq!(csv.lines().count(), OUTPUTS + 2);
        assert!(csv.lines().last().unwrap().starts_with("20.00,"));
    }
}
