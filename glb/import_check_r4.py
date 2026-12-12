"""Run with blender -b --factory-startup -t 1 --python-exit-code 1 -P glb/import_check_r4.py [-- --r5]"""
import argparse,bpy,json,hashlib,sys
from pathlib import Path
from collections import Counter
import numpy as np
home=Path(__file__).resolve().parent
extra=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
if not __debug__: raise RuntimeError("Enable assertions")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--r5', action='store_true')
parser.add_argument('target', nargs='?', type=Path)
args = parser.parse_args(extra)
revision = 'R5' if args.r5 else 'R4'
target = args.target or home.parent/'assets'/f'Kestrel-HX-{revision}.glb'
bpy.ops.wm.read_factory_settings(use_empty=True)
# Compatibility for Blender 3.x builds that still call the legacy numpy alias.
if 'bool' not in np.__dict__: np.bool=np.bool_
assert bpy.ops.import_scene.gltf(filepath=str(target))=={'FINISHED'}
objs=list(bpy.context.scene.objects)
stats=json.loads((home/f'results-{revision.lower()}.json').read_text())
assert stats['sha256']==hashlib.sha256(target.read_bytes()).hexdigest()
assert len(objs)==len(stats['groups'])==74 and len(bpy.data.actions)==0
if args.r5:
    path = home.parent/'fit'/'r5.npz'
    assert hashlib.sha256(path.read_bytes()).hexdigest() == stats['sources']['r5.npz']
    with np.load(path, allow_pickle=False) as source:
        xyz, rgb, part = source['xyz'], source['rgb'], source['part']
    min_area_mm2, max_axis_error_mm = float('inf'), 0.0
assert sorted(int(o.name[:2]) for o in objs) == list(range(1,75))
for ob in sorted(objs,key=lambda x:x.name):
    item=stats['groups'][int(ob.name[:2])-1]
    assert ob.type=='MESH' and ob.name.endswith(item['name'])
    assert ob.active_material.name==item['layer']
    assert len(ob.data.polygons)==item['triangles'] and all(len(poly.vertices)==3 for poly in ob.data.polygons)
    if args.r5:
        # Blender has already restored the display's native Z-up coordinates.
        assert np.array_equal(np.asarray(ob.matrix_world), np.eye(4))
        mesh = ob.data
        indices = np.empty(len(mesh.loops), dtype=np.int32)
        mesh.loops.foreach_get('vertex_index', indices)
        points = np.empty(len(mesh.vertices)*3, dtype=np.float32)
        mesh.vertices.foreach_get('co', points)
        coords = points.reshape(-1,3)[indices].reshape(-1,3,3)
        select = part == item['id']
        ref = xyz[select].astype(float)
        assert np.array_equal(coords, (ref/1000.0).astype(np.float32))
        world = coords.astype(float)*1000.0
        max_axis_error_mm = max(max_axis_error_mm, float(np.max(np.abs(world-ref))))
        normal = np.cross(world[:,1]-world[:,0], world[:,2]-world[:,0])
        ref_normal = np.cross(ref[:,1]-ref[:,0], ref[:,2]-ref[:,0])
        assert np.all(np.sum(normal*ref_normal,axis=1)>0), 'Invalid imported winding'
        min_area_mm2 = min(min_area_mm2, float(np.linalg.norm(normal,axis=1).min()) / 2)
        colour, = mesh.color_attributes
        assert colour.domain == 'CORNER' and len(colour.data) == len(indices)
        rgba = np.empty(len(indices)*4, dtype=np.float32)
        colour.data.foreach_get('color_srgb', rgba)
        pixels = np.rint(rgba.reshape(-1,3,4)*255)
        assert (pixels[:,:,:3] == rgb[select,None,:]).all() and (pixels[:,:,3] == 255).all()
seen=Counter(ob.active_material.name for ob in objs)
report=dict(blender=bpy.app.version_string,file=target.name,sha256=stats['sha256'],objects=len(objs),
            triangles=sum(len(ob.data.polygons) for ob in objs),actions=len(bpy.data.actions),
            groups_per_material=seen,status='PASS')
if args.r5:
    assert report['triangles'] == 66732
    assert min_area_mm2 > 0 and max_axis_error_mm < .000125
    report.update(corners_checked=report['triangles']*3, zero_area_faces=0, reversed_faces=0,
                  minimum_area_mm2=min_area_mm2, max_axis_error_mm=max_axis_error_mm,
                  colours='All imported sRGB corner bytes matched.')
print(report)
(home/f'import-results-{revision.lower()}.json').write_text(json.dumps(report,indent=2)+'\n')
