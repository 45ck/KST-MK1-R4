"""Regression checks for the exact public record, including counterexamples."""
import csv
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def table(name):
    with (ROOT / 'poses' / (name + '.csv')).open(newline='') as f:
        return list(csv.DictReader(f))


def audit(rows, families, count):
    """Require one matched wearer and equipment row for each sample."""
    pose = {}
    seen = set()
    for r in rows:
        key = (r['case'], int(r['index']))
        identity = (*key, r['kind'])
        if identity in seen:
            raise ValueError('repeated sample')
        seen.add(identity)
        values = tuple(r[k] for k in ('right_deg', 'left_deg', 'bend_deg', 'side_deg',
                                      'x_mm', 'y_mm', 'z_mm'))
        if pose.setdefault(key, values) != values:
            raise ValueError('mismatched pose')
        old, new, keep, lost, added, delta = (int(r[k]) for k in
            ('original', 'candidate', 'persistent', 'removed', 'introduced', 'delta'))
        if (old, new, delta) != (keep + lost, keep + added, added - lost):
            raise ValueError('inconsistent counts')
        a, b = (set(r[k].split()) for k in ('removed_ids', 'introduced_ids'))
        if a & b or (len(a), len(b)) != (lost, added):
            raise ValueError('inconsistent pair IDs')
    expected = {(family, i, kind) for family in families for i in range(count)
                for kind in ('wearer', 'equipment')}
    if seen != expected:
        raise ValueError('missing or unexpected row')


class Samples(unittest.TestCase):
    def test_512_fresh_inputs(self):
        rows = table('holdout')
        audit(rows, ('combined', 'offset'), 256)
        for row in rows:
            self.assertEqual(row['introduced'], '0')
            if row['kind'] == 'wearer':
                self.assertTrue(0 < int(row['candidate']) < int(row['original']))

    def test_c067_shin(self):
        failure, = [r for r in table('challenge') if r['variant'] == 'stable' and
                    r['kind'] == 'wearer' and r['case'] == 'offset' and r['index'] == '67']
        self.assertEqual(failure['introduced_ids'], '4/25')
        review = json.loads((ROOT / 'fit/review.json').read_text())
        self.assertIn([67, [[4, 25]]], review['original_failures'])
        self.assertEqual(review['corrected_failures'], [])

    def test_j114_lower_total_can_conceal_new_pairs(self):
        rows = table('mixed')
        audit(rows, ('joint_shift',), 128)
        changes = [(r['kind'], r['index'], r['original'], r['candidate'], r['introduced_ids'])
                   for r in rows if r['introduced_ids']]
        self.assertEqual(changes, [('equipment', '114', '134', '132', '22/70 22/72')])
        wrist = json.loads((ROOT / 'poses/wrist_test.json').read_text())
        self.assertEqual(wrist['original_to_patch_added'], [])
        self.assertEqual(len(wrist['R4_to_patch_added_at_rest']), 4)

    def test_reject_duplicate(self):
        rows = table('mixed')
        rows[-1] = rows[1]
        with self.assertRaisesRegex(ValueError, 'repeated sample'):
            audit(rows, ('joint_shift',), 128)

    def test_reject_pose_drift(self):
        rows = table('mixed')
        rows[1]['x_mm'] = '99'
        with self.assertRaisesRegex(ValueError, 'mismatched pose'):
            audit(rows, ('joint_shift',), 128)

    def test_reject_erased_cuff_pair(self):
        rows = table('mixed')
        next(r for r in rows if r['introduced_ids'])['introduced_ids'] = '22/70'
        with self.assertRaisesRegex(ValueError, 'inconsistent pair IDs'):
            audit(rows, ('joint_shift',), 128)

    def test_reject_changed_total(self):
        rows = table('mixed')
        rows[0]['candidate'] = '0'
        with self.assertRaisesRegex(ValueError, 'inconsistent counts'):
            audit(rows, ('joint_shift',), 128)
