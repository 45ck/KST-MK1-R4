"""Cross-check released counters, baseline, pose identities, results and source hashes."""
from pathlib import Path
import sys,json,csv,hashlib
if not __debug__: raise RuntimeError("Run with Python assertions enabled.")
K=Path(__file__).resolve().parent
sys.path.insert(0,str(K/'poses'))
from compare import read
from matched import diff,matching
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def js(name):return json.loads((K/name).read_text())
def rows(p):return list(csv.DictReader((K/p).open(encoding='utf-8-sig')))
orig,st,base=read(K/'poses/original')
assert orig==sha(K/'fit/mesh.npz')==js('fit/reference.json')['mesh']
for name,strict,total,added in [('large',25,25,(6,36)),('linked',55,57,(0,6)),('stable',32,34,(0,0)),('review',36,38,(0,0))]:
 z=js('fit/'+name+'-strict.json')
 h,rs,comp=read(K/'poses'/name)
 assert h==sha(K/'fit'/(name+'.npz'))==z['mesh']==js('aperture/results.json')['variants'][name]['sha256']
 assert z['crossing_group_pairs']==strict and z['tested_group_pairs']==744
 assert len(st)==len(rs)==112 and len([p for p in comp['P000'] if p[0]<=12])==total
 assert {(r['pilot_id'],r['equipment_id']) for r in z['pairs']}<={p for p in comp['P000'] if p[0]<=12}
 for x,y in zip(st,rs):matching(x,y)
 rows1=rows('poses/'+name+'/matched.csv');assert len(rows1)==224
 for r in rows1:
  a,b=[{p for p in s[r['pose']] if (p[0]<=12)==(r['kind']=='wearer')} for s in (base,comp)]
  assert all(r[k]==str(v) for k,v in diff(a,b).items())
 assert tuple(sum(int(r['introduced']) for r in rows1 if r['kind']==k) for k in ['wearer','equipment'])==added
 assert len(rows('poses/'+name+'/shoulder-matched.csv'))==183
v=js('fit/review.json');assert len(v['original_failures'])==19 and not v['corrected_failures'] and v['newly_isolated']==0
assert len(rows('poses/challenge.csv'))==1536
held=rows('poses/holdout.csv');assert len(held)==1024
assert all(int(r['candidate'])<int(r['original']) and int(r['candidate'])>0 and not int(r['introduced']) for r in held)
mix=rows('poses/mixed.csv');assert len(mix)==256
assert [(r['kind'],r['index'],r['introduced_ids']) for r in mix if int(r['introduced'])]==[('equipment','114','22/70 22/72')]
assert js('poses/wrist_test.json')['original_to_patch_added']==[]
assert len(rows('fit/pair-register.csv'))==744 and len(rows('aperture/cases.csv'))==2000
assert js('glb/import-results-r4.json')['sha256']==sha(K/'assets/Kestrel-HX-R4.glb')
print('PASS: matched pose identities, neutral crossings, graph constraints, C067, J114, additional samples, mesh and source hashes.')
