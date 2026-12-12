"""Check precision failures and compare both releases with their source data."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from build_r4 import build, SRC, OUT


class Export(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        self.out = self.folder/'model.glb'

    def test_bytes(self):
        for r5 in (False, True):
            with self.subTest(r5=r5):
                build(SRC, self.out, r5=r5)
                reference = OUT.with_name('Kestrel-HX-R5.glb') if r5 else OUT
                self.assertEqual(self.out.read_bytes(), reference.read_bytes())

    def test_orientation_and_collapse(self):
        # A narrow face from an earlier drawing. World-space float32 metres
        # reverse its orientation even though the three points remain distinct.
        sliver = np.array([
            [-218.96853254, -38.17043752, 907.67821843],
            [-219.07792633, -37.58339679, 907.64160709],
            [-218.96289385, -38.20069579, 907.68010680],
        ])
        shutil.copyfile(SRC/'parts.json', self.folder/'parts.json')
        with np.load(SRC/'r5.npz', allow_pickle=False) as mesh:
            data = dict(mesh)
        data['xyz'] = data['xyz'].astype(float)
        data['xyz'][0] = sliver
        for expected in ('Face orientation changed', 'Zero-area face'):
            with self.subTest(expected=expected):
                np.savez(self.folder/'r5.npz', **data)
                with self.assertRaisesRegex(ValueError, expected):
                    build(self.folder, self.out, r5=True)
                self.assertFalse(self.out.exists())
                data['xyz'][0,1] = data['xyz'][0,0]


if __name__ == '__main__':
    unittest.main()
