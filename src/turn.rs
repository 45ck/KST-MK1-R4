//! Bounds on a fixed-axis turn of the upright digital display.
//! Horizontal support is linear in (x,y) at a given angle, so only the
//! extreme points of the planar convex hull can limit the opening.
use std::collections::{BTreeMap, BTreeSet};

const FOOTPRINTS: &str = include_str!("../aperture/footprints.csv");
const CASES: &str = include_str!("../aperture/cases.csv");
const EPS: f64 = 1e-8;

#[derive(Default)]
struct Outline {
    height: f64,
    points: Vec<(f64, f64)>,
}

#[derive(Debug, PartialEq)]
struct Envelope {
    left: f64,
    right: f64,
    height: f64,
    left_at: f64,
    right_at: f64,
}

fn number(s: &str) -> Result<f64, String> {
    s.parse::<f64>()
        .ok()
        .filter(|v| v.is_finite())
        .ok_or_else(|| format!("Expected a finite number, got {s:?}"))
}

fn outlines() -> Result<BTreeMap<&'static str, Outline>, String> {
    let mut map = BTreeMap::<_, Outline>::new();
    for row in FOOTPRINTS.lines().skip(1) {
        let fields = row.split(',').collect::<Vec<_>>();
        let [model, x, y, h] = fields[..] else {
            return Err("Invalid footprint row".into());
        };
        let hull = map.entry(model).or_default();
        let height = number(h)?;
        if height <= 0.0 || (!hull.points.is_empty() && height != hull.height) {
            return Err("Inconsistent display height".into());
        }
        hull.height = height;
        hull.points.push((number(x)?, number(y)?));
    }
    let expected = ["mesh", "large", "linked", "stable", "review", "r5"];
    if map.len() != expected.len()
        || expected.iter().any(|key| !map.contains_key(key))
        || map.values().any(|h| h.points.len() < 3)
    {
        return Err("Incomplete display profiles".into());
    }
    Ok(map)
}

impl Outline {
    fn sweep(&self, start: f64, end: f64) -> Result<Envelope, String> {
        if !(-360.0..=360.0).contains(&start)
            || !(start..=360.0).contains(&end)
            || end - start > 360.0
        {
            return Err(
                "Choose ascending angles within -360 to 360 degrees, at most one turn".into(),
            );
        }
        let mut r = Envelope {
            left: f64::INFINITY,
            right: f64::NEG_INFINITY,
            left_at: start,
            right_at: start,
            height: self.height,
        };
        for &(x, y) in &self.points {
            // x cos(a) - y sin(a) has extrema at -atan2(y,x) + k*pi.
            // Both endpoints and every stationary point on the arc matter.
            let phase = (-y).atan2(x).to_degrees();
            for a in [start, end]
                .into_iter()
                .chain((-3..=3).map(|k| phase + 180.0 * k as f64))
            {
                if !(start..=end).contains(&a) {
                    continue;
                }
                let (sin, cos) = a.to_radians().sin_cos();
                let d = x * cos - y * sin;
                if d < r.left {
                    r.left = d;
                    r.left_at = a
                }
                if d > r.right {
                    r.right = d;
                    r.right_at = a
                }
            }
        }
        Ok(r)
    }
}

impl Envelope {
    fn gaps(&self, width: f64, height: f64, shift: f64) -> [f64; 3] {
        [
            width / 2.0 + self.left + shift,
            width / 2.0 - self.right - shift,
            height - self.height,
        ]
    }
}

fn verdict(gaps: [f64; 3]) -> &'static str {
    let limit = gaps.into_iter().fold(f64::INFINITY, f64::min);
    if limit < -EPS {
        "overlap"
    } else if limit <= EPS {
        "touch"
    } else {
        "clear"
    }
}

fn compare(cases: &str) -> Result<String, String> {
    let hulls = outlines()?;
    if cases.lines().next()
        != Some(
            "model,yaw_deg,width_mm,height_mm,offset_mm,left_gap_mm,right_gap_mm,top_gap_mm,result",
        )
    {
        return Err("Unexpected projection table header".into());
    }
    let angles = (0..=90)
        .step_by(5)
        .map(|i| i.to_string())
        .chain(["full turn".into()])
        .collect::<BTreeSet<_>>();
    let mut ids = BTreeSet::new();
    let mut max_error: f64 = 0.0;
    let mut clear = 0;
    let mut r5_cases = 0;
    for (i, line) in cases.lines().enumerate().skip(1) {
        let row = line.split(',').collect::<Vec<_>>();
        let [name, yaw, w, h, d, l, r, t, status] = row[..] else {
            return Err(format!("Bad case {i}"));
        };
        // Canonical fields and unique IDs exhaust exactly 5 × 20 × 4 × 5 inputs.
        if !matches!(name, "mesh" | "large" | "linked" | "stable" | "review")
            || !angles.contains(yaw)
            || !matches!((w, h), ("950" | "1000" | "1050", "2100") | ("1000", "2000"))
            || !matches!(d, "-25" | "-10" | "0" | "10" | "25")
        {
            return Err(format!("Case {i} outside the specified grid"));
        }
        if !ids.insert((name, yaw, w, h, d)) {
            return Err(format!("Repeated case {i}"));
        }
        let (start, end) = if yaw == "full turn" {
            (0.0, 90.0)
        } else {
            let a = number(yaw)?;
            (a, a)
        };
        let expected = [number(l)?, number(r)?, number(t)?];
        // The full R5 vertex calculation in aperture/footprints.py independently
        // verifies that the 400 R4 reference cases still apply to the R5 hull.
        let r5 = (name == "review").then_some("r5");
        for profile in std::iter::once(name).chain(r5) {
            let outline = hulls.get(profile).ok_or("Unknown display")?;
            let bounds = outline.sweep(start, end)?;
            let gaps = bounds.gaps(number(w)?, number(h)?, number(d)?);
            for (a, b) in gaps.into_iter().zip(expected) {
                max_error = max_error.max((a - b).abs())
            }
            if max_error > 5.01e-7 || verdict(gaps) != status {
                return Err(format!("Projection mismatch at case {i} ({profile})"));
            }
            r5_cases += usize::from(profile == "r5");
        }
        clear += usize::from(status == "clear");
    }
    if ids.len() != 2000 || clear != 1260 || r5_cases != 400 {
        return Err("Unexpected projection coverage".into());
    }
    Ok(format!("Display: 2,000 original projections and 400 R5 projections agree with the Python mesh study, maximum rounded gap difference {max_error:.3e} mm"))
}

pub fn check() -> Result<String, String> {
    compare(CASES)
}

pub fn run(args: &[String]) -> Result<String, String> {
    const HELP: &str = "turn [r4|r5] [width_mm height_mm shift_mm [start_deg end_deg]]";
    if matches!(args,[s] if s=="--help") {
        return Ok(HELP.into());
    }
    let (profile, label, args) = match args.split_first() {
        Some((s, rest)) if s == "r5" => ("r5", "R5", rest),
        Some((s, rest)) if s == "r4" => ("review", "R4", rest),
        _ => ("review", "R4", args),
    };
    if !matches!(args.len(), 0 | 3 | 5) {
        return Err(HELP.into());
    }
    let mut config = [1000., 2100., 10., 0., 90.];
    for (s, x) in args.iter().zip(&mut config) {
        *x = number(s)?;
    }
    let [w, h, d, a, b] = config;
    if w <= 0. || h <= 0. || w.max(h).max(d.abs()) > 1e6 {
        return Err("Use positive opening dimensions and distances within 1,000,000 mm".into());
    }
    let profiles = outlines()?;
    let e = profiles
        .get(profile)
        .ok_or("Missing display footprint")?
        .sweep(a, b)?;
    let gaps = e.gaps(w, h, d);
    let [left, right, top] = gaps;
    Ok(format!("{label} display, {a} to {b} deg, {w} x {h} mm, shift {d} mm: {}\nMinimum left {left:.6} mm at {:.4} deg, right {right:.6} mm at {:.4} deg, top {top:.6} mm\nRigid projection only. Excludes wearer motion, opening depth and physical tolerances.",verdict(gaps),e.left_at,e.right_at))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r5_cli_keeps_the_default_at_r4() {
        let usage = run(&["--help".into()]).unwrap();
        assert!(usage.contains("[r4|r5]"));
        let default = run(&[]).unwrap();
        assert!(default.starts_with("R4 display"));
        assert_eq!(default, run(&["r4".into()]).unwrap());
        let args = ["r5", "1000", "2100", "10", "0", "90"].map(String::from);
        let result = run(&args).unwrap();
        assert!(result.starts_with("R5 display"));
        assert!(result.contains("right -1.106630 mm at 12.2085 deg"));
        assert_eq!(result, run(&["r5".into()]).unwrap());
        assert!(run(&["r5".into(), "1000".into()]).is_err());
        assert!(run(&["r6".into()]).is_err());
    }

    #[test]
    fn r5_matches_full_mesh_quarter_turn() {
        // Unreduced R5 vertex projections from aperture/footprints.py.
        let hulls = outlines().unwrap();
        let outline = &hulls["r5"];
        let e = outline.sweep(0., 90.).unwrap();
        assert!((e.left + 480.).abs() < 1e-9);
        assert!((e.right - 491.106_630_243_351_1).abs() < 1e-9);
        assert!((e.right_at - 12.208_513_454_536_622).abs() < 1e-9);
        assert_eq!(e.left_at, 0.);
        assert_eq!(e.height, 2034.);
        assert_eq!(verdict(e.gaps(1000., 2100., 10.)), "overlap");
        assert_eq!(verdict(e.gaps(1000., 2100., 0.)), "clear");
        assert_eq!(verdict(e.gaps(1000., 2100., 500. - e.right)), "touch");
    }

    #[test]
    fn endpoint_only_check_misses_overlap() {
        let profiles = outlines().unwrap();
        let m = &profiles["review"];
        let hits = |a, b| verdict(m.sweep(a, b).unwrap().gaps(1000., 2100., 10.));
        assert_eq!(hits(0., 0.), "clear");
        assert_eq!(hits(90., 90.), "clear");
        assert_eq!(hits(0., 90.), "overlap");
        assert_eq!(hits(0., 10.), "overlap");
        assert_eq!(hits(20., 90.), "clear");
    }
    #[test]
    fn shifting_axis_conserves_total_gap() {
        let profiles = outlines().unwrap();
        for m in profiles.values() {
            for a in -180..180 {
                let e = m.sweep(a as f64, a as f64 + 45.5).unwrap();
                let [l, r, _] = e.gaps(1034., 2110., 0.);
                for d in [-40., -5., 5., 40.] {
                    let [x, y, _] = e.gaps(1034., 2110., d);
                    assert!((x + y - l - r).abs() < 1e-9);
                }
                // Two halves of the arc must have the same envelope as the full arc.
                let l = m.sweep(a as f64, a as f64 + 20.).unwrap();
                let r = m.sweep(a as f64 + 20., a as f64 + 45.5).unwrap();
                assert_eq!(e.left, l.left.min(r.left));
                assert_eq!(e.right, l.right.max(r.right));
            }
        }
    }
    #[test]
    fn rejects_corrupt_case_before_full_check() {
        assert!(compare(&CASES.replacen("-5.0", "5.0", 1))
            .unwrap_err()
            .contains("mismatch"));
        check().unwrap();
    }
    #[test]
    fn checks_height_and_invalid_input() {
        assert_eq!(verdict([3., 3., -0.5]), "overlap");
        assert_eq!(verdict([3., 3., 0.0]), "touch");
        for bad in ["NaN", "-inf", "90000000000", "0", "-1"] {
            assert!(run(&[bad.into(), "2100".into(), "0".into()]).is_err());
        }
    }

    #[test]
    fn equivalent_spelling_cannot_hide_a_missing_position() {
        let bad = CASES.replacen(
            "mesh,0,950,2100,-10,-15.0,5.0,66.0,overlap",
            "mesh,0.0,950,2100,-25,-30.0,20.0,66.0,overlap",
            1,
        );
        assert_ne!(bad, CASES);
        assert!(compare(&bad)
            .unwrap_err()
            .contains("outside the specified grid"));
    }
}
