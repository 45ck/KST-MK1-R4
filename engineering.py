"""Run the Kestrel engineering checks without refreshing the stored results."""

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
SUITES = ("rust", "python", "viewer-data", "modelica", "mechanics", "chrono", "rig", "formal", "hdl", "browser")
FLAGS = ("--locked", "--offline")


@dataclass(frozen=True)
class Step:
    suite: str
    name: str
    command: tuple
    needs_binary: bool = False


def environment():
    env = os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1",
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    target = Path(env.get("CARGO_TARGET_DIR") or ROOT / "target").resolve()
    env["CARGO_TARGET_DIR"] = str(target)
    chromium = env.get("CHROMIUM") or env.get("CHROME_BIN") or shutil.which("chromium")
    if chromium:
        env["CHROMIUM"] = env["CHROME_BIN"] = chromium
    return env


def plan(selected, env):
    py = sys.executable
    target = Path(env["CARGO_TARGET_DIR"]) / env.get("CARGO_BUILD_TARGET", "")
    binary = str(target / "release" / ("kestrel.exe" if os.name == "nt" else "kestrel"))
    if "rust" in selected:
        yield Step("rust", "format", ("cargo", "fmt", "--all", "--", "--check"))
        yield Step("rust", "clippy", ("cargo", "clippy", *FLAGS, "--all-targets", "--", "-D", "warnings"))
        yield Step("rust", "cargo-tests", ("cargo", "test", *FLAGS))
        yield Step("rust", "release", ("cargo", "run", "--release", *FLAGS, "--", "check"))
    elif selected.intersection(("modelica", "viewer-data", "rig")):
        yield Step("build", "release", ("cargo", "build", "--release", *FLAGS, "--bin", "kestrel"))
    if "python" in selected:
        yield Step("python", "records", (py, "verify.py"))
        yield Step("python", "unittest", (py, "-m", "unittest", "discover", "-s", "tests", "-v"))
        yield Step("python", "footprints", (py, "aperture/footprints.py"))
    if "viewer-data" in selected:
        yield Step("viewer-data", "motor-data", (py, "viewer/motor_data.py", "--binary", binary), True)
        yield Step("viewer-data", "viewer-build", (py, "viewer/build.py", "--check"), True)
    if "modelica" in selected:
        yield Step("modelica", "modelica", (py, "modelica/check.py", "--binary", binary,
                                           "--omc", env.get("OMC") or "omc"), True)
    if "mechanics" in selected:
        yield Step("mechanics", "beam", (py, "mechanics/check.py"))
        yield Step("mechanics", "beam-tests", (py, "mechanics/test_check.py", "-v"))
    if "chrono" in selected:
        yield Step("chrono", "chrono", (env.get("PYCHRONO_PYTHON") or py, "chrono/check.py", "--json"))
    if "rig" in selected:
        yield Step("rig", "r5-geometry", (py, "fit/build_r5.py"))
        yield Step("rig", "r5-contacts", (py, "fit/audit_r5.py"))
        yield Step("rig", "r5-glb", (py, "glb/test_export.py", "-v"))
        yield Step("rig", "r5-scale", (py, "observations/display/verify.py"))
        yield Step("rig", "independent-dynamics", (py, "integration/check_rig.py", "--binary", binary), True)
        yield Step("rig", "mesh-replay", (py, "integration/replay.py", "--binary", binary), True)
        yield Step("rig", "contact-onset", (py, "integration/onset.py"))
    if "formal" in selected:
        yield Step("formal", "tlc", ("node", "formal/check.cjs"))
    if "hdl" in selected:
        yield Step("hdl", "systemverilog", ("node", "hdl/verify.cjs"))
    if "browser" in selected:
        yield Step("browser", "lab", (py, "viewer/test_view.py"))
        yield Step("browser", "controls", (py, "control/ui.py"))
        yield Step("browser", "motor-panel", (py, "viewer/test_motor.py"))
        yield Step("browser", "rig-panel", (py, "viewer/test_rig.py"))
        yield Step("browser", "webgl", (py, "viewer/test_webgl.py"))


def incomplete(name, output):
    """Some test frameworks exit successfully even if no tests actually ran."""
    if name in {"unittest", "beam-tests", "r5-glb"} and not re.search(r"Ran [1-9]\d* tests? in ", output):
        return "No Python tests ran"
    if name == "cargo-tests" and not re.search(r"test result: ok\. [1-9]\d* passed", output):
        return "No Rust tests ran"
    if re.search(r"(?im)^\s*skip(?:ped)?\b|skipped=[1-9]\d*|\b[1-9]\d* (?:ignored|filtered out)\b", output):
        return "Tests were skipped, ignored or filtered out"
    return ""


def run_step(step, env, release_ok):
    start = time.monotonic()
    rc, out, err, failure = None, "", "", ""
    if step.needs_binary and not release_ok:
        failure = "Release build failed. Refusing to use an older executable."
    elif env.get("PYTHONOPTIMIZE") not in {None, "", "0"}:
        failure = "Unset PYTHONOPTIMIZE so assertions run."
    else:
        try:
            result = subprocess.run(step.command, cwd=ROOT, env=env, capture_output=True,
                                    text=True, encoding="utf-8", errors="replace", check=False)
            rc, out, err = result.returncode, result.stdout, result.stderr
            failure = f"Exit code {rc}" if rc else incomplete(step.name, out + "\n" + err)
        except OSError as exc:
            failure = str(exc)
    return dict(suite=step.suite, name=step.name, command=step.command, returncode=rc,
                stdout=out, stderr=err, seconds=round(time.monotonic() - start, 3),
                passed=not failure, failure=failure)


def execute(selected):
    env = environment()
    report = dict(started_utc=datetime.now(timezone.utc).isoformat(), suites=sorted(selected),
                  steps=[], passed=False)
    release_ok = False
    for step in plan(selected, env):
        print(f"Running {step.name}", flush=True)
        result = run_step(step, env, release_ok)
        report["steps"].append(result)
        if step.name == "release":
            release_ok = result["passed"]
        if not result["passed"]:
            print(f"FAIL {step.name}. {result['failure']}", file=sys.stderr)
            print(result["stdout"] + result["stderr"], file=sys.stderr)
        elif step.name == "release" and result["stdout"]:
            print(result["stdout"].strip())
    report["passed"] = bool(report["steps"]) and all(s["passed"] for s in report["steps"])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False, epilog="""
Default: Rust formatting, Clippy, tests and release checks. Requires Python 3.10+
and Rust with rustfmt and Clippy. Cargo runs offline. Select --all for Python
records, R5 geometry and rig, viewer data, Modelica, CAD/FEA, Chrono, TLC, HDL and browser
tests. External suites require their own tools. Set OMC, PYCHRONO_PYTHON,
TLA2TOOLS_JAR, CHROMIUM or CHROME_BIN as needed. Cargo uses CARGO_TARGET_DIR
or the local target folder. Any missing or failed check gives a nonzero exit.
""")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--all", action="store_true", help="run every suite")
    group.add_argument("--suite", choices=SUITES, action="append", help="choose one suite, repeat to combine")
    parser.add_argument("--report", type=Path, metavar="FILE", help="save stdout, stderr and outcomes as JSON")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Use Python with assertions enabled.")
    if args.report:
        path = args.report.resolve()
        if path.exists() and path.is_relative_to(ROOT) and not path.is_relative_to(ROOT / "output"):
            parser.error("Use a new report path or output/ to protect repository files.")
        if path.is_dir():
            parser.error("The report path is a directory.")
    selected = set(SUITES if args.all else args.suite or ["rust"])
    report = execute(selected)
    if args.report:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    count = sum(s["passed"] for s in report["steps"])
    print(f"{count}/{len(report['steps'])} checks passed.")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
