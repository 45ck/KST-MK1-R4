from pathlib import Path
import sys, json, base64, hashlib, csv
import numpy as np
here=Path(__file__).resolve().parent
src=here.parent/'fit'
poses=here.parent/'poses'
sys.path.insert(0,str(poses))
from sweep import configs, transform, Test, readmesh
shift=json.loads((src/'review.json').read_text())['issue67_mm']
regression=('offset67',67,0,0,0,0,tuple(shift))
def pack(name):
    data=np.load(src/(name+'.npz'),allow_pickle=False)
    parts=json.loads((src/'parts.json').read_text())
    tri=np.asarray(data['xyz'],np.float64)
    colors=np.asarray(data['rgb'],np.uint8)
    index=data['part'].reshape(-1).astype(int)
    assert tri.shape==(len(index),3,3) and colors.shape==(len(index),3)
    assert set(map(int,index))==set(range(len(parts)))
    assert np.isfinite(tri).all() and np.max(np.abs(tri))<6000
    assert all(p['id']==i and len(p['shift'])==3 for i,p in enumerate(parts))
    palette,lookup=np.unique(colors,axis=0,return_inverse=True)
    lookup=lookup.reshape(-1)
    assert len(palette)<65536
    buf=[]
    # R5 has small new triangles at the digital trim lines. A 0.05 mm
    # grid collapses some of them. Use binary32 world coordinates instead.
    precise = name == 'r5'
    for i,p in enumerate(parts):
        assert p['layer'] in ('wearer','frame','shell','helmet')
        mask=(index==i)
        points=tri[mask].reshape(-1,3)
        lo=points.min(0)
        hi=points.max(0)
        p['bounds']=np.round(np.r_[lo,hi],4).tolist()
        p['count']=int(mask.sum())
        assert p['count']>0
        # Signed 16-bit local coordinates with 0.05 mm quantisation.
        centre=(lo+hi)*.5
        local=(points-centre)*20
        assert np.max(abs(local))<32767
        p['origin']=np.round(centre,6).tolist()
        block=np.zeros((p['count'],10),dtype='<i2')
        block[:,:9]=np.rint(local).reshape(-1,9)
        block[:,9]=lookup[mask].astype(np.uint16).view(np.int16)
        if precise:
            data32 = np.empty((p['count'], 10), dtype='<f4')
            data32[:, :9] = points.reshape(-1,9)
            data32[:, 9] = lookup[mask]
            buf.append(data32.tobytes())
        else:
            buf.append(block.tobytes())
    # Only the identity, drawing transforms and buffers enter the viewer.
    parts=[{key:p[key] for key in ('id','name','layer','shift','bounds','count','origin')} for p in parts]
    payload={'parts':parts,'palette':palette.tolist(),'total':len(index),'bounds':np.round(np.r_[tri.min((0,1)),tri.max((0,1))],4).tolist(),
        'sha256':hashlib.sha256((src/(name+'.npz')).read_bytes()).hexdigest(),'packed':base64.b64encode(b''.join(buf)).decode()}
    if precise:
        payload['encoding'] = 'xyzrgb32'
    return payload
def read(path):return list(csv.DictReader(path.open(encoding='utf-8-sig')))
joint_rows = {r['kind']:r for r in read(poses/'mixed.csv') if r['index']=='114'}
joint = joint_rows['equipment']
wrist_case = (
    'joint_shift', 114,
    *[float(joint[k+'_deg']) for k in ('right','bend','side','left')],
    tuple(float(joint[k+'_mm']) for k in 'xyz')
)

def records(name):
    path=poses/('original' if name=='mesh' else name)
    packed=pack(name)
    assert json.loads((path/'results.json').read_text())['sha256']==packed['sha256']
    strict=json.loads((src/(name+'-strict.json')).read_text())
    assert strict['mesh']==packed['sha256']
    a={(p['pilot_id']*100+p['equipment_id']):p['crossing_triangle_pairs'] for p in strict['pairs']}
    pairs=read(path/'pairs.csv')
    out=[]
    for i,r in enumerate(read(path/'states.csv')):
        t=set(base) if i else set()
        for q in pairs:
            if q['pose']!=r['pose'] or q['kind']!='wearer':continue
            key=int(q['group_a'])*100+int(q['group_b'])
            if q['action']=='cleared':t.remove(key)
            else:t.add(key)
        if not i:base=t
        assert len(t)==int(r['wearer_pairs'])
        out.append([sorted(t),int(r['equipment_pairs'])])
    assert len(out)==112 and set(a)<=base
    m=Test(readmesh(src/(name+'.npz')))
    m.baseline=m.evaluate(next(configs()))[0]
    hits=m.evaluate(regression)[0]
    k=sorted(i*100+j for i,j in hits if i<=12)
    if name in ('mesh','stable','review'):assert (425 in k)==(name=='stable')
    out.append([k,len(hits)-len(k)])
    # Evaluate simultaneous motion and offset with unrounded vertices.
    hits = m.evaluate(wrist_case)[0]
    body_hits = sorted(i*100+j for i,j in hits if i<=12)
    gear_hits = sorted(i*100+j for i,j in hits if i>12)
    if name in ('mesh','review'):
        key = 'original' if name=='mesh' else 'candidate'
        assert len(body_hits)==int(joint_rows['wearer'][key])
        assert len(gear_hits)==int(joint_rows['equipment'][key])
    out.append([body_hits, len(gear_hits), gear_hits])
    return dict(pack=packed,strict=a,states=out)
def state(s):
    family,value,right,bend,lateral,left,shift=s
    rotations=[]
    for side,flex in [(-1,right),(1,left)]:
        upper=transform(-flex,-side*lateral,np.array([244*side,0.,1588.]))
        lo=transform(-bend,0.,np.array([338*side,-22.,1248.]))
        rotations.append([np.column_stack(p).reshape(-1).tolist() for p in [upper,lo]])
    return [family,value,shift,rotations,bend]
def rig_data():
    inputs = here.parent / 'integration' / 'telemetry.json'
    traces = json.loads(inputs.read_text())
    if set(traces) != {'nominal', 'limited', 'outage'}:
        raise ValueError('Missing rig scenarios')
    fields = ('time_s', 'right_deg', 'left_deg', 'target_right_deg', 'target_left_deg',
              'bus_V', 'remaining_J', 'drawn_J', 'right_rise_K', 'left_rise_K')
    for scenario, rows in traces.items():
        if len(rows) != 121 or rows[0]['remaining_J'] <= 0:
            raise ValueError(f'Incomplete rig trace in {scenario}')
        for i, row in enumerate(rows):
            if (not all(np.isfinite(row[key]) for key in fields) or
                    abs(row['time_s'] - i / 10) > 1e-9 or
                    row['mode'] not in {'idle', 'tracking', 'limited', 'outage'}):
                raise ValueError(f'Invalid rig sample {i} in {scenario}')
            for key, count in [('wearer_pairs', 'wearer_count'), ('added_equipment', 'equipment_count')]:
                pairs = row[key]
                if (len(pairs) != len(set(pairs)) or
                        (len(pairs) != row[count] if key == 'wearer_pairs' else len(pairs) > row[count])):
                    raise ValueError(f'Invalid {key} count at sample {i}')
                for pair in pairs:
                    first, second = divmod(pair, 100)
                    if not (type(pair) is int and 1 <= first < second <= 74 and second > 12
                            and (first <= 12) == (key == 'wearer_pairs')):
                        raise ValueError(f'Invalid {key} identifier at sample {i}')
    onset = json.loads(inputs.with_name('onset.json').read_text())
    return {'traces': traces, 'mesh': pack('r5'), 'onset': onset}


def build(dest):
    data={'meshes':[records(n) for n in ['mesh','large','linked','stable','review']],'states':list(map(state,configs()))+[state(regression),state(wrist_case)]}
    added=set(data['meshes'][4]['states'][113][2])-set(data['meshes'][0]['states'][113][2])
    assert added=={2270,2272}=={int(p.replace('/','')) for p in joint['introduced_ids'].split()}
    s=(here/'lab.html').read_text()
    for part in ("html","css","js"):
        s=s.replace("__MOTOR_"+part.upper()+"__", (here/("motor."+part)).read_text())
        s=s.replace("__RIG_"+part.upper()+"__", (here/("rig."+part)).read_text())
    payload = json.dumps(rig_data(), separators=(',', ':'), allow_nan=False)
    s = s.replace("__RIG_DATA__", payload.replace('<', r'\u003c'))
    traces=json.loads((here/"motor-data.json").read_text())
    if set(traces)!={"load","steady","brake"} or any(len(v)!=2001 for v in traces.values()):
        raise ValueError("Incomplete motor data")
    s=s.replace("__MOTOR_DATA__", json.dumps(traces, separators=(",",":"), allow_nan=False))
    for font in ['inter','inter-bold','condensed','mono']:s=s.replace('__'+font+'__',base64.b64encode((here/(font+'.woff')).read_bytes()).decode())
    s=s.replace('__RENDER__',(here/'render.js').read_text()).replace('__DATA__',json.dumps(data,separators=(',',':')))
    s+='\n<!-- Embedded fonts and licences\n'+'\n'.join(p.read_text() for p in sorted(here.glob('*-OFL.txt')))+'\n-->\n'
    dest.write_bytes(s.encode('utf-8'))
if __name__ == '__main__':
    import argparse
    from tempfile import TemporaryDirectory

    parser = argparse.ArgumentParser(description="Pack the offline motion and motor viewer.")
    parser.add_argument("destination", type=Path, nargs="?", default=here.parent/'Kestrel-Lab.html')
    parser.add_argument("--check", action="store_true", help="Compare without overwriting the page")
    args = parser.parse_args()
    if args.check:
        with TemporaryDirectory() as folder:
            candidate = Path(folder)/'viewer.html'
            build(candidate)
            if candidate.read_bytes() != args.destination.read_bytes():
                raise SystemExit("Viewer differs from the generated page. Rebuild after reviewing the inputs.")
            print("The offline page matches the source, meshes and motor data.")
    else:
        build(args.destination)
