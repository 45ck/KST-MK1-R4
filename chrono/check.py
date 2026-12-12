"""Run the FA-01 free pivot and a separate tabletop bounce in Project Chrono."""

import argparse
import json
import math
from pathlib import Path

try:
    import pychrono as ch
except ImportError as exc:
    raise SystemExit(f"Project Chrono required. See chrono/README.md. {exc}") from exc
if not hasattr(ch, "ChSystemNSC"):
    raise SystemExit("Install conda-forge::pychrono. See chrono/README.md.")


REFERENCE = Path(__file__).resolve().parents[1] / "bench" / "reference.json"
STEPS = (0.002, 0.001, 0.0005, 0.00025)
GRAVITY = 9.80665  # m/s²
DROP = 0.10  # m measured from the sphere's bottom to the tabletop
RADIUS = 0.01  # m
V = ch.ChVector3d


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def system():
    model = ch.ChSystemNSC()
    model.SetNumThreads(1, 1, 1)
    model.SetCollisionSystemType(ch.ChCollisionSystem.Type_BULLET)
    model.SetGravitationalAcceleration(V(0, -GRAVITY, 0))
    model.SetSolverType(ch.ChSolver.Type_PSOR)
    return model


def nonlinear_period(inertia, coefficient, angle):
    """Exact undamped pendulum period via the arithmetic-geometric mean."""
    a, b = 1.0, math.cos(angle / 2)
    for _ in range(12):
        a, b = (a + b) / 2, math.sqrt(a * b)
    return 2 * math.pi * math.sqrt(inertia / coefficient) / a


def swing(ref, dt, *, duplicate_offset=False):
    mass = ref["mass_kg"]
    d = ref["distance_m"]
    angle = math.radians(ref["release_deg"])
    inertia = ref["inertia_kg_m2"]
    # Chrono takes inertia about the COM. The input table is about the pivot.
    center_inertia = inertia if duplicate_offset else inertia - mass * d**2
    k = mass * GRAVITY * d
    require(mass > 0 and d > 0 and center_inertia > 0, "invalid mass properties")
    require(0 < angle < math.pi and dt > 0, "invalid starting state")
    theory = nonlinear_period(inertia, k, angle)
    require(abs(theory - ref["ideal_period_s"]) < 1e-10, "reference period drift")

    model = system()
    base = ch.ChBody()
    base.SetFixed(True)
    bob = ch.ChBody()
    bob.SetMass(mass)
    bob.SetInertiaXX(V(center_inertia, center_inertia, center_inertia))
    bob.SetPos(V(d * math.sin(angle), -d * math.cos(angle), 0))
    model.AddBody(base)
    model.AddBody(bob)
    pivot = ch.ChLinkLockRevolute()
    pivot.Initialize(base, bob, ch.ChFramed(V(0, 0, 0), ch.ChQuaterniond(1, 0, 0, 0)))
    model.AddLink(pivot)

    e0 = k * (1 - math.cos(angle))
    max_energy_drift = max_radius_error = 0.0
    crossings = []
    old = bob.GetPos().x
    for i in range(round(ref["window_s"] / dt)):
        model.DoStepDynamics(dt)
        pos = bob.GetPos()
        if old < 0 <= pos.x or old > 0 >= pos.x:
            crossings.append((i + old / (old - pos.x)) * dt)
        old = pos.x
        kinetic = (mass * bob.GetPosDt().Length2()
                   + center_inertia * bob.GetAngVelParent().Length2()) / 2
        potential = mass * GRAVITY * (pos.y + d)
        require(math.isfinite(kinetic + potential + pos.Length()), "nonfinite pivot state")
        max_energy_drift = max(max_energy_drift, abs(kinetic + potential - e0) / e0)
        max_radius_error = max(max_radius_error, abs(pos.Length() - d))

    require(len(crossings) >= 3, "insufficient crossings")
    cycles = (len(crossings) - 1) // 2
    period = (crossings[2 * cycles] - crossings[0]) / cycles
    require(abs(period - theory) < 1e-5, "pivot period outside tolerance")
    times = next(row["crossing_s"] for row in ref["cases"] if row["torque_mNm"] == 0)
    require(len(crossings) == len(times) == 13, "crossing count")
    deviation = max(abs(x - y) for x, y in zip(crossings, times))
    require(deviation <= dt, "pivot crossing differs by more than one step")
    require(max_energy_drift < 0.008, "pivot energy drift")
    require(max_radius_error < 1.1e-7, "pivot radius drift")
    return dict(step_s=dt, period_s=period, crossings=len(crossings),
                period_error_s=abs(period - theory), max_crossing_error_s=deviation,
                max_energy_drift_fraction=max_energy_drift, max_radius_error_m=max_radius_error)


def bounce(dt, restitution, *, recovery=0.0):
    """Return the first rebound trajectory metrics. Keep numerical sink visible."""
    require(0 < restitution < 1 and dt > 0 and recovery >= 0, "invalid bounce parameters")
    model = system()
    model.SetMinBounceSpeed(0.00001)
    model.SetMaxPenetrationRecoverySpeed(recovery)
    material = ch.ChContactMaterialNSC()
    material.SetFriction(0)
    material.SetRestitution(restitution)
    # Chrono applies these process-wide defaults at shape construction time.
    collision = ch.ChCollisionModel
    before = (collision.GetDefaultSuggestedEnvelope(), collision.GetDefaultSuggestedMargin())
    try:
        collision.SetDefaultSuggestedEnvelope(1e-5)
        collision.SetDefaultSuggestedMargin(1e-5)
        ball = ch.ChBodyEasySphere(RADIUS, 1000, False, True, material)
        table = ch.ChBodyEasyBox(0.5, 0.02, 0.5, 1000, False, True, material)
    finally:
        collision.SetDefaultSuggestedEnvelope(before[0])
        collision.SetDefaultSuggestedMargin(before[1])
    ball.SetPos(V(0, DROP + RADIUS, 0))
    table.SetPos(V(0, -0.01, 0))
    table.SetFixed(True)
    model.AddBody(table)
    model.AddBody(ball)

    arrival = math.sqrt(2 * DROP / GRAVITY)
    pre_speed = 0.0
    contact_time = velocity_ratio = None
    apex, sink, contacts = -math.inf, 0.0, 0
    # Capture until the first upward-to-downward velocity reversal.
    for _ in range(math.ceil(4 * arrival / dt)):
        model.DoStepDynamics(dt)
        y = ball.GetPos().y - RADIUS
        speed = ball.GetPosDt().y
        require(math.isfinite(speed + y), "nonfinite bounce state")
        sink = max(sink, -y)
        contacts += int(model.GetNumContacts() > 0)
        if contact_time is None and pre_speed < 0 <= speed:
            require(model.GetNumContacts() > 0, "rebound without a contact")
            contact_time = model.GetChTime()
            velocity_ratio = speed / -pre_speed
        if contact_time is not None:
            apex = max(apex, y)
            if speed <= 0:
                break
        pre_speed = speed
    else:
        raise ValueError("no rebound apex")

    return dict(step_s=dt, restitution=restitution, recovery_m_s=recovery,
                contact_steps=contacts, impact_error_s=abs(contact_time - arrival),
                velocity_ratio=velocity_ratio, max_sink_m=sink,
                apex_m=apex, apex_error_m=abs(apex - restitution**2 * DROP))


def validate_bounce(row):
    stride = math.sqrt(2 * GRAVITY * DROP) * row["step_s"]
    require(row["impact_error_s"] < 2 * row["step_s"], "impact too late or early")
    require(abs(row["velocity_ratio"] - row["restitution"]) < 1e-5, "velocity ratio")
    require(row["max_sink_m"] <= stride, "excess sink")
    # Include a fixed upper limit at the finest step. A broad two-step
    # envelope alone is not sensitive to small errors in rebound height.
    limit = min(2 * stride, 0.0001 if row["step_s"] == STEPS[-1] else 0.001)
    require(row["apex_error_m"] < limit, "rebound apex outside tolerance")


def reject(operation, reason):
    try:
        operation()
    except ValueError as exc:
        if str(exc) != reason:
            raise
        return reason
    raise AssertionError(f"Missed fault. Expected {reason!r}.")


def check():
    ref = json.loads(REFERENCE.read_text(encoding="utf-8"))
    require(ref["reference_gravity_m_s2"] == GRAVITY, "gravity mismatch")
    wrong_axis = reject(lambda: swing(ref, 0.001, duplicate_offset=True),
                        "pivot period outside tolerance")
    pivot = [swing(ref, dt) for dt in STEPS]
    for key in ("period_error_s", "max_crossing_error_s", "max_energy_drift_fraction"):
        require(all(a[key] > b[key] for a, b in zip(pivot, pivot[1:])), key + " failed refinement")
    # A single velocity check misses this error. Require the full apex as well.
    bad = bounce(0.001, 0.25, recovery=0.6)
    recovery = reject(lambda: validate_bounce(bad), "rebound apex outside tolerance")
    sphere = [bounce(dt, e) for dt in STEPS for e in (0.25, 0.5, 0.75)]
    for row in sphere:
        validate_bounce(row)
    return dict(pivot=pivot, sphere=sphere,
                negative_controls=dict(wrong_axis=wrong_axis, recovery=recovery, fault=bad))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print the complete numerical report")
    args = parser.parse_args()
    result = check()
    if args.json:
        print(json.dumps(result, indent=2, allow_nan=False))
    else:
        print("PASS. Four pivot steps, 13 crossings each, 12 sphere cases and two rejected faults.")
