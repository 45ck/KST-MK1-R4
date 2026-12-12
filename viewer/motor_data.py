"""Build or verify the offline charts against a fresh Rust simulation."""
import argparse
import csv
import io
import json
import math
from pathlib import Path
import subprocess

PATH = Path(__file__).with_name("motor-data.json")
COLUMNS = ("speed_rad_s", "current_A", "rise_K")


def series(binary, name):
    result = subprocess.run(
        [str(binary), "motor", name, "--csv"], text=True, capture_output=True, timeout=45,
        check=True
    )
    table = list(csv.DictReader(io.StringIO(result.stdout)))
    if len(table) != 2001:
        raise ValueError("Incomplete motor record")
    values = []
    for n, row in enumerate(table):
        sample = [float(row[key]) for key in COLUMNS]
        if float(row["time_s"]) != n / 100 or not all(map(math.isfinite, sample)):
            raise ValueError(f"Invalid sample at {n}")
        values.append([round(x, 5) for x in sample])
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    rows = {k: series(args.binary.resolve(), k) for k in ("steady", "load", "brake")}
    if any(v[:1001] != rows["steady"][:1001] for v in rows.values()):
        raise ValueError("Scenarios must coincide up to the switch")
    data = (json.dumps(rows, separators=(",", ":"), allow_nan=False) + "\n").encode()
    if args.write:
        PATH.write_bytes(data)
    elif data != PATH.read_bytes():
        raise SystemExit("The motor data differs from the CLI. Review before regenerating.")
    print("All 6,003 chart samples match the Rust traces at five decimal places.")


if __name__ == "__main__":
    main()
