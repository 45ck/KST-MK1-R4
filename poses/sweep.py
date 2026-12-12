"""Contact diagnostic for the Project Kestrel display model. No physical performance model."""
import argparse,csv,hashlib,json,math,sys
from functools import lru_cache
from pathlib import Path
from importlib.metadata import version
import numpy as np
import fcl

ROOT=Path(__file__).resolve().parent
IDENTITY=(np.eye(3),np.zeros(3))
REQUEST=fcl.CollisionRequest(num_max_contacts=1)
BODY=12
N=74
def readmesh(filename):
    with np.load(filename,allow_pickle=False) as d:
        xyz=np.asarray(d['xyz'],dtype=np.float64); ids=d['part']
        assert set(np.unique(ids))==set(range(N))
        assert xyz.shape==(len(ids),3,3) and np.isfinite(xyz).all()
        return [xyz[ids==i].reshape(-1,3) for i in range(N)]
def shape(points):
    # One indexed triangle per original triangle. Preserve seams and contact points.
    model=fcl.BVHModel()
    model.beginModel(len(points)//3,len(points))
    model.addSubModel(np.ascontiguousarray(points),np.arange(len(points),dtype=np.int32).reshape(-1,3))
    model.endModel()
    return fcl.CollisionObject(model)
def collide(a,b):
    return bool(fcl.collide(a,b,REQUEST,fcl.CollisionResult()))
def contacts(a,b):
    result=fcl.CollisionResult()
    fcl.collide(a,b,fcl.CollisionRequest(num_max_contacts=256,enable_contact=True),result)
    return result.contacts
def negchecks():
    t=np.array([[0.,0,0],[2,0,0],[0,2,0]])
    e=np.array([[.25,.25,1],[.25,.25,-1],[.5,.25,-1]])
    surface=shape(t)
    def separated(tri):
        if collide(surface,shape(tri)): raise ValueError("Embedded test surface")
    try: separated(e)
    except ValueError as ex: assert str(ex)=="Embedded test surface"
    else: raise AssertionError("Embedded test surface went undetected")
    separated(e+[0,0,2])
    touch=shape(e+[0,0,1])
    assert collide(surface,touch)
    assert all(abs(c.penetration_depth)<1e-9 for c in contacts(surface,touch))
    return ['planted crossing rejected','translated original clear','tangent counted separately']
def transform(rx,ry,origin):
    cx,sx=math.cos(math.radians(rx)),math.sin(math.radians(rx))
    cy,sy=math.cos(math.radians(ry)),math.sin(math.radians(ry))
    rot=np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])@np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]])
    return rot,origin-rot@origin
def compose(a,b):
    return a[0]@b[0],a[0]@b[1]+a[1]
def apply(p,t):
    return p@t[0].T+t[1]
def configs():
    # Shoulder flexion, elbow flexion, lateral lift, left-arm flexion, shift XYZ.
    yield 'rest',0,0,0,0,0,(0,0,0)
    for a in range(5,91,5):yield 'forward',a,a,0,0,a,(0,0,0)
    for a in range(5,111,5):yield 'bend',a,0,a,0,0,(0,0,0)
    for a in range(5,71,5):yield 'side',a,0,0,a,0,(0,0,0)
    for a in range(5,31,5):
        for sign in (-1,1):yield 'opposed',sign*a,sign*a,0,0,-sign*a,(0,0,0)
    for a in range(5,76,5):yield 'reach',a,a,1.2*a,0,a,(0,0,0)
    for axis in range(3):
        for a in [1,2,5,10,20]:
            for sign in (-1,1):
                shift=[0]*3;shift[axis]=sign*a
                yield 'registration_'+'xyz'[axis],sign*a,0,0,0,0,tuple(shift)
class Test:
    def __init__(self,p):
        self.points=p
        self.objs=[shape(v) for v in p]
        self.cache={}
        self.baseline=None
    def evaluate(self,conf):
        family,value,right,bend,lateral,left,shift=conf
        # Share one transform ID when there is no relative motion. This avoids
        # rounding noise changing contact status between co-moving groups.
        tags=[0]*N
        tf={0:IDENTITY}
        objects=list(self.objs)
        if any(shift):
            tags[BODY:]=[1]*(N-BODY)
            tf[1]=(np.eye(3),np.array(shift,dtype=float))
        for side,flex,i,s0,k0 in [(-1,right,4,18,48),(1,left,8,26,52)]:
            shoulder=np.array([244*side,0.,1588.])
            elbow=np.array([338*side,-22.,1248.])
            upper=transform(-flex,-side*lateral,shoulder)
            lo=transform(-bend,0.,elbow)
            forearm=compose(upper,lo)
            assert np.allclose(apply(elbow,upper),apply(elbow,forearm),atol=1e-9)
            assert np.allclose(apply(shoulder,upper),shoulder,atol=1e-9)
            if not (flex or lateral or bend):continue
            anchor=i if (flex or lateral) else 0
            for j in [i,s0,s0+1,k0,k0+1]:tags[j]=anchor
            tf[anchor]=upper
            distal=i+1 if bend else anchor
            for j in [i+1,s0+2,s0+3,k0+2,k0+3]:tags[j]=distal
            tf[distal]=forearm
            if bend:
                key=(i,bend)
                if key not in self.cache:
                    arm=self.points[i]
                    w=np.clip((1308-arm[:,2:3])/120.,0.,1.)
                    w=w*w*(3.-2.*w)
                    self.cache[key]=shape(arm+w*(apply(arm,lo)-arm))
                objects[i]=self.cache[key]
                tags[i]=i+2;tf[i+2]=upper
        # For mixed cases, add the world translation AFTER each arm rotation.
        # Separate tags prevent a shifted cuff reusing its aligned wearer result.
        if any(shift) and (right or bend or lateral or left):
            for j in range(BODY,N):
                a=tags[j]
                if a==1:continue
                rot,off=tf[a]
                tf[a+100]=(rot,off+np.array(shift))
                tags[j]=a+100
        for t in tf.values():
            assert np.allclose(t[0].T@t[0],np.eye(3),atol=1e-12)
        for obj,tag in zip(objects,tags):
            obj.setTransform(fcl.Transform(*tf[tag]))
        pairs=set();called=0
        for j in range(BODY,N):
            for i in range(j):
                pair=(i+1,j+1)
                if self.baseline is not None and tags[i]==tags[j]:
                    hit=pair in self.baseline
                else:
                    hit=collide(objects[i],objects[j]);called+=1
                if hit:pairs.add(pair)
        return pairs,called
def writecsv(path,rows,columns):
    with path.open('w',newline='',encoding='utf8') as f:
        out=csv.DictWriter(f,fieldnames=columns);out.writeheader();out.writerows(rows)
def run(path,out):
    out.mkdir(parents=True,exist_ok=True)
    checks=negchecks()
    names=json.loads((ROOT/'../fit/parts.json').read_text())
    assert len(names)==N and [n['id'] for n in names]==list(range(N))
    sha=hashlib.sha256(path.read_bytes()).hexdigest()
    ref=json.loads((ROOT/'../fit/reference.json').read_text())
    strict={(r['pilot_id'],r['equipment_id']) for r in ref['pairs']}
    config=list(configs())
    model=Test(readmesh(path))
    sets=[]
    base,calls=model.evaluate(config[0]);model.baseline=base
    assert calls==2635
    def w(s):return {(a,b) for a,b in s if a<=BODY}
    baseline=w(base)
    refmatch=sha==ref['mesh']
    additional=[]
    if refmatch:
        assert not strict-baseline and baseline-strict=={(3,26),(7,34)}
        for a,b in sorted(baseline-strict):
            cc=contacts(model.objs[a-1],model.objs[b-1])
            assert cc and all(abs(k.penetration_depth)<1e-9 for k in cc)
            additional.append(dict(pair=[a,b],positions_mm=np.unique([k.pos.round(6) for k in cc],axis=0).tolist(),contacts=len(cc)))
        checks.append('all 59 original strict crossings recovered, plus both ankle tangencies')
    rows=[];changed=[];opened={};byfamily={};seen=set();max_pairs=0
    for number,conf in enumerate(config):
        family,value,right,bend,lateral,left,shift=conf
        key='P%03d'%number
        pairs,n=model.evaluate(conf) if number else (base,calls)
        if family.startswith('registration_'):assert pairs-w(pairs)==base-baseline
        new=pairs-base;removed=base-pairs;seen|=pairs
        nw=w(new);ne=new-nw
        if family!='rest':
            f=byfamily.setdefault(family,dict(states=0,wearer_new_states=0,equipment_new_states=0,peak_new_wearer_pairs=0,peak_new_equipment_pairs=0))
            f['states']+=1;f['wearer_new_states']+=int(bool(nw));f['equipment_new_states']+=int(bool(ne))
            for typ,p in [('wearer',nw),('equipment',ne)]:
                f['peak_new_'+typ+'_pairs']=max(f['peak_new_'+typ+'_pairs'],len(p))
                if p and 'first_'+typ not in f:f['first_'+typ]={'pose':key,'value':value,'new_pairs':sorted(p)}
        rows.append(dict(pose=key,family=family,setting=value,right_forward_deg=right,left_forward_deg=left,bend_deg=bend,lateral_deg=lateral,dx_mm=shift[0],dy_mm=shift[1],dz_mm=shift[2],wearer_pairs=len(w(pairs)),new_wearer_pairs=len(nw),cleared_wearer_pairs=len(w(removed)),equipment_pairs=len(pairs-w(pairs)),new_equipment_pairs=len(ne),cleared_equipment_pairs=len(removed-w(removed)),fcl_queries=n,reused_unchanged_pairs=2635-n))
        for state,p in ([('rest',base)] if not number else [('added',new),('cleared',removed)]):
            for i,j in sorted(p):
                changed.append(dict(pose=key,action=state,kind='wearer' if i<=BODY else 'equipment',group_a=i,group_b=j,name_a=names[i-1]['name'],name_b=names[j-1]['name']))
    model.baseline=None
    assert model.evaluate(config[0])[0]==base
    checks+=['reset replays all 2,635 original pairs','global registration leaves equipment pair set unchanged','orthogonal rotations and stationary hinge centres']
    writecsv(out/'states.csv',rows,list(rows[0]))
    writecsv(out/'pairs.csv',changed,['pose','action','kind','group_a','group_b','name_a','name_b'])
    result=dict(sha256=sha,source_matches_reference=refmatch,python_fcl=version('python-fcl'),numpy=version('numpy'),states_including_rest=len(rows),rest_wearer_pairs=len(baseline),rest_equipment_pairs=len(base-baseline),strict_original_additional_contacts=additional,
     unique_wearer_pairs_across_all_poses=len(w(seen)),unique_equipment_pairs_across_all_poses=len(seen-w(seen)),new_distinct_wearer_pairs=len(w(seen-base)),new_distinct_equipment_pairs=len((seen-base)-w(seen-base)),
     motion_poses=sum(k['states'] for f,k in byfamily.items() if not f.startswith('registration_')),
     motion_poses_with_new_wearer_pairs=sum(k['wearer_new_states'] for f,k in byfamily.items() if not f.startswith('registration_')),
     states_with_new_wearer_pairs=sum(bool(r['new_wearer_pairs']) for r in rows),states_with_new_equipment_pairs=sum(bool(r['new_equipment_pairs']) for r in rows),
     worst_wearer_pose=max(rows,key=lambda r:r['wearer_pairs']),worst_new_wearer_pose=max(rows,key=lambda r:r['new_wearer_pairs']),families=byfamily,checks=checks,scope='Display geometry only. FCL triangle contacts include tangencies. Existing and new pairs count once each. They do not imply penetration, damage, fit or human capability. Full containment, simultaneous intermediate positions and forces are outside this test.')
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('families','scope','checks')},indent=2))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--mesh',type=Path,default=ROOT/'../fit/mesh.npz')
    parser.add_argument('--out',type=Path,default=ROOT/'original')
    a=parser.parse_args()
    run(a.mesh,a.out)
