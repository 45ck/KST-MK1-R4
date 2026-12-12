"""R3. Choose which R1 *group* edits to keep. No added pair at any matching state.
A binary covering array probes every combination of the two drawings for any pair.
Only use this for pairwise surface tests where all transforms are prescribed."""
from reshape import *
import csv,sys,itertools
from scipy.optimize import milp,Bounds,LinearConstraint
from scipy.sparse.csgraph import connected_components
sys.path.insert(0,str(P.parent/'poses'))
from compare import read
from sweep import Test,configs,collide,shape
from test_variants import inspect
parts=[]
for i in range(12,74):
 ix=np.flatnonzero(ids==i)
 v,f,e,l,M=system(body[ix]);n,which=connected_components(M,directed=False)
 for j in range(n):parts.append((i,ix[which[f[:,0]]==j]))
def graph(x):
 o=[shape(x[ix].reshape(-1,3)) for i,ix in parts]
 bb=np.array([[x[ix].min((0,1)),x[ix].max((0,1))] for i,ix in parts])
 edges=set()
 for i,b in enumerate(bb):
  nb=np.flatnonzero(((b[0]<=bb[:,1])&(bb[:,0]<=b[1])).all(1))
  edges.update((i,int(j)) for j in nb if j>i and collide(o[i],o[j]))
 return edges
def counts(e):return set(k for p in e for k in p)
def test(x):
 model=Test([x[ids==i].reshape(-1,3) for i in range(74)]);out={}
 for i,c in enumerate(configs()):
  hits,_=model.evaluate(c);out['P%03d'%i]=hits
  if i==0:model.baseline=hits
 return out
def code(x,y,s):return tuple(sorted(set((g,int(g in s)) for g in (x,y) if g in var)))
def sweep(s):return np.where(np.isin(ids,list(s))[:,None,None],r1,body)
r1=np.load(P/'large.npz')['xyz'].astype(float)
var=sorted(set(map(int,ids[np.any(body!=r1,axis=(1,2))])))
old=read(P.parent/'poses/original')[2]
ref=graph(body);bad=set();allowed={}
plans=[set(),set(var)]
for m in range((len(var)-1).bit_length()):
 s={g for i,g in enumerate(var) if (i>>m)&1}
 plans+=[s,set(var)-s]
for a,b in itertools.combinations(var,2):
 assert len({code(a,b,s) for s in plans})==4
for num,s in enumerate(plans):
 x=sweep(s);edges=graph(x)
 for i,j in edges:allowed.setdefault((i,j),set()).add(code(parts[i][0],parts[j][0],s))
 sets=test(x)
 if num==0:assert sets==old
 if num==1:assert sets==read(P.parent/'poses/large')[2] and any(sets[p]-old[p] for p in sets)
 for p in sets:
  for i,j in sets[p]-old[p]:
   term=code(i-1,j-1,s)
   assert term and any(c for _,c in term)
   bad.add(term)
 print('plan',num,'constraints',len(bad),flush=True)
# Conjunction truth values for all edge configurations. Preserve at least one
# neutral neighbour for each formerly connected piece. Penalise changed edges.
clauses=sorted(bad|set.union(*allowed.values()))
cols={t:k+len(var) for k,t in enumerate(clauses)}
n=len(cols)+len(var)
rows=[];low=[];high=[]
def constraint(entries,l,h):
 row=np.zeros(n)
 for k,v in entries:row[k]+=v
 rows.append(row);low.append(l);high.append(h)
for t,k in cols.items():
 terms=[];const=0
 for g,b in t:
  i=var.index(g);c=1 if b else -1
  constraint([(k,1),(i,-c)],-np.inf,1-b)
  terms.append((i,-c));const+=1-b
 constraint([(k,1)]+terms,1-len(t)+const,np.inf)
 if t in bad:constraint([(k,1)],0,0)
for i in counts(ref):
 constraint([(cols[t],1) for edge,ls in allowed.items() if i in edge for t in ls],1,np.inf)
cost=np.zeros(n)
for e,ts in allowed.items():
 for t in ts:cost[cols[t]]+=-1 if e in ref else 1
def hits(v):return Counter(r['equipment_id']-1 for r in json.loads((P/(v+'-strict.json')).read_text())['pairs'])
a,b=hits('mesh'),hits('large')
for k,g in enumerate(var):cost[k]=-10000*(a[g]-b[g])+0.01
sol=milp(cost,integrality=np.ones(n),bounds=Bounds(0,1),constraints=LinearConstraint(np.array(rows),low,high),options={'mip_rel_gap':0.0})
assert sol.success and sol.mip_gap==0
s={i for i,f in zip(var,sol.x) if f>.5}
x=sweep(s);edges=graph(x);sets=test(x)
assert all(not(sets[k]-old[k]) for k in sets) and not counts(ref)-counts(edges)
assert all(abs(sol.x[k]-int(all((i in s)==bool(b) for i,b in t)))<1e-7 for t,k in cols.items())
np.savez_compressed(P/'stable.npz',xyz=x.astype('f'),part=ids,rgb=mesh['rgb'])
strict=inspect('stable')
assert not strict['new_pairs'] and not strict['normal_turn_over_90']
with (P/'large-edits.csv').open() as f:rows=list(csv.reader(f))
with (P/'stable-edits.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(rows[0]);w.writerows(row for row in rows[1:] if int(row[1])-1 in s)
with (P/'stable-graph.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['action','island_A','group_A','island_B','group_B'])
 for a1,b1 in [('added',edges-ref),('lost',ref-edges)]:
  for i,j in sorted(b1):w.writerow([a1,i+1,parts[i][0]+1,j+1,parts[j][0]+1])
d=dict(variant='HX-R3',changed_groups=[i+1 for i in sorted(s)],reverted_groups=[i+1 for i in var if i not in s],changed_islands=sum(int(r[1])-1 in s for r in rows[1:]),plans=len(plans),states=len(sets),forbidden_configurations=len(bad),contact_edges=len(edges),added=len(edges-ref),lost=len(ref-edges),newly_isolated=len(counts(ref)-counts(edges)),isolated=len(parts)-len(counts(edges)),new_contact_occurrences=sum(len(sets[k]-old[k]) for k in sets),strict=strict)
(P/'stable.json').write_text(json.dumps(d,indent=2))
print(d)
