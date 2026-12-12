"""Uniform independent resizing of connected decorative pieces, with translations.
Every vertex in a connected island gets the same linear map at neutral.
This visual exploration has no loads, manufacturing constraints or tolerance model."""
from reshape import *
from scipy.sparse.csgraph import connected_components
def rigid(raw,pad,penalty,limit=1.28):
 v,f,e,lengths,M=system(raw)
 n,which=connected_components(M,directed=False)
 xyz=v-np.array([v[which==i].mean(0) for i in range(n)])[which]
 radius=np.sqrt(np.bincount(which,weights=(xyz**2).sum(1))/np.bincount(which)).clip(min=5.)
 rows=np.arange(v.size)
 T=sp.csr_matrix((np.r_[np.ones(v.size),(xyz/radius[which,None]).ravel()],
                  (np.tile(rows,2),np.r_[(which[:,None]*3+np.arange(3)).ravel(),n*3+np.repeat(which,3)])),shape=(v.size,n*4))
 def displace(k):return (T@k).reshape(-1,3)
 k=np.zeros(n*4);best=None
 bounds=[(-55.,55.)]*(3*n)+[(-.025*r,(limit-1)*r) for r in radius]
 for it in range(14):
  w=walls(v+displace(k),f,pad+2)
  if len(w)==0:break
  ii=w[:,:3].astype(int).ravel();nn=np.repeat(w[:,3].astype(int),3)
  keys,inv=np.unique(ii*len(N)+nn,return_inverse=True)
  b=np.full(len(keys),-np.inf);np.maximum.at(b,inv,np.repeat(w[:,4],3))
  vert=keys//len(N);nn=keys%len(N)
  D=sp.csr_matrix((N[nn].ravel(),(np.repeat(np.arange(len(nn)),3),(vert[:,None]*3+np.arange(3)).ravel())),shape=(len(nn),v.size))
  h=b+pad-D@v.ravel()
  A=D@T;At=A.T.tocsr()
  weights=np.r_[np.repeat(np.bincount(which),3),np.bincount(which)*1.2]
  pen=penalty*min(1.,.15*2**it)
  def objective(t):
   err=np.minimum(A@t-h,0.)
   return (.5*((t*weights)@t+pen*(err@err)),weights*t+pen*(At@err))
  ans=minimize(objective,k,jac=True,method='L-BFGS-B',bounds=bounds,options=dict(ftol=1e-10,maxiter=100))
  d=ans.x;v1=v+displace(d)
  bad=walls(v1,f,.1)
  score=(len(bad),(d*weights)@d)
  if best is None or score<best[0]:best=score,d.copy()
  if (not len(bad) and it>=1) or np.max(np.abs(k-d))<1e-4:break
  k=d
 if best is not None:k=best[1]
 new=v+displace(k)
 return new[f],len(walls(new,f,.1))
def run_aff(name='uniform',pad=3.5,penalty=400,limit=1.28):
 x=body.copy();rec=[]
 for i in range(12,68):
  raw=x[ids==i];fixed,n=rigid(raw,pad,penalty,limit);x[ids==i]=fixed
  if np.max(np.abs(raw-fixed))>.001:
   dist=np.linalg.norm(raw-fixed,axis=2);print(i+1,groups[i]['key'],n,round(dist.max(),1),flush=True)
   rec.append([i+1,n,round(float(dist.max()),4)])
 assert np.isfinite(x).all()
 np.savez_compressed(P/(name+'.npz'),xyz=x.astype('f'),rgb=mesh['rgb'],part=ids)
 (P/(name+'-settings.json')).write_text(json.dumps(dict(target_mm=pad,weight=penalty,limit=limit,slabs=len(B),planes_per_slab=len(N),columns=['group_id','uncleared_triangle_slab_constraints_at_0.1_mm','max_vertex_displacement_mm'],rows=rec),indent=2))
if __name__=='__main__':run_aff()
