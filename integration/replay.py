"""Map the simulated desktop actuators onto R5 and test actual triangle contact."""
import argparse
import csv
import io
import json
import math
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "poses"))
from sweep import Test, configs, readmesh

DEST = ROOT / "integration/telemetry.json"
CASES = ("nominal", "limited", "outage")


def state(model, r):
    """The desk pivots drive the two straight arms. All other joints stay fixed."""
    angles = (r['right_deg'], r['left_deg'])
    if angles == (0., 0.):
        return model.baseline
    return model.evaluate(('rig', r['time_s'], angles[0], 0., 0., angles[1], (0., 0., 0.)))[0]


def run(binary):
    model = Test(readmesh(ROOT / 'fit/r5.npz'))
    model.baseline = model.evaluate(next(configs()))[0]
    if len(model.baseline) != 123 or any(i <= 12 for i, j in model.baseline):
        raise ValueError("R5 resting contacts changed")
    curves = {}
    for case in CASES:
        out = subprocess.run([binary, 'rig', case, '--csv'], capture_output=True,
                             text=True, check=True, timeout=60)
        curve = []
        for n, rec in enumerate(csv.DictReader(io.StringIO(out.stdout))):
            mode = rec.pop('mode')
            row = {k: float(v) for k, v in rec.items()}
            if row['time_s'] != n / 10 or not all(map(math.isfinite, row.values())):
                raise ValueError('Unexpected rig sample')
            contacts = state(model, row)
            wearer = sorted(i*100+j for i, j in contacts if i <= 12)
            added = sorted(i*100+j for i,j in contacts-model.baseline if i>12)
            row = {k: round(v, 12) for k,v in row.items()}
            row.update(mode=mode, wearer_pairs=wearer, added_equipment=added,
                       wearer_count=len(wearer), equipment_count=len(contacts)-len(wearer))
            curve.append(row)
        if len(curve) != 121:
            raise ValueError('Expected 121 samples')
        curves[case] = curve
        flagged = [r for r in curve if r['wearer_count']]
        print(case, 'samples with wearer contact', len(flagged), 'first time (s)',
              flagged[0]['time_s'] if flagged else None, 'max pairs',
              max(r['wearer_count'] for r in curve), 'samples with new equipment pairs',
              sum(bool(r['added_equipment']) for r in curve), flush=True)
    return curves


def compare(reference, actual):
    if set(reference) != set(CASES) or set(actual) != set(CASES):
        raise ValueError("Scenario list differs")
    for case in CASES:
        for i, (a,b) in enumerate(zip(reference[case], actual[case], strict=True)):
            if a.keys() != b.keys():
                raise ValueError(f"Different fields at {case}/{i}")
            for k, v in a.items():
                if type(v) is not type(b[k]) or not (
                    math.isclose(v,b[k],rel_tol=1e-10,abs_tol=1e-9) if isinstance(v,float) else v==b[k]
                ):
                    raise ValueError(f"Different {k} at {case}/{i}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--binary', type=Path, required=True)
    p.add_argument('--write', action='store_true', help='Refresh after reviewing the geometry and traces.')
    args = p.parse_args()
    result = run(args.binary.resolve())
    if args.write:
        DEST.write_text(json.dumps(result, separators=(',',':'),allow_nan=False)+'\n')
    compare(json.loads(DEST.read_text()), result)
    print('Verified 363 samples from the Rust pivot simulation and R5 mesh.')


if __name__ == '__main__':
    main()
