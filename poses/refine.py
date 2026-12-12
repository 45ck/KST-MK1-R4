"""Small-step local shoulder position sensitivity for the forward lift only."""
import argparse,json
from pathlib import Path
import numpy as np
from sweep import ROOT, Test,readmesh,configs,transform,collide,fcl,writecsv
def run(mesh,out):
    sys=Test(readmesh(mesh))
    base,_=sys.evaluate(next(configs()))
    left={8:9,9:10,26:27,27:28,28:29,29:30,52:53,53:54,54:55,55:56}
    right={4:5,5:6,18:19,19:20,20:21,21:22,48:49,49:50,50:51,51:52}
    moving=set(left)|set(right)
    pairs=[]
    for j in range(12,74):
        for i in range(j):
            if (i in moving or j in moving) and not ((i in left and j in left) or (i in right and j in right)) and (i+1,j+1) not in base and i<12:
                pairs.append((i,j))
    rows=[];repro=Test(readmesh(mesh));repro.baseline=base
    for y in [-20,0,20]:
        first=None
        for n in range(61):
            angle=n/4
            for s,ids in [(-1,right),(1,left)]:
                rt=transform(-angle,0,np.array([244*s,y,1588.]))
                tr=fcl.Transform(*rt)
                for i in ids:sys.objs[i].setTransform(tr)
            added={(i+1,j+1) for i,j in pairs if collide(sys.objs[i],sys.objs[j])}
            if n==0:assert not added
            if n%20==0 and y==0:
                ref,_=repro.evaluate(('forward',angle,angle,0,0,angle,(0,0,0)))
                assert added=={p for p in ref-base if p[0]<=12}
            if added and first is None:first=(angle,sorted(added))
            rows.append(dict(shoulder_y_mm=y,angle_deg=angle,new_wearer_pairs=len(added),pair_ids=' '.join(str(a)+'/'+str(b) for a,b in sorted(added))))
        print(y,first)
    out.mkdir(parents=True,exist_ok=True)
    writecsv(out/'shoulder.csv',rows,list(rows[0]))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--mesh',type=Path,default=ROOT/'../fit/mesh.npz')
    p.add_argument('--out',type=Path,default=ROOT/'original')
    a=p.parse_args();run(a.mesh,a.out)
