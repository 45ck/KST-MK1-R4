"""Reproduce J114. Restore only the two cuff groups in memory and examine side effects."""
from sweep import *
from compare import read
sys.path.insert(0,str(ROOT.parent/'fit'))
from test_variants import check
original=readmesh(ROOT/'../fit/mesh.npz');r4=readmesh(ROOT/'../fit/review.npz')
with (ROOT/'mixed.csv').open() as f:rows=[r for r in csv.DictReader(f) if r['kind']=='equipment']
def cfg(r):
 return ('joint_shift',int(r['index']),*[float(r[k+'_deg']) for k in ('right','bend','side','left')],tuple(float(r[k+'_mm']) for k in 'xyz'))
def pairs(points,r):
 m=Test(points);m.baseline=m.evaluate(next(configs()))[0]
 return m.evaluate(cfg(r))[0]
def fmt(s):return sorted([list(p) for p in s])
def rule(s,old):
 if {(22,70),(22,72)}&(s-old):raise ValueError('J114 wrist regression')
r=rows[114];assert int(r['index'])==114
old=pairs(original,r);trial=pairs(r4,r)
assert trial-old=={(22,70),(22,72)}
try:rule(trial,old)
except ValueError as e:assert str(e)=='J114 wrist regression'
else:raise AssertionError('R4 must expose the regression')
patch=list(r4)
for i in (21,29):patch[i]=original[i]
after=pairs(patch,r)
rule(after,old)
neutral=Test(patch).evaluate(next(configs()))[0]
ref=Test(r4).evaluate(next(configs()))[0]
result=dict(case='J114',original_to_R4_added=fmt(trial-old),original_to_patch_added=fmt(after-old),
    R4_to_patch_added_at_same_position=fmt(after-trial),R4_to_patch_removed_at_same_position=fmt(trial-after),R4_to_patch_added_at_rest=fmt(neutral-ref),R4_to_patch_removed_at_rest=fmt(ref-neutral),scope='In-memory cuff rollback on one counterexample and rest. Excluded from the released R4 display. No general clearance claim.')
(ROOT/'wrist_test.json').write_text(json.dumps(result,indent=2))
print(result)
