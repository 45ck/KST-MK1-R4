"""Compare Rust with a second, independently integrated display model."""
import argparse
import csv
import io
import json
from math import cos, degrees, isfinite, radians, sin, sqrt
import os
from pathlib import Path
import subprocess

from scipy.integrate import solve_ivp

ROOT = Path(__file__).resolve().parents[1]
# Read the existing desk reference and P000/P012/P062 instead of copying
# masses or angle targets from the Rust implementation.
REF = json.loads((ROOT / "bench/reference.json").read_text())
M = REF["mass_kg"]
R = REF["distance_m"]
INERTIA = REF["inertia_kg_m2"] + 0.0015
G = REF["reference_gravity_m_s2"] * M * R
with (ROOT / "poses/review/states.csv").open(newline="") as f:
    POSE = {r["pose"]: (radians(float(r["right_forward_deg"])),
                        radians(float(r["left_forward_deg"]))) for r in csv.DictReader(f)}
KEYS = [(0, "P000"), (1, "P000"), (3, "P012"), (5, "P012"),
        (7, "P062"), (9, "P062"), (11, "P000"), (12, "P000")]
HEADER = ("time_s,right_deg,left_deg,target_right_deg,target_left_deg,right_A,left_A,"
          "right_Nm,left_Nm,right_rise_K,left_rise_K,bus_V,remaining_J,drawn_J,"
          "loss_J,residual_J,com_y_mm,com_z_mm,mode").split(",")


def command(t):
    for (start, a), (stop, b) in zip(KEYS, KEYS[1:]):
        if start <= t <= stop:
            u = (t - start) / (stop - start)
            return tuple((1 - u)**2 * (1 + 2*u) * x + u**2 * (3 - 2*u) * y
                         for x, y in zip(POSE[a], POSE[b]))
    raise ValueError(f"No target for t={t}")


def evaluate(t, y, capacitance, on):
    """Energy-state and angular-momentum formulation. No Rust trace inputs."""
    energy, loss, q1, p1, i1, h1, q2, p2, i2, h2 = y
    a, b = command(t)
    w1, w2 = p1 / INERTIA, p2 / INERTIA
    potential = sqrt(2 * energy / capacitance)

    def fraction(goal, pos, vel):
        if not on:
            return 0.
        control = 8 * (goal - pos) - 1.9 * vel + 2 * G / 0.045 * sin(goal)
        return min(1., max(-1., control / 6.))

    f1, f2 = fraction(a, q1, w1), fraction(b, q2, w2)
    # Eliminate rail voltage from the input-current equation.
    flow = ((0.006 * potential + f1 * i1 + f2 * i2) / (1 + 0.006 * 0.15)) if on else 0.
    bus = potential - 0.15 * flow if on else 0.
    rates = [-potential * flow, 0.15 * flow**2 + 0.006 * bus**2]
    for q, w, i, temp, f in ((q1, w1, i1, h1, f1), (q2, w2, i2, h2, f2)):
        resistance = 2. + 0.006 * temp
        heating = resistance * i*i + 0.0003 * w*w
        rates[1] += heating + 0.006 * w*w
        rates.extend((w, 0.045 * i - 0.0063 * w - G * sin(q),
                      (bus * f - resistance * i - 0.045 * w) / 0.04,
                      (heating - temp / 4.) / 12.))
    return rates, bus


def expected(case):
    cap = 0.75 if case == "limited" else 6.
    budget = 18. * cap
    y = [budget] + [0.] * 9
    trace = [y]

    def connected(t):
        return case != "outage" or not 4 <= t < 7

    # Restart integration at every command knot and rail switch.
    breaks = sorted({t for t, _ in KEYS} | {4})
    for start, stop in zip(breaks, breaks[1:]):
        on = connected(start)
        result = solve_ivp(
            lambda t, z: evaluate(t, z, cap, on)[0], (start, stop), y,
            method="DOP853", rtol=2e-11, atol=2e-13, max_step=0.025,
            t_eval=[k / 10. for k in range(10 * start + 1, 10 * stop + 1)]
        )
        if not result.success:
            raise ValueError(result.message)
        trace.extend(result.y.T)
        y = trace[-1]
    if len(trace) != 121:
        raise ValueError("Incomplete reference run")
    for n, state in enumerate(trace):
        t = n / 10
        a, b = command(t)
        e, loss, q1, p1, i1, h1, q2, p2, i2, h2 = state
        _, bus = evaluate(t, state, cap, connected(t))
        recovered = ((p1**2 + p2**2) / (2 * INERTIA) + 0.02 * (i1**2 + i2**2) +
                     G * (2 - cos(q1) - cos(q2)))
        com_y = -M * R * (sin(q1) + sin(q2)) / (2*M + 0.45)
        com_z = (M * (0.66 - R * (cos(q1) + cos(q2))) + 0.45 * 0.15) / (2*M + 0.45)
        mode = ("idle" if t < 1 else "outage" if not connected(t) else
                "limited" if case == "limited" else "tracking")
        yield [t, degrees(q1), degrees(q2), degrees(a), degrees(b), i1, i2, 0.045*i1, 0.045*i2,
               h1, h2, bus, e, budget-e, loss, budget-e-loss-recovered,
               1000*com_y, 1000*com_z, mode]


def compare(actual, reference):
    if len(actual) != len(reference):
        raise ValueError("Wrong sample count")
    peak = {k: 0. for k in HEADER[:-1]}
    for n, (a, b) in enumerate(zip(actual, reference)):
        if len(a) != len(HEADER) or a[-1] != b[-1]:
            raise ValueError(f"Incorrect mode or width at sample {n}")
        for key, val, truth in zip(HEADER[:-1], a, b):
            err = abs(float(val) - truth)
            tol = (1e-12 if key == "time_s" else 1e-7 if key == "residual_J" else 2e-6)
            if not isfinite(err) or err > tol:
                raise ValueError(f"{key} mismatch at sample {n}")
            peak[key] = max(peak[key], err)
    return peak


def reject_mutations(actual, reference):
    for key, n, val, reason in (("mode", 40, "tracking", "mode"),
                                ("bus_V", 41, "6", "bus_V"),
                                ("left_deg", 85, actual[85][1], "left_deg"),
                                ("loss_J", 80, "0", "loss_J"),
                                ("right_rise_K", 5, "NaN", "right_rise_K")):
        altered = [row[:] for row in actual]
        altered[n][HEADER.index(key)] = val
        try:
            compare(altered, reference)
        except ValueError as exc:
            if reason not in str(exc):
                raise
        else:
            raise ValueError(f"Accepted altered {key}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    target = Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "target"))
    parser.add_argument("--binary", type=Path, default=target / "release" / "kestrel")
    args = parser.parse_args()
    results = {}
    for scenario in ("nominal", "limited", "outage"):
        out = subprocess.run([args.binary.resolve(), "rig", scenario, "--csv"],
                             check=True, text=True, capture_output=True, timeout=30)
        reader = csv.reader(io.StringIO(out.stdout))
        if next(reader, None) != HEADER:
            raise ValueError("Wrong header")
        rows = list(reader)
        oracle = list(expected(scenario))
        if scenario == "outage":
            reject_mutations(rows, oracle)
        results[scenario] = compare(rows, oracle)
    print(json.dumps(dict(samples_per_run=121, checked_fields=18, rejected_mutations=5,
                          max_absolute_difference=results), indent=2, allow_nan=False))
