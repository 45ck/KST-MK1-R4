"""Compare references and enforce an identical digital surface-contact graph at rest.
Edges in this diagnostic are never treated as physical fasteners or design intent."""
from choose import *
from test_variants import inspect
def graph(x):
    shapes=[obj(x[idx]) for i,idx in parts]
    bb=np.array([box(x[idx]) for i,idx in parts])
    def near_ids(b):return np.flatnonzero(((b[0]<=bb[:,1])&(bb[:,0]<=b[1])).all(axis=1))
    return {(k,int(j)) for k,b in enumerate(bb) for j in near_ids(b) if j>k and collide(shapes[k],shapes[j])}
def iso(g):return set(range(len(parts)))-{k for edge in g for k in edge}
orig=graph(body)
# Add a choice constraint for each mismatch with a stationary island and each
# incompatible pair of alternatives. Reuse the same candidate menu and objective.
slots=[(k,x[4],x[7]) for x in allopts for k in [x[1]]]+[(k,obj(body[idx]),box(body[idx])) for k,(_,idx) in enumerate(parts) if k not in labels]
bb=np.array([x[2] for x in slots]);order=np.arange(len(slots));kidx=np.array([x[0] for x in slots])
adj=np.zeros((len(parts),len(parts)),bool)
for u,v in orig:adj[u,v]=adj[v,u]=True
for ix,(k,o,b) in enumerate(slots[:len(allopts)]):
    possible=((b[0]<=bb[:,1])&(bb[:,0]<=b[1])).all(axis=1)
    expected=adj[k,kidx]
    for j in np.flatnonzero((possible|expected)&(order>ix)&(kidx!=k)):
        if bool(possible[j] and collide(o,slots[j][1]))!=bool(expected[j]):
            row([(ix,1)]+([(j,1)] if j<len(allopts) else []),0,1 if j<len(allopts) else 0)
import choose
rr,cc,ss=zip(*[(a,b,w) for a,items in enumerate(resources) for b,w in items])
choose.A=sp.coo_matrix((ss,(rr,cc)),shape=(len(resources),n)).tocsr()
second=solve(55,'linked')
second['strict']=inspect('linked')
assert not second['strict']['new_pairs'] and not second['strict']['normal_turn_over_90']
results={'linked_solution':second,'graphs':{}}
with (P/'graph-delta.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f);w.writerow(['variant','action','island_A','group_A','name_A','island_B','group_B','name_B'])
    for v in ['mesh','revision','uniform','small','balanced','large','linked']:
        edges=graph(np.load(P/(v+'.npz'))['xyz'].astype(float))
        results['graphs'][v]=dict(edges=len(edges),added=len(edges-orig),lost=len(orig-edges),isolated=len(iso(edges)),newly_isolated=len(iso(edges)-iso(orig)))
        for action,changes in [('added',edges-orig),('lost',orig-edges)]:
            for u,t in sorted(changes):w.writerow([v,action,u+1,parts[u][0]+1,groups[parts[u][0]]['name'],t+1,parts[t][0]+1,groups[parts[t][0]]['name']])
        if v in ('mesh','linked'):assert orig==edges
assert results['graphs']['large']['lost']>0
(P/'graph.json').write_text(json.dumps(results,indent=2))
print(results)
