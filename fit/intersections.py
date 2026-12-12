"""Find strict edge to face crossings between the clothed pilot and suit layers."""
import numpy as np,json,hashlib
from pathlib import Path
D=Path(__file__).resolve().parent
def cross(a,b):
 return np.cross(a,b)
def dot(a,b):
 return np.sum(a*b,axis=-1)
def hits(t,u):
 # Edge of t strictly through the interior of triangle u.
 a,b,c=np.moveaxis(u,1,0)
 v=b-a;w=c-a
 found=np.zeros(len(t),bool)
 for k in range(3):
  p=t[:,k];ray=t[:,(k+1)%3]-p
  h=cross(ray,w);det=dot(v,h)
  good=np.abs(det)>1.e-8
  inv=1./np.where(good,det,1.)
  q=p-a;f=dot(q,h)*inv;g=dot(ray,cross(q,v))*inv
  z=dot(w,cross(q,v))*inv
  tol=1.e-6
  found|=good&(f>tol)&(g>tol)&(f+g<1.-tol)&(z>tol)&(z<1.-tol)
 return found
def check(t,u):
 return hits(t,u)|hits(u,t)
def require_separation(t,u):
 if check(t,u).any():raise ValueError('Surface crossing')
a=np.array([[[0.,0.,0.],[0.,4.,0.],[5.,0.,0.]]])
b=np.array([[[1.,1.,-1.],[1.,1.,1.],[1.5,1.5,1.]]])
try:require_separation(a,b)
except ValueError as e:assert str(e)=='Surface crossing'
else:raise RuntimeError('Missed known intersection')
require_separation(a,b+[0,0,3])
src=D/'mesh.npz';z=np.load(src);ids=z['part'];x=z['xyz'].astype(float);m=json.loads((D/'parts.json').read_text())
lo,hi=x.min(1),x.max(1);report=[]
for i in range(12):
 p=np.where(ids==i)[0]
 for j in range(12,len(m)):
  q=np.where(ids==j)[0];r=q[((hi[q]>=lo[p].min(0))&(lo[q]<=hi[p].max(0))).all(1)]
  if not len(r):continue
  n=0
  for s in range(0,len(r),48):
   tt=r[s:s+48];u,v=np.where(((hi[p,None]>=lo[tt])&(lo[p,None]<=hi[tt])).all(2))
   if len(u):n+=int(check(x[p[u]],x[tt[v]]).sum())
  if n:report.append({'pilot':m[i]['name'],'pilot_id':i+1,'layer':m[j]['layer'],'equipment_id':j+1,'group':m[j]['name'],'crossing_triangle_pairs':n})
d={'mesh':hashlib.sha256(src.read_bytes()).hexdigest(),'tested_group_pairs':12*62,'crossing_group_pairs':len(report),'flagged_equipment_groups':len(set(r['equipment_id'] for r in report)),'known_crossing_rejected':True,'translated_control_clear':True,'pairs':report,'scope':'Single digital pose. Crossings between triangle surfaces show overlap in the display. The wearer includes clothes. Gaps, containment, tangency, coplanar faces, hidden fasteners, deformation and motion are outside this test. No safety or fit claim.'}
(D/'intersections.json').write_text(json.dumps(d,indent=2));print(d['crossing_group_pairs'],d['flagged_equipment_groups'])
print(report[:3])
