"""Compare absolute contact pair sets at identical poses including the supplementary shoulder grid."""
from pathlib import Path
from statistics import median
import json,csv,hashlib
import numpy as np
from compare import ROOT,read
from sweep import Test,readmesh,configs,transform,collide,fcl,writecsv

def key(p):
    return ' '.join(f'{i}/{j}' for i,j in sorted(p))
def matching(r,t):
    for field in ['pose','family','setting','right_forward_deg','left_forward_deg','bend_deg','lateral_deg','dx_mm','dy_mm','dz_mm']:
        if r[field]!=t[field]:raise ValueError('Different pose inputs: '+field)
def diff(a,b):
    return dict(original=len(a),candidate=len(b),delta=len(b)-len(a),persistent=len(a&b),removed=len(a-b),introduced=len(b-a),removed_ids=key(a-b),introduced_ids=key(b-a))
def summarise(rows):
    return dict(samples=len(rows),original_median=median(x['original'] for x in rows),candidate_median=median(x['candidate'] for x in rows),median_delta=median(x['delta'] for x in rows),original_max=max(x['original'] for x in rows),candidate_max=max(x['candidate'] for x in rows),min_delta=min(x['delta'] for x in rows),max_delta=max(x['delta'] for x in rows),introduced=sum(x['introduced'] for x in rows),removed=sum(x['removed'] for x in rows),samples_with_introductions=sum(bool(x['introduced']) for x in rows),samples_with_fewer=sum(x['delta']<0 for x in rows),samples_with_no_candidate_contact=sum(x['candidate']==0 for x in rows))
def shoulder(path,log,base):
    obj=Test(readmesh(path));static={p for p in base if p[0]<=12}
    def arm(s):
        return [4,5,18,19,20,21,48,49,50,51] if s==-1 else [8,9,26,27,28,29,52,53,54,55]
    result={}
    for y in (-20,0,20):
        for step in range(61):
            a=step/4
            for s in (-1,1):
                rot,shift=transform(-a,0,np.array([244*s,y,1588.]))
                tr=fcl.Transform(rot,shift)
                for i in arm(s):obj.objs[i].setTransform(tr)
            result[y,a]={(i+1,j+1) for i in range(12) for j in range(12,74) if collide(obj.objs[i],obj.objs[j])}
            if a==0:assert result[y,a]==static
    with log.open() as f:
        rows=list(csv.DictReader(f))
        assert len(rows)==len(result)
        for row in rows:
            hits=result[int(row['shoulder_y_mm']),float(row['angle_deg'])]
            assert key(hits-static)==row['pair_ids']
    return result

def run(candidate='large'):
    d=ROOT/candidate
    base,orig,states=read(ROOT/'original');cand,other,new=read(d)
    meshes=[ROOT/'../fit/mesh.npz',ROOT/('../fit/'+candidate+'.npz')]
    assert [hashlib.sha256(p.read_bytes()).hexdigest() for p in meshes]==[base,cand]
    assert len(orig)==len(other)==112
    report={'original_sha256':base,'candidate_sha256':cand}
    records=[]
    for x,y in zip(orig,other):
        matching(x,y)
        k=x['pose']
        for kind,b in [('wearer',True),('equipment',False)]:
            a1,a2=[{p for p in z[k] if (p[0]<=12)==b} for z in (states,new)]
            records.append(dict(pose=k,family=x['family'],setting=x['setting'],kind=kind,**diff(a1,a2)))
    writecsv(d/'matched.csv',records,list(records[0]))
    for k in ('wearer','equipment'):
        sel=[r for r in records if r['kind']==k]
        report[k]=dict(all=summarise(sel),motions=summarise(sel[1:82]),registration=summarise(sel[82:]),introduced_at=[x['pose'] for x in sel if x['introduced']])
    absent={p for p in states['P000']-new['P000'] if p[0]<=12}
    report['neutral_wearer_removed']=len(absent)
    report['reappearing_in_motion']=len(absent&set.union(*list(new.values())[1:82]))
    report['reappearing_anywhere']=len(absent&set.union(*new.values()))
    a,b=[shoulder(mesh,f/'shoulder.csv',data['P000']) for mesh,f,data in zip(meshes,(ROOT/'original',d),(states,new))]
    sh=[dict(shoulder_y_mm=y,angle_deg=t,**diff(a[y,t],b[y,t])) for y,t in a]
    writecsv(d/'shoulder-matched.csv',sh,list(sh[0]))
    report['shoulder']=summarise(sh)
    report['first_extra_vs_own_rest']={y:[next(t for i,t in s if i==y and s[i,t]-s[y,0]) for s in (a,b)] for y in (-20,0,20)}
    (d/'matched.json').write_text(json.dumps(report,indent=2)+'\n')
    return report
if __name__=='__main__':import sys; print(json.dumps(run(*sys.argv[1:]),indent=2))
