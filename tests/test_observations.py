"""FA-01 controls use generated waves only. They are never hardware evidence."""
from contextlib import redirect_stdout
import io
import json
import math
from pathlib import Path
import tempfile
import unittest

from observations import check


def wave(period, fps=120, amplitude=5.0):
    return [(n / fps, amplitude * math.cos(2 * math.pi * n / fps / period))
            for n in range(6 * fps + 1)]


class Observations(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.file = self.root / 'trial.json'
        self.record = dict(kind='synthetic', mass_g=51.836, balance_mm=133,
                           reference_sha256=check.REFERENCE, angle_error_deg=0.01,
                           time_error_s=0.0001, trials=[{} for _ in range(3)])
        self.periods(0.906, 0.907, 0.908)

    def trial(self, i, samples):
        file = self.root / f'synthetic-{i}.csv'
        raw = ('time_s,angle_deg\n' + ''.join(f'{t},{a}\n' for t, a in samples)).encode()
        file.write_bytes(raw)
        self.record['trials'][i] = dict(kind='synthetic', trace=file.name,
                                        trace_sha256=check.digest(raw))

    def periods(self, *values):
        for i, period in enumerate(values):
            self.trial(i, wave(period))

    def run_file(self, expected=0):
        self.file.write_text(json.dumps(self.record))
        buf = io.StringIO()
        with redirect_stdout(buf):
            exit_code = check.main([str(self.file)])
        self.assertEqual(exit_code, expected, buf.getvalue()[:250])
        return json.loads(buf.getvalue())

    def test_no_record_is_not_a_pass(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(check.main([]), 2)
        self.assertEqual(json.loads(buf.getvalue())['decision'], 'no_data')

    def test_independent_harmonics_and_guard(self):
        result = self.run_file()
        self.assertEqual(result['decision'], 'inside_window')
        self.assertEqual(result['provenance'], 'synthetic')
        self.assertFalse(result['independently_verified'])
        for row, period in zip(result['trials'], [0.906, 0.907, 0.908]):
            self.assertAlmostEqual(row['mean_s'], period, places=5)
            self.assertGreaterEqual(row['margin_s'], 2 / 360)
        self.periods(1.010, 1.011, 1.012)
        self.assertEqual(self.run_file(1)['decision'], 'outside_window')
        self.periods(0.950, 0.951, 0.952)
        self.assertEqual(self.run_file(1)['decision'], 'inconclusive')

    def test_nonrepeatable_and_wrong_setup(self):
        self.periods(0.872, 0.907, 0.939)
        self.assertEqual(self.run_file(1)['decision'], 'not_repeatable')
        self.record['mass_g'] = 58
        self.assertEqual(self.run_file(1)['decision'], 'different_setup')
        self.record.update(mass_g=51.836, balance_mm=150)
        self.assertFalse(self.run_file(1)['balance_matches'])

    def test_only_five_crossings_and_touches(self):
        samples = [(t, a if t < 2.25 else min(0, a)) for t, a in wave(0.906)]
        self.trial(2, samples)
        result = self.run_file(1)
        self.assertEqual(result['decision'], 'inconclusive')
        self.assertNotIn('mean_s', result['trials'][2])
        self.assertEqual(result['trials'][2]['crossing_count'], 5)
        self.trial(2, [(t, abs(a)) for t, a in wave(1.0)])
        self.assertEqual(self.run_file(1)['trials'][2]['crossing_count'], 0)

    def test_cannot_relabel_or_reuse_inputs(self):
        self.record['kind'] = 'physical'
        self.assertIn('provenance', self.run_file(2)['error'])
        for t in self.record['trials']:
            t['kind'] = 'physical'
        self.assertIn('filename', self.run_file(2)['error'])
        raw = b'deliberately incomplete dummy capture'
        (self.root / 'same').write_bytes(raw)
        for t in self.record['trials']:
            t.update(source='same', source_sha256=check.digest(raw))
        self.assertIn('Repeated source', self.run_file(2)['error'])
        self.record['trials'][0]['source_sha256'] = 'bad'
        self.assertIn('Source hash', self.run_file(2)['error'])

    def test_same_numeric_data_with_distinct_bytes(self):
        self.periods(0.906, 0.906, 0.908)
        file = self.root / 'synthetic-1.csv'
        other = file.read_bytes().replace(b'\n', b'\r\n')
        file.write_bytes(other)
        self.record['trials'][1]['trace_sha256'] = check.digest(other)
        self.assertIn('Repeated numerical', self.run_file(2)['error'])

    def test_reject_incomplete_or_corrupted_trace(self):
        self.trial(0, wave(0.906, fps=30))
        self.assertIn('60 samples', self.run_file(2)['error'])
        self.trial(0, wave(0.906)[:-4])
        self.assertIn('six-second', self.run_file(2)['error'])
        self.trial(0, [(0, 5), (0.01, float('nan'))])
        self.assertIn('Invalid angle', self.run_file(2)['error'])
        self.trial(0, [(0, 5), (0, 4)])
        self.assertIn('increasing', self.run_file(2)['error'])
        self.trial(0, wave(0.906, amplitude=10.0))
        self.assertIn('Initial angle', self.run_file(2)['error'])
        self.record['trials'][0]['trace_sha256'] = '0' * 64
        self.assertIn('Trace hash', self.run_file(2)['error'])

    def test_reject_changed_prediction_and_missing_coverage(self):
        self.record['reference_sha256'] = '0' * 64
        self.assertIn('Prediction', self.run_file(2)['error'])
        self.record.update(reference_sha256=check.REFERENCE)
        self.record['trials'].pop()
        self.assertIn('three trials', self.run_file(2)['error'])


if __name__ == '__main__':
    unittest.main()
