"""Independent hull sweep versus direct extrema and seeded defect regressions."""
from run import vertices, NAMES,project,sweep,margins,verdict,build
import numpy as np
from scipy.spatial import ConvexHull
import unittest
class Checks(unittest.TestCase):
    def test_side_specific_gap(self):
        v,_=vertices('mesh')
        l,r=project(v,15)
        def rule(fn):self.assertEqual(fn(l,r),'overlap')
        with self.assertRaisesRegex(AssertionError,'clear'):
            rule(lambda l,r:'clear' if r-l<950 else 'overlap')
        rule(lambda l,r:verdict(margins(l,r,2034,950,2100,0)))
    def test_endpoint_only_defect(self):
        v,_=vertices('mesh')
        def rule(fn):
            l,r=fn(v)
            self.assertEqual(verdict(margins(l,r,2034,1000,2100,10)),'overlap')
        with self.assertRaisesRegex(AssertionError,'clear'):
            rule(lambda v:(min(project(v,t)[0] for t in (0,90)),max(project(v,t)[1] for t in (0,90))))
        rule(lambda v:tuple(e[0] for e in sweep(v)))
    def test_independent_rotation(self):
        # The hull cannot remove a more extreme projection of the original mesh.
        # For a 0.01-degree grid the missed interior peak is <= R*(1-cos(0.005°)).
        for name in NAMES:
            v,_=vertices(name);p=v[:,:2];h=p[ConvexHull(p).vertices]
            xy=h[:,0]+1j*h[:,1]
            angles=np.linspace(0,90,9001)
            u=(xy[:,None]*np.exp(1j*np.deg2rad(angles))[None,:]).real
            (l,_),(r,_)=sweep(v)
            e=max(abs(xy))*(1.-np.cos(np.deg2rad(.005)))+1e-9
            self.assertLessEqual(abs(l-u.min()),e);self.assertLessEqual(abs(r-u.max()),e)
            for a in range(0,91,5):
                z=u[:,100*a]
                np.testing.assert_allclose([z.min(),z.max()],project(v,a),rtol=0,atol=1e-9)
    def test_height_and_boundary(self):
        self.assertEqual(verdict(margins(-480,480,2034,1050,2000,0)),'overlap')
        self.assertEqual(verdict(margins(-480,480,2034,960,2100,0)),'touch')
        self.assertEqual(verdict(margins(-480,480,2034,961,2100,0)),'clear')
    def test_cases(self):
        out=build();self.assertEqual(out['sweep_rows'],2000)
        for name,r in out['variants'].items():
            self.assertEqual(r['xyz_spans_mm'][2],2034)
            self.assertAlmostEqual(r['centred_turn_width_mm'],982.2132604867,places=6)
            self.assertGreater(r['poses']['45']['centred_side_gap_950_mm'],43)
if __name__=='__main__':unittest.main(verbosity=2)
