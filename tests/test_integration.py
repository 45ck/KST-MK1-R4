"""Check R5 contacts and the replay comparator against altered traces."""
import copy
import json
import math
import unittest

from integration import replay


class RigReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = json.loads(replay.DEST.read_text(encoding="utf-8"))

    def test_scenario_order_time_and_labels(self):
        expected = ("nominal", "limited", "outage")
        self.assertEqual(tuple(self.saved), expected)
        self.assertEqual(replay.CASES, expected)
        for name, trace in self.saved.items():
            with self.subTest(case=name):
                self.assertEqual([r["time_s"] for r in trace], [n / 10 for n in range(121)])
                modes = ["idle"] * 10 + ["limited" if name == "limited" else "tracking"] * 111
                if name == "outage":
                    modes[40:70] = ["outage"] * 30
                self.assertEqual([r["mode"] for r in trace], modes)
        replay.compare(self.saved, copy.deepcopy(self.saved))

    def test_first_sampled_contacts(self):
        # A first sampled hit only brackets the onset. It does not time continuous contact.
        for name, trace in self.saved.items():
            with self.subTest(case=name):
                self.assertEqual(trace[0]["equipment_count"], 123)
                self.assertTrue(all(not r["wearer_pairs"] for r in trace[:13]))
                self.assertEqual(trace[13]["wearer_pairs"], [120, 128, 149, 153, 536, 939])
                self.assertTrue(all(not r["added_equipment"] for r in trace[:15]))
                self.assertEqual(trace[15]["added_equipment"], [2035, 2838, 3550, 3854])
                for row in trace:
                    self.assertEqual(len(row["wearer_pairs"]), row["wearer_count"])
                    for field, minimum, maximum in [
                        ("wearer_pairs", 1, 12), ("added_equipment", 13, 73)
                    ]:
                        pairs = row[field]
                        self.assertEqual(pairs, sorted(set(pairs)))
                        for pair in pairs:
                            a, b = divmod(pair, 100)
                            self.assertTrue(minimum <= a <= maximum and max(12, a) < b <= 74)

    def test_onset_bracket_directly_from_triangles(self):
        # Bypass the replay cache. Query all group pairs on both sides of each onset.
        model = replay.Test(replay.readmesh(replay.ROOT / "fit" / "r5.npz"))
        rest, queries = model.evaluate(next(replay.configs()))
        self.assertEqual(queries, 2635)
        self.assertEqual(len(rest), 123)
        self.assertFalse(any(a <= 12 for a, _ in rest))
        for name, trace in self.saved.items():
            for n in range(12, 16):
                with self.subTest(case=name, sample=n):
                    row = trace[n]
                    pairs, queries = model.evaluate((
                        "rig", row["time_s"], row["right_deg"], 0., 0.,
                        row["left_deg"], (0., 0., 0.)
                    ))
                    self.assertEqual(queries, 2635)
                    wearer = sorted(100*a + b for a, b in pairs if a <= 12)
                    added = sorted(100*a + b for a, b in pairs - rest if a > 12)
                    self.assertEqual(wearer, row["wearer_pairs"])
                    self.assertEqual(added, row["added_equipment"])
                    self.assertEqual(len(pairs) - len(wearer), row["equipment_count"])

    def test_reject_contact_substitution_without_count_change(self):
        for field, n, substitute in [("wearer_pairs", 13, 119), ("added_equipment", 15, 1427)]:
            with self.subTest(field=field):
                changed = copy.deepcopy(self.saved)
                row = changed["nominal"][n]
                row[field][0] = substitute
                # These are valid group IDs. Totals and sorted order still look correct.
                self.assertEqual(row[field], sorted(set(row[field])))
                self.assertEqual(len(row[field]), len(self.saved["nominal"][n][field]))
                with self.assertRaisesRegex(ValueError, f"{field} at nominal/{n}"):
                    replay.compare(self.saved, changed)

    def test_reject_wrong_pose_or_label(self):
        for key, value in [
            ("right_deg", 60.), ("left_deg", math.nan),
            ("time_s", 4.8), ("mode", "tracking"), ("wearer_count", 10.0)
        ]:
            with self.subTest(field=key):
                changed = copy.deepcopy(self.saved)
                changed["outage"][47][key] = value
                with self.assertRaisesRegex(ValueError, f"{key} at outage/47"):
                    replay.compare(self.saved, changed)

    def test_reject_missing_or_reordered_samples(self):
        for change in ("truncate", "duplicate", "swap", "missing field", "wrong case"):
            with self.subTest(change=change):
                changed = copy.deepcopy(self.saved)
                trace = changed["limited"]
                if change == "truncate":
                    trace.pop()
                elif change == "duplicate":
                    trace.append(trace[-1])
                elif change == "swap":
                    trace[50], trace[51] = trace[51], trace[50]
                elif change == "missing field":
                    del trace[0]["right_deg"]
                else:
                    changed["normal"] = changed.pop("limited")
                with self.assertRaises(ValueError):
                    replay.compare(self.saved, changed)


if __name__ == "__main__":
    unittest.main()
