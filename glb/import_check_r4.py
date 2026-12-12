"""Run with blender -b --factory-startup -t 1 --python-exit-code 1 -P glb/import_check_r4.py"""
import bpy,json,hashlib,sys
from pathlib import Path
from collections import Counter
import numpy as np
home=Path(__file__).resolve().parent
extra=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
target=Path(extra[0]) if extra else home.parent/'assets'/'Kestrel-HX-R4.glb'
bpy.ops.wm.read_factory_settings(use_empty=True)
# Compatibility for Blender 3.x builds that still call the legacy numpy alias.
if 'bool' not in np.__dict__: np.bool=np.bool_
assert bpy.ops.import_scene.gltf(filepath=str(target))=={'FINISHED'}
objs=list(bpy.context.scene.objects)
stats=json.loads((home/'results-r4.json').read_text())
assert stats['sha256']==hashlib.sha256(target.read_bytes()).hexdigest()
assert len(objs)==len(stats['groups'])==74 and len(bpy.data.actions)==0
for ob in sorted(objs,key=lambda x:x.name):
    item=stats['groups'][int(ob.name[:2])-1]
    assert ob.type=='MESH' and ob.name.endswith(item['name'])
    assert ob.active_material.name==item['layer']
    assert len(ob.data.polygons)==item['triangles'] and all(len(poly.vertices)==3 for poly in ob.data.polygons)
seen=Counter(ob.active_material.name for ob in objs)
report=dict(blender=bpy.app.version_string,file=target.name,sha256=stats['sha256'],objects=len(objs),
            triangles=sum(len(ob.data.polygons) for ob in objs),actions=len(bpy.data.actions),
            groups_per_material=seen,status='PASS')
print(report)
(home/'import-results-r4.json').write_text(json.dumps(report,indent=2)+'\n')
