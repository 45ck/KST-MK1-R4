within ;
package KestrelBench "Illustrative off-body DC motor studies"
  model Motor
    parameter Integer scenario(min=0, max=2) = 0 "0 steady, 1 brake, 2 increased load";
    parameter Real voltage(unit="V") = 6;
    parameter Real resistance(unit="Ohm") = 2;
    parameter Real coefficient(unit="1/K") = 0.003;
    parameter Real inductance(unit="H") = 0.04;
    parameter Real torqueConstant(unit="N.m/A") = 0.045;
    parameter Real backEmfConstant(unit="V.s/rad") = torqueConstant "Same value in SI";
    parameter Real inertia(unit="kg.m2") = 0.0015;
    parameter Real drag(unit="N.m.s/rad") = 0.0003;
    parameter Real nominalLoad(unit="N.m.s/rad") = 0.0005;
    parameter Real capacity(unit="J/K") = 12;
    parameter Real conductance(unit="W/K") = 0.25;
    Real current(unit="A", start=0, fixed=true);
    Real speed(unit="rad/s", start=0, fixed=true);
    Real rise(unit="K", start=0, fixed=true) "Rise over fixed ambient temperature";
    Real source(unit="J", start=0, fixed=true) "Energy delivered by ideal supply";
    Real work(unit="J", start=0, fixed=true) "Work on external load";
    Real room(unit="J", start=0, fixed=true) "Heat exported from motor to ambient";
    Real residual(unit="J");
    Real drive(unit="V");
    Real loadDrag(unit="N.m.s/rad");
    Real winding(unit="Ohm");
    Real losses(unit="W");
  equation
    drive = if scenario == 1 and time >= 10 then 0 else voltage;
    loadDrag = if scenario == 2 and time >= 10 then 3 * nominalLoad else nominalLoad;
    winding = resistance * (1 + coefficient * rise);
    inductance * der(current) + winding * current + backEmfConstant * speed = drive;
    inertia * der(speed) + (drag + loadDrag) * speed = torqueConstant * current;
    losses = winding * current ^ 2 + drag * speed ^ 2;
    capacity * der(rise) + conductance * rise = losses;
    der(source) = drive * current;
    der(work) = loadDrag * speed ^ 2;
    der(room) = conductance * rise;
    residual = source - work - room - capacity * rise
      - (inductance * current ^ 2 + inertia * speed ^ 2) / 2;
  end Motor;

  model Comparison
    Motor steady;
    Motor brake(scenario=1);
    Motor load(scenario=2);
    annotation(experiment(StartTime=0, StopTime=20, Interval=0.01, Tolerance=1e-10));
  end Comparison;
end KestrelBench;
