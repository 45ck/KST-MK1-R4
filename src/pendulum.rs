//! FA-01 passive desk pendulum. SI units internally. No physical calibration.
//! Compare a fixed-step, time-domain integration with two separate Python solvers.

const DRY: &str = include_str!("../bench/sweep.csv");
const DRAG: &str = include_str!("../bench/drag.csv");
const WINDOW_S: f64 = 6.0;
const STEP_S: f64 = 0.001;
const TIME_TOL_S: f64 = 1e-7;
const BALANCE_TOL_J: f64 = 1e-11;

#[derive(Clone, Copy)]
struct Rig {
    inertia: f64,
    gravity: f64,
}

impl Rig {
    // Side and cover pairs are symmetric. Rounded masses from bench/reference.json,
    // axial distances and mean squared radii from bench/design.json.
    fn from_factors(side: f64, cover: f64, seam_g: f64) -> Self {
        let sides_g = 2.0 * 16.302 * side;
        let covers_g = 2.0 * 8.116 * cover;
        Self {
            inertia: 1e-9
                * (sides_g * 21274.6324334845
                    + covers_g * 37395.2005489424
                    + seam_g * 35466.86687670566),
            gravity: 9.80665e-6
                * (sides_g * 110.77604202473107 + (covers_g + seam_g) * 170.6447502548422),
        }
    }

    fn nominal() -> Self {
        Self::from_factors(1.0, 1.0, 3.0)
    }

    fn viscous(self, ratio: f64) -> f64 {
        2.0 * ratio * (self.inertia * self.gravity).sqrt()
    }

    fn energy(self, x: State) -> f64 {
        2.0 * self.gravity * (0.5 * x.angle).sin().powi(2) + 0.5 * self.inertia * x.speed.powi(2)
    }
}

#[derive(Clone, Copy)]
struct State {
    angle: f64,
    speed: f64,
    lost: f64,
}

impl State {
    fn advance(self, slope: Self, dt: f64) -> Self {
        Self {
            angle: self.angle + slope.angle * dt,
            speed: self.speed + slope.speed * dt,
            lost: self.lost + slope.lost * dt,
        }
    }
}

/// A sliding interval has a fixed direction, even in intermediate trial steps.
/// A step past a turn is shortened before accepting the state.
struct Slide {
    rig: Rig,
    signed_dry: f64,
    drag: f64,
}

impl Slide {
    fn derivative(&self, x: State) -> State {
        let resistance = self.signed_dry + self.drag * x.speed;
        State {
            angle: x.speed,
            speed: (-self.rig.gravity * x.angle.sin() - resistance) / self.rig.inertia,
            lost: resistance * x.speed,
        }
    }

    fn step(&self, x: State, dt: f64) -> State {
        let a = self.derivative(x);
        let b = self.derivative(x.advance(a, 0.5 * dt));
        let c = self.derivative(x.advance(b, 0.5 * dt));
        let d = self.derivative(x.advance(c, dt));
        x.advance(a, dt / 6.0)
            .advance(b, dt / 3.0)
            .advance(c, dt / 3.0)
            .advance(d, dt / 6.0)
    }

    fn time_to(&self, x: State, mut hi: f64, after: impl Fn(State) -> bool) -> f64 {
        let mut lo = 0.0;
        for _ in 0..40 {
            let mid = 0.5 * (lo + hi);
            if after(self.step(x, mid)) {
                hi = mid;
            } else {
                lo = mid;
            }
        }
        hi
    }
}

#[derive(Debug)]
struct Trace {
    times: Vec<f64>,
    stopped_s: Option<f64>,
    peak_residual_j: f64,
    dissipated_j: f64,
}

impl Trace {
    fn period(&self, cycles: usize) -> Option<f64> {
        if cycles == 0 {
            return None;
        }
        let last = self.times.get(cycles.checked_mul(2)?)?;
        Some((last - self.times[0]) / cycles as f64)
    }
}

fn simulate(rig: Rig, dry_mnm: f64, ratio: f64, degrees: f64, step: f64) -> Result<Trace, String> {
    if !(0.0..=20.0).contains(&dry_mnm)
        || !(0.0..=0.1).contains(&ratio)
        || !(1.0..=15.0).contains(&degrees)
        || !(0.0001..=0.002).contains(&step)
    {
        return Err(
            "expected dry resistance 0..20 mN m, ratio 0..0.1 and release 1..15 degrees".into(),
        );
    }
    let dry = dry_mnm * 0.001;
    let mut slide = Slide {
        rig,
        signed_dry: -dry,
        drag: rig.viscous(ratio),
    };
    let mut x = State {
        angle: degrees.to_radians(),
        speed: 0.0,
        lost: 0.0,
    };
    let e0 = rig.energy(x);
    let mut trace = Trace {
        times: Vec::new(),
        stopped_s: None,
        peak_residual_j: 0.0,
        dissipated_j: 0.0,
    };
    let mut t: f64 = 0.0;
    let mut direction = -1.0;
    while t < WINDOW_S {
        if x.speed == 0.0 {
            let restoring = -rig.gravity * x.angle.sin();
            if restoring.abs() <= dry + 1e-14 {
                trace.stopped_s = Some(t);
                break;
            }
            direction = restoring.signum();
            slide.signed_dry = direction * dry;
        }
        let mut dt = step.min(WINDOW_S - t);
        let mut y = slide.step(x, dt);
        // Find a reversal first. A centre crossing may precede it in the same step.
        if y.speed * direction <= 0.0 {
            dt = slide.time_to(x, dt, |z| z.speed * direction <= 0.0);
            y = slide.step(x, dt);
            y.speed = 0.0;
        }
        if x.angle * direction < 0.0 && y.angle * direction >= 0.0 {
            let event_dt = slide.time_to(x, dt, |z| z.angle * direction >= 0.0);
            // Exclude a touch at a turning point within numerical resolution.
            if slide.step(x, event_dt).speed.abs() > 2e-6 {
                trace.times.push(t + event_dt);
            }
        }
        let mechanical = rig.energy(y);
        let residual = (mechanical + y.lost - e0).abs();
        if t + dt <= t
            || !residual.is_finite()
            || residual > BALANCE_TOL_J
            || mechanical > rig.energy(x) + BALANCE_TOL_J
            || y.lost + BALANCE_TOL_J < x.lost
        {
            return Err(format!(
                "invalid passive step at {t:.9} s, residual {residual:e} J"
            ));
        }
        trace.peak_residual_j = trace.peak_residual_j.max(residual);
        trace.dissipated_j = y.lost;
        t += dt;
        x = y;
    }
    Ok(trace)
}

fn number(s: &str) -> Result<f64, String> {
    s.parse::<f64>()
        .ok()
        .filter(|x| x.is_finite())
        .ok_or_else(|| format!("expected finite number, got {s:?}"))
}

fn assess(p: Option<f64>, ideal: f64, cycles: usize, fps: usize) -> &'static str {
    match p {
        None => "short",
        Some(v) if (v - ideal).abs() + 2.0 / (cycles * fps) as f64 <= ideal * 0.05 => "inside",
        _ => "outside",
    }
}

fn period_error(p: Option<f64>, expected: &str) -> Result<f64, String> {
    match (p, expected) {
        (None, "") => Ok(0.0),
        (Some(v), s) if !s.is_empty() => {
            let error = (v - number(s)?).abs();
            if error <= TIME_TOL_S {
                Ok(error)
            } else {
                Err(format!("period differs by {error:e} s"))
            }
        }
        _ => Err("timed a missing cycle or lost an available cycle".into()),
    }
}

fn compare_row(row: &str, dry: bool, index: usize) -> Result<f64, String> {
    // R4 fixtures contain bare numeric fields, blanks and unquoted outcome labels.
    let fields: Vec<_> = row.split(',').collect();
    let scale = [0.9, 1.0, 1.1];
    let (rig, torque, ratio, angle, count_col) = if dry {
        let torque = [0.0, 0.1, 0.2, 0.3, 0.35, 0.4, 0.42, 0.45, 0.5, 0.6][index % 10];
        let side = scale[index / 270];
        let cover = scale[index / 90 % 3];
        let seam = 2.0 + (index / 30 % 3) as f64;
        let angle = 4.0 + (index / 10 % 3) as f64;
        if fields.len() != 15
            || [
                number(fields[0])?,
                number(fields[1])?,
                number(fields[2])?,
                number(fields[3])?,
                number(fields[4])?,
            ] != [side, cover, seam, angle, torque]
        {
            return Err("dry grid input mismatch".into());
        }
        (Rig::from_factors(side, cover, seam), torque, 0.0, angle, 6)
    } else {
        let torque = [0.0, 0.1, 0.2, 0.3, 0.35, 0.4, 0.45, 0.5][index / 5];
        let ratio = [0.0, 0.01, 0.025, 0.05, 0.075][index % 5];
        let rig = Rig::nominal();
        if fields.len() != 6
            || number(fields[0])? != torque
            || number(fields[1])? != ratio
            || (number(fields[2])? - rig.viscous(ratio)).abs() > 1e-14
        {
            return Err("drag grid input mismatch".into());
        }
        (rig, torque, ratio, 5.0, 3)
    };
    let out = simulate(rig, torque, ratio, angle, STEP_S)?;
    if fields[count_col].parse::<usize>() != Ok(out.times.len()) {
        return Err("wrong crossing count".into());
    }
    let ideal = simulate(rig, 0.0, 0.0, angle, STEP_S)?
        .period(1)
        .ok_or("no ideal cycle")?;
    let mut err = period_error(out.period(3), fields[if dry { 8 } else { 4 }])?;
    if dry {
        err = err.max(period_error(Some(ideal), fields[5])?);
        err = err.max(period_error(out.period(1), fields[7])?);
        for (col, (cycles, fps)) in [(1, 30), (1, 60), (1, 120), (3, 30), (3, 60), (3, 120)]
            .iter()
            .copied()
            .enumerate()
        {
            if fields[9 + col] != assess(out.period(cycles), ideal, cycles, fps) {
                return Err("wrong timing classification".into());
            }
        }
    } else if fields[5] != assess(out.period(3), ideal, 3, 60) {
        return Err("wrong drag timing classification".into());
    }
    Ok(err)
}

fn verify_fixture(data: &str, dry: bool) -> Result<f64, String> {
    let mut rows = data.lines();
    let header = if dry {
        "side_factor,cover_factor,seams_g,angle_deg,torque_mNm,ideal_s,crossings,period_1_s,period_3_s,cycles1_fps30,cycles1_fps60,cycles1_fps120,cycles3_fps30,cycles3_fps60,cycles3_fps120"
    } else {
        "dry_mNm,viscous_ratio,viscous_Nms_per_rad,crossings,period_3_s,timing_60fps"
    };
    if rows.next() != Some(header) || rows.clone().count() != if dry { 810 } else { 40 } {
        return Err("unexpected bench header or row count".into());
    }
    let mut worst: f64 = 0.0;
    for (index, row) in rows.enumerate() {
        let error = compare_row(row, dry, index)
            .map_err(|msg| format!("bench line {}: {msg}", index + 2))?;
        worst = worst.max(error);
    }
    Ok(worst)
}

/// Compare crossing counts, available periods and sampling outcomes against R4.
pub fn check() -> Result<String, String> {
    let dry = verify_fixture(DRY, true).map_err(|e| format!("dry {e}"))?;
    let drag = verify_fixture(DRAG, false).map_err(|e| format!("drag {e}"))?;
    Ok(format!(
        "pendulum: 810 dry + 40 drag cases agree, maximum period error {:.3e} s",
        dry.max(drag)
    ))
}

/// Arguments are `[dry_mNm [viscous_ratio [release_deg]]]`.
pub fn run(args: &[String]) -> Result<String, String> {
    if matches!(args, [s] if s=="--help") {
        return Ok("pendulum [dry_mNm [viscous_ratio [release_deg]]]".into());
    }
    if args.len() > 3 {
        return Err("usage: pendulum [dry_mNm [viscous_ratio [release_deg]]]".into());
    }
    let mut values = [0.3, 0.025, 5.0];
    for (s, v) in args.iter().zip(&mut values) {
        *v = number(s)?;
    }
    let [dry, ratio, angle] = values;
    let out = simulate(Rig::nominal(), dry, ratio, angle, STEP_S)?;
    let cycles = out.times.len().saturating_sub(1) / 2;
    let period = out
        .period(3)
        .map_or("inconclusive".into(), |v| format!("{v:.9} s"));
    let stop = out
        .stopped_s
        .map_or("none observed".into(), |v| format!("{v:.9} s"));
    let times = out
        .times
        .iter()
        .map(|t| format!("{t:.9}"))
        .collect::<Vec<_>>()
        .join(", ");
    Ok(format!(
        "FA-01 desk simulation over 6 s, dry {dry} mN m, damping ratio {ratio}, release {angle} deg\n\
        {} crossings, {cycles} complete cycles, three-cycle mean {period}\n\
        crossing times (s) [{times}]\nrest time {stop}, dissipated {:.6e} J, peak energy residual {:.3e} J",
        out.times.len(), out.dissipated_j, out.peak_residual_j
    ))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn trace(dry: f64, ratio: f64) -> Trace {
        simulate(Rig::nominal(), dry, ratio, 5.0, STEP_S).unwrap()
    }

    #[test]
    fn passive_reference_grid() {
        check().unwrap();
    }

    #[test]
    fn no_drag_matches_independent_elliptic_series() {
        let x = trace(0.0, 0.0);
        let a = 5.0_f64.to_radians();
        let rig = Rig::nominal();
        let series = std::f64::consts::TAU
            * (rig.inertia / rig.gravity).sqrt()
            * (1.0 + a.powi(2) / 16.0 + 11.0 * a.powi(4) / 3072.0 + 173.0 * a.powi(6) / 737280.0);
        assert_eq!(x.times.len(), 13);
        for (i, t) in x.times.iter().enumerate() {
            assert!((t - (0.25 + i as f64 * 0.5) * series).abs() < 1e-8);
        }
        assert_eq!(x.dissipated_j, 0.0);
        assert!(x.peak_residual_j < 1e-12);
        assert!(x.stopped_s.is_none());
    }

    #[test]
    fn restart_and_grazing_are_distinct_from_stiction() {
        let a = 5.0_f64.to_radians();
        let k = 1e3 * Rig::nominal().gravity;
        let hold = k * a.sin();
        let graze = 2.0 * k * (a / 2.0).sin().powi(2) / a;
        assert_eq!(trace(hold, 0.0).stopped_s, Some(0.0));
        assert!(trace(hold - 1e-5, 0.0).stopped_s.unwrap() > 0.0);
        assert_eq!(trace(graze - 1e-5, 0.0).times.len(), 1);
        assert_eq!(trace(graze, 0.0).times.len(), 0);
        assert_eq!(trace(graze + 1e-5, 0.0).times.len(), 0);
        let t = trace(0.3, 0.025);
        assert!(t.dissipated_j > 0.0);
        assert!(t.stopped_s.unwrap() > *t.times.last().unwrap());
    }

    #[test]
    fn no_invented_cycles_when_only_five_crossings() {
        let short = trace(0.3, 0.05);
        assert_eq!(short.times.len(), 5);
        assert!(short.period(2).is_some());
        assert!(short.period(3).is_none());
        assert!(short.period(0).is_none());
        assert!(short.period(usize::MAX).is_none());
        assert_eq!(trace(0.3, 0.025).times.len(), 7);
    }

    #[test]
    fn convergence_includes_turning_events() {
        for dry in [0.0, 0.3, 0.5] {
            for ratio in [0.0, 0.025, 0.075] {
                let a = trace(dry, ratio);
                let b = simulate(Rig::nominal(), dry, ratio, 5.0, STEP_S / 2.0).unwrap();
                assert_eq!(a.times.len(), b.times.len());
                for (x, y) in a.times.iter().zip(b.times) {
                    assert!((x - y).abs() < 1e-8);
                }
            }
        }
    }

    #[test]
    fn corrupted_grid_is_rejected() {
        let row = DRAG.lines().nth(1).unwrap();
        assert_eq!(
            compare_row(&row.replace(",13,", ",12,"), false, 0).unwrap_err(),
            "wrong crossing count"
        );
        assert!(compare_row(row, false, 1).is_err());
        assert!(compare_row(&row.replace("inside", "outside"), false, 0).is_err());
        assert!(verify_fixture("", false).is_err());
        assert!(period_error(Some(1.0), "NaN").is_err());
    }

    #[test]
    fn cli_domains_and_defaults() {
        assert!(run(&[]).unwrap().contains("7 crossings"));
        assert!(run(&["6".into()]).unwrap().contains("inconclusive"));
        for arg in ["NaN", "inf", "-1", "21", "abc"] {
            assert!(run(&[arg.into()]).is_err());
        }
        assert!(run(&["0".into(), "0.2".into()]).is_err());
        assert!(run(&["0".into(), "0.0".into(), "0".into()]).is_err());
        assert!(run(&vec!["0".into(); 4]).is_err());
        for angle in [1.0, 15.0] {
            for dry in [0.0, 0.5, 20.0] {
                for ratio in [0.0, 0.1] {
                    simulate(Rig::nominal(), dry, ratio, angle, STEP_S).unwrap();
                }
            }
        }
    }
}
