"""A finite, neutral-pose layout search for the digital prop only.
The wearer and every triangle stay present. Only connected decoration islands
that contact the wearer may change. Admit a new position only after a conservative
triangle-versus-slab test plus a second triangle contact implementation.
"""
import sys,csv,itertools
from pathlib import Path
from reshape import *
from scipy.sparse.csgraph import connected_components
from scipy.optimize import milp,Bounds,LinearConstraint
sys.path.insert(0,str(P.parent/'poses'))
from sweep import shape,collide
def obj(x):return shape(x.reshape(-1,3))
def box(x):return x.min((0,1)),x.max((0,1))
def near(b,c):return np.all(b[1]>=c[0]) and np.all(c[1]>=b[0])
def components():
 for i in range(12,74):
  idx=np.flatnonzero(ids==i)
  v,f,e,l,M=system(body[idx])
  n,which=connected_components(M,directed=False)
  for j in range(n):yield i,idx[which[f[:,0]]==j]
def admissible(z):
 t=z.reshape(-1,3);a=np.arange(len(t)).reshape(-1,3)
 return not len(walls(t,a,.25))
parts=list(components());all0=[obj(body[ids==i]) for i in range(74)]
base={(i,j) for i in range(74) for j in range(max(12,i+1),74) if collide(all0[i],all0[j])}
variants={s:np.load(P/(s+'.npz'))['xyz'] for s in ['slide','tight','uniform','loose']}
def options(k):
 i,idx=parts[k];x=body[idx]
 for kind,raw in variants.items():yield kind,raw[idx]
 for sign in [-1.,1.]:
  for ix in range(3):
   for a in [7.,15.,25.,35.,50.]:
    yield 'translate',x+np.eye(3)[ix]*a*sign
 for factor in [1.07,1.13,1.2,1.27]:
  centre=x.mean((0,1));yield 'expand',centre+(x-centre)*factor
def atbody(o):return tuple(j for j in range(12) if collide(all0[j],o))
allopts=[];optionsby={};varparts=[];touched={};labels={}
for k,(i,idx) in enumerate(parts):
 ref=body[idx];hit=atbody(obj(ref))
 if not hit:continue
 seq=[]
 for name,t in options(k):
  y=t.astype('f').astype(float)
  disp=np.linalg.norm(y-ref,axis=2);mx=disp.max()
  if mx>55.001 or mx<.01:continue
  o=obj(y)
  if atbody(o) or not admissible(y):continue
  rms=np.sqrt((disp*disp).mean())
  seq.append((rms+.12*mx,mx,o,y,name))
 if not seq: continue
 varparts.append(k);best=sorted(seq,key=lambda u:u[0])[:8]
 optionsby[k]=[(0,0,obj(ref),ref,'original')]+best
 touched[k]=hit
fixed={}
for i in range(12,74):
 idx=[idx for k,(j,idx) in enumerate(parts) if j==i and k not in optionsby]
 if idx:fixed[i]=obj(body[np.concatenate(idx)])
# No new equipment group pair may appear in the neutral pose.
for k in varparts:
 i,idx=parts[k];rows=optionsby[k]
 for cost,mx,o,y,name in rows:
  if cost and any(collide(o,other) for j,other in fixed.items() if i!=j and (min(i,j),max(i,j)) not in base):continue
  labels.setdefault(k,[]).append(len(allopts))
  allopts.append((i,k,cost,mx,o,y,name,box(y)))
assert all(allopts[labels[k][0]][2]==0 for k in varparts)
varset=set(varparts);resources=[];lower=[];upper=[]
def row(items,lo,hi):
 resources.append(items);lower.append(lo);upper.append(hi)
for k,opts in labels.items():row([(r,1.) for r in opts],1,1)
for r,(i,k,*_,o,pts,name,b) in enumerate(allopts):
 for q in range(r):
  j,l,_,_,other,_,_,c=allopts[q]
  if k==l or i==j or (min(i,j),max(i,j)) in base:continue
  if near(b,c) and collide(o,other):row([(r,1),(q,1)],0,1)
targets=sorted((i,j) for i,j in base if i<12)
for index,(i,j) in enumerate(targets):
 flag=index+len(allopts)
 for k,(layer,idx) in enumerate(parts):
  if layer!=j:continue
  if k not in varset:
   if collide(all0[i],obj(body[idx])):row([(flag,1.)],1,1)
  elif i in touched[k]:row([(flag,1.),(labels[k][0],-1.)],0,1)
n=len(allopts)+len(targets)
# Lexicographic weights first favour fewer retained wearer pairs, then fewer changed pieces, then small displacements.
r,c,s=zip(*[(a,b,w) for a,items in enumerate(resources) for b,w in items])
A=sp.coo_matrix((s,(r,c)),shape=(len(resources),n)).tocsr()
costs=np.array([0 if d==0 else 1+d/1000 for _,_,d,*_ in allopts]+[10000]*len(targets))
def solve(bound,name):
 lim=np.array([int(row[3]<=bound+.001) for row in allopts]+[1]*len(targets))
 ans=milp(costs,integrality=np.ones(n),bounds=Bounds(0,lim),constraints=LinearConstraint(A,lower,upper),options={'mip_rel_gap':0.0})
 assert ans.success and ans.mip_gap<1e-8
 new=body.copy();recs=[]
 for r in np.flatnonzero(ans.x[:len(allopts)]>.5):
  i,k,c,mx,o,y,kind,bb=allopts[r]
  if c==0:continue
  idx=parts[k][1];new[idx]=y
  u=body[idx].reshape(-1,3);v=y.reshape(-1,3)
  a=u-u.mean(0);b=v-v.mean(0)
  factor=(a*b).sum()/(a*a).sum()
  assert factor>0 and np.abs(a*factor-b).max()<.001
  recs.append([k+1,i+1,groups[i]['name'],kind,len(idx),round(mx,4),round(factor,6),*np.round(v.mean(0)-u.mean(0),6)])
 objs=[obj(new[ids==i]) for i in range(74)]
 pairs={(i,j) for i in range(74) for j in range(max(i+1,12),74) if collide(objs[i],objs[j])}
 assert not pairs-base
 assert sum(i<12 for i,j in pairs)==round(ans.x[len(allopts):].sum())
 recs.sort()
 with (P/(name+'-edits.csv')).open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['mesh_island','group','name','option','triangles','max_shift_mm','uniform_scale','dx_mm','dy_mm','dz_mm']);w.writerows(recs)
 np.savez_compressed(P/(name+'.npz'),xyz=new.astype('f'),rgb=mesh['rgb'],part=ids)
 d=dict(cap_mm=bound,islands=len(parts),variable_islands=len(labels),choices=int(sum(lim[:len(allopts)])),changed_islands=len(recs),changed_triangles=sum(r[4] for r in recs),max_displacement_mm=max([r[5] for r in recs]+[0.]),wearer_pairs=sum(i<12 for i,j in pairs),other_pairs=sum(i>=12 for i,j in pairs),new_pairs=len(pairs-base),finite_mip_gap=float(ans.mip_gap))
 print(name,d,flush=True);return d
report={k:solve(b,k) for k,b in [('unchanged',0),('small',15),('balanced',35),('large',55)]}
assert report['unchanged']['wearer_pairs']==61
(P/'selection.json').write_text(json.dumps(report,indent=2))
