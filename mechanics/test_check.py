"""Exercise the actual STEP and finite element tools against independent checks."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

if __package__:
    from . import check
else:
    import check


class BeamCheck(unittest.TestCase):
    def test_release_reference(self):
        expected = json.loads(Path(__file__).with_name("reference.json").read_text())
        with TemporaryDirectory() as tmp:
            result = check.benchmark(Path(tmp), check.Beam())
        self.assertEqual(result["input"], expected["input"])
        self.assertAlmostEqual(result["step_inertia_mm4"], 216.0)
        self.assertAlmostEqual(result["exact_tip_mm"], -0.1)
        self.assertEqual(len(result["meshes"]), 6)
        for current, baseline in zip(result["meshes"], expected["meshes"], strict=True):
            self.assertEqual(current["elements"], baseline["elements"])
            self.assertAlmostEqual(current["tip_mm"], baseline["tip_mm"], delta=2e-7)
            self.assertAlmostEqual(current["reaction_nmm"], -30.0, delta=3e-4)

    def test_width_scaling_in_solver(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            values = []
            for width in (12.0, 24.0):
                model, _ = check.step_roundtrip(directory, check.Beam(width_mm=width))
                values.append(check.solve(directory, model, 40)[1])
        self.assertAlmostEqual(values[0] / values[1], 2, delta=1e-5)

    def test_reversed_moment_fails_corrected_moment_passes(self):
        with TemporaryDirectory() as tmp:
            model = check.Beam()
            with self.assertRaisesRegex(ValueError, "wrong sign"):
                check.solve(Path(tmp), model, 10, reverse=True)
            self.assertLess(check.solve(Path(tmp), model, 10)[1], 0)

    def test_bad_inputs(self):
        for length in (0, -1, float("nan"), float("inf")):
            with self.subTest(length=length), self.assertRaises(ValueError):
                check.Beam(length_mm=length)
        for count in (0, -1, 1.25, True):
            with self.subTest(count=count), self.assertRaises(ValueError):
                check.deck(check.Beam(), count)

    def test_bad_results(self):
        valid = "TIP\n" + "".join(f"{i} 0.0 1.0 2.0\n" for i in range(1, 7))
        self.assertEqual(len(check.parse_nodes(valid, "TIP", 1)), 6)
        for bad in ("", "TIP", valid * 2, valid.replace("6 0.", "5 0."),
                    valid.replace("6 0.", "7 0."), valid.replace("1.0", "nan")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check.parse_nodes(bad, "TIP", 1)


if __name__ == "__main__":
    unittest.main()
