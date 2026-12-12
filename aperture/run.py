"""Off-body display projection, all dimensions in millimetres. Python + NumPy."""
from pathlib import Path
import csv, hashlib, json
import numpy as np
ROOT=Path(__file__).resolve().parent
NAMES=('mesh','large','linked','stable','review')
PORTALS=((950,2100),(1000,2100),(1000,2000),(1050,2100))
OFFSETS=(-25,-10,0,10,25)
def vertices(name):
    fp=ROOT.parent/'fit'/(name+'.npz')
    with np.load(fp,allow_pickle=False) as f:
        v=f['xyz'].astype('float64').reshape(-1,3)
    if not np.isfinite(v).all():raise ValueError('invalid vertex')
    return v,hashlib.sha256(fp.read_bytes()).hexdigest()
def project(v,deg):
    t=np.radians(deg)
    x=v[:,0]*np.cos(t)-v[:,1]*np.sin(t)
    return float(x.min()),float(x.max())
def sweep(v):
    """Exact extrema over 0..90 degrees for a fixed pivot at source (0,0)."""
    ends=[project(v,t) for t in (0.,90.)]
    candidates=[(x,t) for (l,h),t in zip(ends,(0.,90.)) for x in (l,h)]
    for sign in (1,-1):
        x,y=sign*v[:,:2].T
        ok=(x>=0)&(y<=0)
        if not ok.any():continue
        x,y=x[ok],y[ok]
        r=np.hypot(x,y);i=np.argmax(r)
        candidates.append((float(sign*r[i]),float(np.degrees(np.arctan2(-y[i],x[i])))))
    return min(candidates),max(candidates)
def margins(lo,hi,H,w,h,d):
    return w/2+lo+d,w/2-hi-d,h-H
def verdict(m):
    gap=min(m)
    return 'overlap' if gap< -1e-8 else ('touch' if gap<=1e-8 else 'clear')
def build():
    out={'scope':'Upright rigid display projection only, fixed source pivot. No path planner, frame depth, loads, physical tolerances or wearers.','units':'mm and degrees','variants':{}}
    rows=[]
    for name in NAMES:
        v,digest=vertices(name)
        H=float(np.ptp(v[:,2]));(lo,a),(hi,b)=sweep(v)
        rec=dict(sha256=digest,xyz_spans_mm=np.ptp(v,axis=0).tolist(),turn_left_mm=lo,turn_right_mm=hi,left_yaw_deg=a,right_yaw_deg=b,
                 centred_turn_width_mm=2*max(-lo,hi),best_fixed_offset_mm=-(hi+lo)/2,best_fixed_turn_width_mm=hi-lo,
                 centred_1000_turn_min_side_gap_mm=500-max(-lo,hi),full_turn_offset_interval_1000_mm=[-500-lo,500-hi],poses={})
        out['variants'][name]=rec
        for deg in list(range(0,91,5))+['full turn']:
            l,r=(lo,hi) if deg=='full turn' else project(v,deg)
            if deg in (0,15,30,45,90,'full turn'):
                rec['poses'][str(deg)]=dict(span_mm=r-l,centred_side_gap_950_mm=min(475+l,475-r),min_fixed_axis_width_mm=2*max(-l,r))
            for w,h in PORTALS:
                for d in OFFSETS:
                    m=margins(l,r,H,w,h,d)
                    rows.append(dict(model=name,yaw_deg=deg,width_mm=w,height_mm=h,offset_mm=d,left_gap_mm=round(m[0],6),right_gap_mm=round(m[1],6),top_gap_mm=round(m[2],6),result=verdict(m)))
    out['sweep_rows']=len(rows)
    out['status_counts']={k:sum(r['result']==k for r in rows) for k in ('clear','touch','overlap')}
    (ROOT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
    with (ROOT/'cases.csv').open('w',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    return out
if __name__=='__main__':
    r=build()
    print(r['sweep_rows'],r['status_counts'],r['variants']['mesh'])
