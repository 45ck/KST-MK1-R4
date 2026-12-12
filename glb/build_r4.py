"""Static metric glTF for the public visual study. Pass --r5 for the CSG revision. Requires NumPy only."""
from pathlib import Path
import argparse, hashlib, json, struct
import numpy as np

ROOT = Path(__file__).resolve().parent
SRC = ROOT.parent / "fit"
OUT = ROOT.parent / "assets" / "Kestrel-HX-R4.glb"
FINISH = {"wearer": (.03,.73), "frame": (.53,.31), "shell": (.20,.44), "helmet": (.24,.31)}

def build(src, out, *, r5=False):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    revision = "R5" if r5 else "R4"
    mesh = "r5.npz" if r5 else "review.npz"

    parts = json.loads((src / 'parts.json').read_text())
    with np.load(src / mesh, allow_pickle=False) as z:
        xyz, rgb, groups = z['xyz'], z['rgb'], z['part']
    assert len(parts) == 74 and set(groups) == set(range(74))
    doc = dict(asset=dict(version="2.0", generator=f"Project Kestrel / Mark I Genesis / HX {revision}"),
               scene=0, scenes=[dict(name=f"Kestrel HX {revision} • Kestrel Mark I visual study",nodes=list(range(len(parts))))],
               nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[],
               extras=dict(scope="Kestrel Mark I visual study only. Static digital mesh. No physical performance, fit or protection verified.",
                           units="metres", up="Y", sha256={k:hashlib.sha256((src / k).read_bytes()).hexdigest()
                                                          for k in (mesh,'parts.json')}))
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
        lengths=np.linalg.norm(n,axis=1,keepdims=True)
        if not np.all(lengths > 0):
            raise ValueError(f"Zero-area face in exported group {i+1}")
        # The metric transform rotates the model. Compare in the same axes.
        source=xyz[keep].astype(float)
        reference=np.cross(source[:,1]-source[:,0],source[:,2]-source[:,0])
        rotated=reference[:,[0,2,1]]*[1,1,-1]
        flipped=np.flatnonzero(np.sum(rotated*n,axis=1)<=0)
        if flipped.size:
            raise ValueError(f"Face orientation changed at {np.flatnonzero(keep)[flipped].tolist()}")
        n/=lengths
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--r5", action="store_true")
    parser.add_argument("src", nargs="?", type=Path, default=SRC)
    parser.add_argument("out", nargs="?", type=Path)
    args = parser.parse_args()
    dest = OUT.with_name("Kestrel-HX-R5.glb") if args.r5 else OUT
    build(args.src, args.out or dest, r5=args.r5)
