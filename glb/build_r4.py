"""Static metric glTF for the R4 public visual study. Requires NumPy only."""
from pathlib import Path
import hashlib, json, struct, sys
import numpy as np

ROOT = Path(__file__).resolve().parent
SRC = ROOT.parent / "fit"
OUT = ROOT.parent / "assets" / "Kestrel-HX-R4.glb"
FINISH = {"wearer": (.03,.73), "frame": (.53,.31), "shell": (.20,.44), "helmet": (.24,.31)}

def build(src, out):
    parts = json.loads((src / 'parts.json').read_text())
    with np.load(src / 'review.npz') as z:
        xyz, rgb, groups = z['xyz'], z['rgb'], z['part']
    assert len(parts) == 74 and set(groups) == set(range(74))
    doc = dict(asset=dict(version="2.0", generator="Project Kestrel / Mark I Genesis / HX R4"),
               scene=0, scenes=[dict(name="Kestrel HX R4 • Kestrel Mark I visual study",nodes=list(range(len(parts))))],
               nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[],
               extras=dict(scope="Kestrel Mark I visual study only. Static digital mesh. No physical performance, fit or protection verified.",
                           units="metres", up="Y", sha256={k:hashlib.sha256((src / k).read_bytes()).hexdigest()
                                                          for k in ('review.npz','parts.json')}))
    data = bytearray()
    def attribute(values):
        a=np.ascontiguousarray(values, dtype='<f4').reshape(-1,3)
        assert a.size and np.isfinite(a).all()
        i=len(doc["accessors"])
        doc['bufferViews'].append(dict(buffer=0, byteOffset=len(data), byteLength=a.nbytes, target=34962))
        doc['accessors'].append(dict(bufferView=i, componentType=5126, count=len(a), type="VEC3",
                                     min=a.min(0).tolist(), max=a.max(0).tolist()))
        data.extend(a.tobytes())
        return i
    for layer,(metal,rough) in FINISH.items():
        pbr=dict(metallicFactor=metal,roughnessFactor=rough)
        doc['materials'].append(dict(name=layer,doubleSided=True,pbrMetallicRoughness=pbr))
    for i,part in enumerate(parts):
        assert part['id']==i
        keep=groups==i
        pos=(xyz[keep][:,:,[0,2,1]] * np.array([.001,.001,-.001])).astype('<f4')
        tri=pos.astype(float)
        n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        n/=np.linalg.norm(n,axis=1,keepdims=True)
        c=rgb[keep]/255.
        c=np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
        attrs=dict(POSITION=attribute(pos), NORMAL=attribute(n.repeat(3,axis=0)), COLOR_0=attribute(c.repeat(3,axis=0)))
        primitive=dict(mode=4,attributes=attrs,material=list(FINISH).index(part['layer']))
        name=f"{i+1:02d} / {part['layer'].title()} / {part['name']}"
        doc['meshes'].append(dict(name=name,primitives=[primitive]))
        doc['nodes'].append(dict(name=name,mesh=i,extras={k:part[k] for k in ('id','name','key','layer','region')}))
    doc['buffers']=[dict(byteLength=len(data))]
    meta=json.dumps(doc,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    meta+=b' '*(-len(meta)%4)
    stream=struct.pack('<4sIII4s',b'glTF',2,28+len(meta)+len(data),len(meta),b'JSON')+meta
    stream+=struct.pack('<I4s',len(data),b'BIN\0')+data
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes(stream)
    print(out, len(stream), hashlib.sha256(stream).hexdigest())

if __name__=='__main__':
    build(Path(sys.argv[1]) if len(sys.argv)>1 else SRC, Path(sys.argv[2]) if len(sys.argv)>2 else OUT)
