"""Digital costume surface study. No change to reference wearer, topology, grouping or scale.
Distances are millimetres. The solver penalises unequal displacement on short edges.
The objective is a drawing correction. Its weights and the gap target are visual parameters.
"""
import json,numpy as np,os
import scipy.sparse as sp
from pathlib import Path
from scipy.optimize import minimize
from collections import Counter
from scipy.spatial import ConvexHull
P=Path(__file__).parent
mesh=np.load(P/'mesh.npz'); ids=mesh['part']; body=mesh['xyz'].astype(float)
groups=json.loads((P/'parts.json').read_text())
def directions():
 d=[]
 for a in np.arange(24)*np.pi/12:
  for b in np.arctan([-2.,-.65,-.25,0,.25,.65,2.]):
   d.append([np.cos(b)*np.cos(a),np.cos(b)*np.sin(a),np.sin(b)])
 d.extend([[0,0,1],[0,0,-1]])
 return np.asarray(d)
N=directions()
def proxies():
 # Enclose every original wearer triangle in horizontal slabs. Interpolate all edges on the cut planes.
 boxes=[]
 for i in range(12):
  facets=body[ids==i]; v=facets.reshape(-1,3);w=np.roll(facets,1,axis=1).reshape(-1,3)
  lo,hi=v[:,2].min(),v[:,2].max()
  levels=np.linspace(lo,hi,int(np.ceil((hi-lo)/85))+1)
  for a,b in zip(levels,levels[1:]):
   points=[v[(v[:,2]>=a)&(v[:,2]<=b)]]
   for level in (a,b):
    mask=(v[:,2]<level)&(w[:,2]>level)|(v[:,2]>level)&(w[:,2]<level)
    e=v[mask];d=w[mask]-e
    points.append(e+d*((level-e[:,2])/d[:,2])[:,None])
   t=np.vstack(points)
   if len(t):
    boxes.append((i,t.min(0),t.max(0),np.max(t@N.T,axis=0)))
 return boxes
B=proxies()
def walls(v,f,pad):
 # For each close triangle, select a local separating plane of each relevant envelope.
 lo=v[f].min(1);hi=v[f].max(1);out=[]
 for i,l,h,b in B:
  if np.any(l>hi.max(0)+pad) or np.any(h<lo.min(0)-pad):continue
  idx=np.where(((hi+pad>=l)&(lo-pad<=h)).all(1))[0]
  if not len(idx):continue
  a=f[idx];g=(v[a]@N.T).min(1)-b
  k=g.argmax(1);m=g[np.arange(len(idx)),k]<pad
  if m.any():out.append(np.c_[a[m],k[m],b[k[m]],np.full(m.sum(),i)])
 return np.vstack(out) if out else np.empty((0,6))
def system(raw):
 v,f=np.unique(raw.reshape(-1,3),axis=0,return_inverse=True);f=f.reshape(-1,3)
 e=np.unique(np.sort(np.stack([f.ravel(),np.roll(f,1,axis=1).ravel()],1),axis=1),axis=0)
 lengths=np.linalg.norm(v[e[:,0]]-v[e[:,1]],axis=1)
 diff=sp.csr_matrix((np.tile([-1.,1.],len(e)),(np.repeat(np.arange(len(e)),2),e.ravel())),shape=(len(e),len(v)))
 # The displacement length scale smooths the visible contour.
 M=diff.T@sp.diags((18/np.maximum(lengths,2.5))**2)@diff+sp.eye(len(v))
 return v,f,e,lengths,M.tocsr()
def solve(raw,margin,style):
 v,f,e,lengths,M=system(raw)
 delta=np.zeros_like(v); best=None
 for it in range(9):
  w=walls(v+delta,f,margin+1.25)
  if not len(w):break
  # Each triangle must lie wholly outside at least one face of every nearby hull.
  idx,nn=w[:,:3].astype(int).ravel(),np.repeat(w[:,3].astype(int),3)
  lab=idx*len(N)+nn
  keys,inv=np.unique(lab,return_inverse=True)
  thresh=np.full(len(keys),-np.inf);np.maximum.at(thresh,inv,np.repeat(w[:,4],3))
  ii=keys//len(N);k=keys%len(N)
  D=sp.csr_matrix((N[k].ravel(),(np.repeat(np.arange(len(k)),3),(ii[:,None]*3+np.arange(3)).ravel())),shape=(len(k),v.size))
  Dt=D.T.tocsr()
  s=thresh+margin-D@v.ravel()
  penalty=style*min(1.,.2*(it+1))
  def obj(x):
   loss=np.minimum(D@x-s,0.);smooth=(M@x.reshape(-1,3)).ravel()
   return (x@smooth+penalty*(loss@loss))/2,smooth+penalty*(Dt@loss)
  ans=minimize(obj,delta.ravel(),jac=True,method='L-BFGS-B',options=dict(maxiter=155,ftol=2e-9,gtol=1.e-6,maxcor=8))
  d=ans.x.reshape(-1,3)
  bad=walls(v+d,f,.12)
  score=(len(bad),np.sum(d*(M@d)))
  if best is None or score<best[0]:best=score,d.copy()
  if (not len(bad) and it>=2) or np.max(np.abs(delta-d))<1e-4:break
  delta=d
 if best is not None:delta=best[1]
 new=v+delta
 return new[f],len(walls(new,f,.12))
def run(name='revision',pad=2.0,penalty=80):
 x=body.copy();rec=[]
 for i in range(12,68):
  raw=x[ids==i];fixed,n=solve(raw,pad,penalty);x[ids==i]=fixed
  if np.max(np.abs(raw-fixed))>.001:
   dist=np.linalg.norm(raw-fixed,axis=2);print(i+1,groups[i]['key'],n,round(dist.max(),1),flush=True)
   rec.append([i+1,n,round(float(dist.max()),4)])
 assert np.isfinite(x).all()
 np.savez_compressed(P/(name+'.npz'),xyz=x.astype('f'),rgb=mesh['rgb'],part=ids)
 (P/(name+'-settings.json')).write_text(json.dumps(dict(target_mm=pad,weight=penalty,slabs=len(B),planes_per_slab=len(N),columns=['group_id','uncleared_triangle_slab_constraints_at_0.12_mm','max_vertex_displacement_mm'],rows=rec),indent=2))
if __name__=='__main__':run()
