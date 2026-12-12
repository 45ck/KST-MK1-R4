"""Runner contract tests. External solvers are exercised by their own suites."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import engineering as runner


class EngineeringRunner(unittest.TestCase):
    def test_all_steps_scheduled_once_with_external_tools(self):
        env = {"CARGO_TARGET_DIR": str(Path.cwd() / "custom"), "OMC": "alternative-omc",
               "PYCHRONO_PYTHON": "chrono-python"}
        jobs = list(runner.plan(set(runner.SUITES), env))
        self.assertEqual({s.suite for s in jobs}, set(runner.SUITES))
        self.assertEqual(len(jobs), len(set(s.name for s in jobs)))
        by_name = {s.name: s.command for s in jobs}
        self.assertIn("alternative-omc", by_name["modelica"])
        self.assertEqual(by_name["chrono"][0], "chrono-python")
        self.assertEqual(by_name["release"][-2:], ("--", "check"))
        self.assertNotIn("--write", [word for job in jobs for word in job.command])

    def test_missing_executable_returns_failure_report(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "results.json"
            argv = ["engineering.py", "--suite", "formal", "--report", str(path)]
            with patch.object(runner.sys, "argv", argv), redirect_stdout(StringIO()), \
                    redirect_stderr(StringIO()), patch.object(runner.subprocess, "run",
                                                               side_effect=FileNotFoundError("node")):
                self.assertEqual(runner.main(), 1)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertFalse(data["passed"])
            self.assertIsNone(data["steps"][0]["returncode"])
            self.assertIn("node", data["steps"][0]["failure"])

    def test_interrupted_build_cannot_reuse_old_release(self):
        fake = subprocess.CompletedProcess([], 2, stdout="compiling", stderr="compile failure")
        jobs = list(runner.plan({"modelica", "viewer-data"}, {"CARGO_TARGET_DIR": "target"}))
        with patch.object(runner.subprocess, "run", return_value=fake) as process:
            results = [runner.run_step(step, {}, False) for step in jobs]
            process.assert_called_once()
        self.assertEqual(results[0]["returncode"], 2)
        self.assertEqual(results[0]["stdout"], "compiling")
        self.assertEqual(results[0]["stderr"], "compile failure")
        self.assertTrue(all(not item["passed"] for item in results))
        self.assertTrue(all("older executable" in item["failure"] for item in results[1:]))

    def test_zero_exit_with_ignored_or_missing_tests_fails(self):
        for name, output in [
            ("cargo-tests", "test result: ok. 3 passed; 0 failed; 1 ignored"),
            ("unittest", "Ran 2 tests in 0.12s\nOK (skipped=1)"),
            ("beam-tests", "Ran 0 tests in 0.0s"),
            ("webgl", "SKIP missing WebGL"),
        ]:
            with self.subTest(name=name):
                self.assertTrue(runner.incomplete(name, output))
        self.assertFalse(runner.incomplete("cargo-tests", "test result: ok. 3 passed; 0 ignored"))
        self.assertFalse(runner.incomplete("unittest", "Ran 3 tests in 0.12s\nOK"))


if __name__ == "__main__":
    unittest.main()
