"""Decode the static model separately from its writer. Pass --r5 to check R5. Run with Python 3 and NumPy."""
from pathlib import Path
import argparse,hashlib,json,struct,sys
import numpy as np

if not __debug__: raise RuntimeError("Enable assertions")
here=Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--r5", action="store_true")
parser.add_argument("src", nargs="?", type=Path, default=here.parent/'fit')
parser.add_argument("target", nargs="?", type=Path)
args = parser.parse_args()
revision,mesh,count = ('R5','r5.npz',66732) if args.r5 else ('R4','review.npz',56432)
src = args.src
target = args.target or here.parent/'assets'/f'Kestrel-HX-{revision}.glb'
raw=target.read_bytes()
def sha(buf): return hashlib.sha256(buf).hexdigest()
assert struct.unpack_from('<4sII',raw)==(b'glTF',2,len(raw))
def readchunk(start,kind):
    size,tag=struct.unpack_from('<I4s',raw,start)
    assert size%4==0 and tag==kind
    return raw[start+8:start+8+size], start+8+size
meta,end=readchunk(12,b'JSON')
blob,end=readchunk(end,b'BIN\x00')
g=json.loads(meta)
assert end==len(raw) and g['buffers']==[{'byteLength':len(blob)}]
assert not any(k in g for k in ['animations','skins','images','extensions','cameras'])
assert g['scenes'][g['scene']]['nodes']==list(range(74))
assert len(g['nodes'])==len(g['meshes'])==74
assert len(g['materials'])==4
assert 'Kestrel Mark I visual study' in g['extras']['scope']
assert g['extras']['sha256']=={k:sha((src/k).read_bytes()) for k in (mesh,'parts.json')}
parts=json.loads((src/'parts.json').read_text())
with np.load(src/mesh,allow_pickle=False) as z:
    ids,rgb,xyz=z['part'],z['rgb'],z['xyz']
expected={'wearer':[.03,.73],'shell':[.2,.44],'helmet':[.24,.31],'frame':[.53,.31]}
def read(index):
    a=g['accessors'][index]
    v=g['bufferViews'][a['bufferView']]
    assert a['componentType']==5126 and a['type']=='VEC3'
    assert v['byteLength']==12*a['count'] and v['byteOffset']%4==0 and v['buffer']==0
    assert not a.get('byteOffset') and not v.get('byteStride')
    vals=np.frombuffer(blob,dtype='<f4',count=3*a['count'],offset=v['byteOffset']).reshape(-1,3)
    assert np.isfinite(vals).all()
    assert np.array_equal(vals.min(0),a['min']) and np.array_equal(vals.max(0),a['max'])
    return vals.reshape(-1,3,3).astype(float)
def checkpos(pos,ref):
    # Inverse Y-up transform to native millimetres.
    mm=np.stack([pos[:,:,0],-pos[:,:,2],pos[:,:,1]],axis=-1)*1000.
    delta=np.abs(mm-ref)
    assert delta.max()<0.000125, 'Position changed'
    assert np.array_equal((mm/1000.).astype('f'),(ref.astype(float)/1000.).astype('f')), 'Float32 metre mismatch'
    return float(delta.max())
def audit(negative=False):
    stats=[]
    for i,node in enumerate(g['nodes']):
        assert set(node)=={'name','mesh','extras'} and node['mesh']==i
        p=parts[i]
        assert node['extras']['id']==p['id']==i
        assert node['name']==g['meshes'][i]['name']==f"{i+1:02d} / {p['layer'].title()} / {p['name']}"
        prim,=g['meshes'][i]['primitives']
        assert prim['mode']==4 and 'indices' not in prim and 'targets' not in prim
        mat=g['materials'][prim['material']]
        mr=mat['pbrMetallicRoughness']
        assert mat['name']==p['layer'] and mat['doubleSided']
        assert [mr['metallicFactor'],mr['roughnessFactor']]==expected[p['layer']]
        pos,n,c=(read(prim['attributes'][k]) for k in ['POSITION','NORMAL','COLOR_0'])
        sub=ids==i
        assert pos.shape==n.shape==c.shape==xyz[sub].shape
        if negative and i==0: pos[0,0,0]+=.001
        delta=checkpos(pos,xyz[sub])
        cross=np.cross(pos[:,2]-pos[:,1], pos[:,0]-pos[:,1])
        area2=np.linalg.norm(cross,axis=1,keepdims=True)
        assert (area2>0).all(), 'Zero-area face'
        ref=xyz[sub].astype(float)
        src_cross=np.cross(ref[:,1]-ref[:,0],ref[:,2]-ref[:,0])
        native_cross=np.stack([cross[:,0],-cross[:,2],cross[:,1]],axis=1)
        assert (np.sum(native_cross*src_cross,axis=1)>0).all(), 'Face reversed'
        unit=cross/area2
        assert np.max(np.abs(n-unit[:,None,:]))<1e-6
        s=np.where(c<=.0031308,12.92*c,1.055*np.power(c,1/2.4)-.055)
        assert np.all(np.rint(s*255)==rgb[sub,None,:])
        stats.append(dict(id=i,layer=p['layer'],name=p['name'],triangles=len(pos),max_error_mm=delta))
    assert sum(t['triangles'] for t in stats)==len(ids)==count
    return stats
try: audit(negative=True)
except AssertionError as exc: assert str(exc)=='Position changed'
else: raise RuntimeError('Missed changed vertex')
stats=audit()
report=dict(file=target.name,bytes=len(raw),sha256=sha(raw),sources=g['extras']['sha256'],
    scope=g['extras']['scope'],python=sys.version.split()[0],numpy=np.__version__,
    nodes=len(stats),triangles=len(ids),materials=len(g['materials']),animations=0,
    topology='Each source triangle in group order, all three vertices and winding preserved.',
    position='All float32 metre coordinates matched the metric conversion exactly.',
    max_axis_error_mm=max(x['max_error_mm'] for x in stats),colours='Every vertex matched its original sRGB bytes.',
    normals='All face normals match the decoded winding within 1e-6 per component.',
    negative_control='Rejected 1 mm displacement of one vertex. Passed on unmodified GLB.',status='PASS')
if args.r5:
    report.update(zero_area_faces=0, reversed_faces=0)
print(json.dumps(report))
report['groups']=stats
(here/f'results-{revision.lower()}.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
