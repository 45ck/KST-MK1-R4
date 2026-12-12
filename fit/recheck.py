"""R4 removes the replicated registration problem on R3 and screens its mirror.
Compare all offsets on a 5x5x5 lattice, plus the original challenge offsets.
The new sweep used for testing after this selection lives in poses/holdout.py."""
from reshape import *
import csv,sys,itertools
from test_variants import inspect
sys.path.insert(0,str(P.parent/'poses'))
from sweep import Test,readmesh,configs
from scipy.sparse.csgraph import connected_components
from sweep import collide,shape
def graph(x):
 parts=[]
 for i in range(12,74):
  ix=np.flatnonzero(ids==i)
  v,f,e,l,M=system(body[ix]);n,which=connected_components(M,directed=False)
  for j in range(n):parts.append(ix[which[f[:,0]]==j])
 o=[shape(x[ix].reshape(-1,3)) for ix in parts]
 bb=np.array([[x[ix].min((0,1)),x[ix].max((0,1))] for ix in parts])
 edges=set()
 for i,b in enumerate(bb):
  nb=np.flatnonzero(((b[0]<=bb[:,1])&(bb[:,0]<=b[1])).all(1))
  edges.update((i,int(j)) for j in nb if j>i and collide(o[i],o[j]))
 return edges
def counts(e):return set(k for p in e for k in p)
cases=list(csv.DictReader((P.parent/'poses/challenge.csv').open()))
samples=[tuple(float(v[k+'_mm']) for k in 'xyz') for v in cases if v['variant']=='stable' and v['case']=='offset' and v['kind']=='wearer']
assert len(samples)==128
samples+=list(itertools.product((-20,-10,0,10,20),repeat=3))
def run(file):
 t=Test(readmesh(P/(file+'.npz')));t.baseline=t.evaluate(next(configs()))[0]
 return [t.evaluate(('offset',i,0,0,0,0,p))[0] for i,p in enumerate(samples)]
ref=run('mesh');r3=run('stable')
def compare(s):return [(i,sorted(x-y)) for i,(x,y) in enumerate(zip(s,ref)) if x-y]
issues=compare(r3);assert (67,[(4,25)]) in issues
def regression_check(sets):
 if (4,25) in sets[67]-ref[67]:raise ValueError('C067 introduced wearer 4 / equipment 25')
try:regression_check(r3)
except ValueError as e:assert 'C067' in str(e)
else:raise AssertionError('Expected a counterexample in R3')
avoid={j for _,pairs in issues for i,j in pairs}
for a,b in [(19,27),(22,30),(23,31),(25,33),(47,48),(51,55),(60,66)]:
 if avoid&{a,b}:avoid.update([a,b])
x=np.load(P/'stable.npz')['xyz'].astype(float);x[np.isin(ids+1,list(avoid))]=body[np.isin(ids+1,list(avoid))]
np.savez_compressed(P/'review.npz',xyz=x.astype('f'),part=ids,rgb=mesh['rgb'])
r4=run('review');regression_check(r4);assert not compare(r4)
with (P/'stable-edits.csv').open() as f:rows=list(csv.reader(f))
kept=[r for r in rows[1:] if int(r[1]) not in avoid]
with (P/'review-edits.csv').open('w',newline='') as f:csv.writer(f).writerows([rows[0]]+kept)
base=graph(body);edges=graph(x);s=inspect('review')
assert not s['new_pairs'] and not s['normal_turn_over_90']
d=dict(variant='HX-R4',restored_original_groups=sorted(avoid),challenges=len(samples),original_failures=issues,issue67_mm=samples[67],corrected_failures=compare(r4),changed_islands=len(kept),contact_edges=len(edges),added=len(edges-base),lost=len(base-edges),newly_isolated=len(counts(base)-counts(edges)),isolated=646-len(counts(edges)),strict=s)
(P/'review.json').write_text(json.dumps(d,indent=2));print(d)
