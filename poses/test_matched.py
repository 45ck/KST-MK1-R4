"""Project Kestrel HX-R1 regression checks. Run after matched.py."""
import unittest,json,csv
from matched import ROOT,matching,diff
from compare import read
class Contacts(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.original=read(ROOT/'original')
        c.candidate=read(ROOT/'large')
        c.report=json.loads((ROOT/'large/matched.json').read_text())
    def test_pose_parameter_drift(self):
        a=self.original[1][1];b=self.candidate[1][1]
        with self.assertRaisesRegex(ValueError,'right_forward_deg'):matching(a,dict(b,right_forward_deg='999'))
        matching(a,b)
    def test_count_only_shortcut_misses_contact_swap(self):
        a=self.original[2]['P036'];b=self.candidate[2]['P036']
        a,b=[{p for p in grp if p[0]<=12} for grp in [a,b]]
        def check(ids):self.assertEqual(ids,{(5,50),(9,54)},'missed sleeves')
        with self.assertRaisesRegex(AssertionError,'missed sleeves'):check(set() if len(b)<len(a) else b-a)
        check(b-a)
        self.assertEqual(diff(a,b)['introduced'],2)
    def test_replay_every_delta(self):
        with (ROOT/'large/matched.csv').open() as f:records=list(csv.DictReader(f))
        self.assertEqual(len(records),224)
        for r in records:
            a,b=[{p for p in m[2][r['pose']] if (p[0]<=12)==(r['kind']=='wearer')} for m in (self.original,self.candidate)]
            decode=lambda s:{tuple(map(int,q.split('/'))) for q in s.split()}
            self.assertEqual(a-decode(r['removed_ids'])|decode(r['introduced_ids']),b)
            self.assertEqual(len(b)-len(a),int(r['delta']))
            self.assertLess(len(b),len(a))
    def test_shoulder_sweep(self):
        s=self.report['shoulder']
        self.assertEqual([s['samples'],s['introduced'],s['original_median'],s['candidate_median']],[183,0,63,27])
        self.assertEqual(self.report['first_extra_vs_own_rest'],{'-20':[5.25]*2,'0':[6.25]*2,'20':[9.25]*2})
    def test_recurrence(self):
        self.assertEqual([self.report[k] for k in ['neutral_wearer_removed','reappearing_in_motion','reappearing_anywhere']],[36,8,36])
        self.assertEqual(self.report['wearer']['introduced_at'],['P036','P081','P088','P089'])
if __name__=='__main__':unittest.main(verbosity=2)
