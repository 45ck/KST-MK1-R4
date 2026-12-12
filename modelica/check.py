"""Compare OpenModelica IDA and Rust RK4 on every common sample."""
import argparse
import csv
import io
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
CASES = ("steady", "brake", "load")
COLUMNS = {
    "current": "current_A",
    "speed": "speed_rad_s",
    "rise": "rise_K",
    "source": "input_J",
    "work": "work_J",
    "room": "room_J",
    "residual": "residual_J",
}
SAMPLES = 2001
ABS_TOL = 1e-6


def command(args, cwd=None):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                            timeout=120, check=False)
    if result.returncode:
        raise ValueError(f"{args[0]} failed. {result.stderr[-2000:]} {result.stdout[-1000:]}")
    return result.stdout


def omc_trace(omc):
    with tempfile.TemporaryDirectory(prefix="kestrel-modelica-") as temp:
        work = Path(temp)
        shutil.copyfile(HERE / "KestrelBench.mo", work / "KestrelBench.mo")
        script = (HERE / "run.mos").read_text(encoding="utf-8")
        if sys.platform.startswith("linux") and not shutil.which("clang") and shutil.which("gcc"):
            script = 'setCompiler("gcc");\n' + script
        (work / "run.mos").write_text(script, encoding="utf-8")
        log = command([omc, "run.mos"], cwd=work)
        result = work / "bench_res.csv"
        if not result.is_file() or "The simulation finished successfully." not in log:
            raise ValueError(f"OpenModelica did not complete the simulation. {log[-3000:]}")
        return result.read_text(encoding="utf-8")


def rows(text, expected):
    reader = csv.DictReader(io.StringIO(text))
    names = reader.fieldnames or []
    if len(set(names)) != len(names) or not expected.issubset(names):
        raise ValueError("Missing or duplicate CSV columns")
    data = list(reader)
    if len(data) != SAMPLES or any(None in row or None in row.values() for row in data):
        raise ValueError("Missing, extra or incomplete CSV samples")
    return data


def number(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Nonfinite CSV value")
    return result


def compare(case, modelica, rust):
    if len(modelica) != SAMPLES or len(rust) != SAMPLES:
        raise ValueError("Wrong sample count")
    peaks = dict.fromkeys(COLUMNS.values(), 0.0)
    for n, (a, b) in enumerate(zip(modelica, rust)):
        expected = n / 100
        if max(abs(number(t) - expected) for t in (a["time"], b["time_s"])) > 1e-9:
            raise ValueError(f"Incorrect time at sample {n}")
        for key, field in COLUMNS.items():
            x, y = number(a[f"{case}.{key}"]), number(b[field])
            error = abs(x - y)
            if error > ABS_TOL:
                raise ValueError(f"{case} sample {n}, {field} mismatch: {x} vs {y}")
            if key == "residual" and max(abs(x), abs(y)) > ABS_TOL:
                raise ValueError(f"{case} sample {n}, energy balance failed")
            peaks[field] = max(peaks[field], error)
    return peaks


def negative_controls(modelica, rust):
    """Make sure bad traces fail for the expected reasons."""
    def reject(altered, reason):
        try:
            compare("brake", modelica, altered)
        except ValueError as exc:
            if reason in str(exc):
                return
            raise
        raise ValueError(f"Cross-check accepted a planted error ({reason})")

    reject(rust[:-1], "Wrong sample count")
    for field, value, reason in [
        ("time_s", "10", "Incorrect time"),
        ("speed_rad_s", "nan", "Nonfinite CSV"),
        ("work_J", "0", "work_J mismatch"),
    ]:
        changed = rust.copy()
        changed[1001] = {**rust[1001], field: value}
        reject(changed, reason)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    target = Path(os.environ.get("CARGO_TARGET_DIR", HERE.parent / "target"))
    parser.add_argument("--binary", type=Path, default=target / "debug" / "kestrel",
                        help="Path to a compiled kestrel CLI")
    parser.add_argument("--omc", default="omc", help="OpenModelica executable")
    args = parser.parse_args()
    binary = args.binary.resolve()
    omc = shutil.which(args.omc)
    if not binary.is_file() or not omc:
        parser.error("Build kestrel and provide both --binary and --omc paths, or use the defaults.")
    version = command([Path(omc).resolve(), "--version"]).strip()
    names = {"time"} | {f"{case}.{field}" for case in CASES for field in COLUMNS}
    modelica = rows(omc_trace(Path(omc).resolve()), names)
    results = {}
    for case in CASES:
        rust = rows(command([binary, "motor", case, "--csv"]), {"time_s", *COLUMNS.values()})
        if case == "brake":
            negative_controls(modelica, rust)
        results[case] = compare(case, modelica, rust)
    print(json.dumps({"openmodelica": version, "solver": "ida", "samples_per_case": SAMPLES,
                      "absolute_tolerance": ABS_TOL, "negative_controls_rejected": 4,
                      "max_absolute_difference": results}, indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Motor comparison failed. {exc}")
