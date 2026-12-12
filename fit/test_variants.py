"""Replay unmodified original intersection test inside isolated directories, on each saved input."""
import numpy as np,tempfile,subprocess,json,sys,shutil,csv
from pathlib import Path
P=Path(__file__).parent
ref=json.loads((P/'reference.json').read_text());src=np.load(P/'mesh.npz')
def check(name):
 mesh=P/(name+'.npz')
 with tempfile.TemporaryDirectory() as tmp:
  tmp=Path(tmp);shutil.copyfile(mesh,tmp/'mesh.npz')
  for f in ['parts.json','intersections.py']:shutil.copyfile(P/f,tmp/f)
  subprocess.run([sys.executable,str(tmp/'intersections.py')],check=True,capture_output=True)
  r=json.loads((tmp/'intersections.json').read_text())
  if name=='mesh':assert r==ref
  (P/(name+'-strict.json')).write_text(json.dumps(r,indent=2))
 return r
def tri(x):return np.cross(x[:,1]-x[:,0],x[:,2]-x[:,0])
def ij(d):return {(r['pilot_id'],r['equipment_id']):r['crossing_triangle_pairs'] for r in d['pairs']}
def inspect(name):
 r=check(name);s=ij(r);v=np.load(P/(name+'.npz'))
 for k in ('rgb','part'):assert np.array_equal(v[k],src[k])
 x,y=[z['xyz'].astype(float) for z in [src,v]]
 assert (x[v['part']<12]==y[v['part']<12]).all()
 a,b=tri(x),tri(y);rot=int(np.sum(np.sum(a*b,axis=1)<=0));ratio=np.linalg.norm(b,axis=1)/np.linalg.norm(a,axis=1)
 assert x.shape==y.shape==(56432,3,3) and ratio.min()>0
 dist=np.linalg.norm(x-y,axis=2); d=dict(strict_pairs=len(s),equipment_groups=r['flagged_equipment_groups'],strict_triangles=sum(s.values()),new_pairs=sorted(set(s)-set(ij(ref))),normal_turn_over_90=rot,min_area_ratio=float(ratio.min()),max_area_ratio=float(ratio.max()),max_vertex_shift_mm=float(dist.max()),triangles_changed=int(np.sum(dist.max(1)>0.001)))
 if name in ('small','balanced','large'):assert rot==0 and not d['new_pairs']
 return d
if __name__=='__main__':
 out={n:inspect(n) for n in ['mesh','revision','uniform','small','balanced','large']}
 (P/'variants.json').write_text(json.dumps(out,indent=2))
 s=ij(ref)
 with (P/'pair-register.csv').open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.writer(f);w.writerow(['wearer_id','wearer','equipment_id','equipment','layer']+list(out))
  sq={k:ij(json.loads((P/(k+'-strict.json')).read_text())) for k in out}
  m=json.loads((P/'parts.json').read_text())
  for i in range(1,13):
   for j in range(13,75):w.writerow([i,m[i-1]['name'],j,m[j-1]['name'],m[j-1]['layer']]+[p.get((i,j),0) for p in sq.values()])
 assert len(s)==59 and sum(s.values())==9249
 print(json.dumps(out))
