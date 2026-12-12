"""Check R5 against the original detector, R4, two known failures and 752 poses."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory

import manifold3d as md
import numpy as np
from scipy.sparse.csgraph import connected_components

FIT = Path(__file__).resolve().parent
POSES = FIT.parent / 'poses'
sys.path.insert(0, str(POSES))
from sweep import Test, configs, readmesh
from reshape import system

DEST = FIT.parent / 'integration/geometry.json'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def strict(name):
    # Run the released detector unchanged, including its known positive control.
    with TemporaryDirectory() as folder:
        dest = Path(folder)
        for f in ['parts.json', 'intersections.py']:
            copyfile(FIT/f, dest/f)
        copyfile(FIT/(name+'.npz'), dest/'mesh.npz')
        subprocess.run([sys.executable, str(dest/'intersections.py')],
                       check=True, capture_output=True)
        data = json.loads((dest/'intersections.json').read_text())
        require(data['tested_group_pairs'] == 744, 'Wrong strict test coverage')
        return data


def clear(data):
    require(not data['pairs'] and data['crossing_group_pairs'] == 0,
            'Strict wearer crossings at rest')


def solid_parts(points):
    """Partition on shared vertices. Open groups are tested separately as surfaces."""
    for p in points:
        v, f, _, _, graph = system(p.reshape(-1, 3, 3))
        count, ids = connected_components(graph, directed=False)
        for i in range(count):
            corners = v[f[ids[f[:, 0]] == i]]
            vertices, indices = np.unique(corners.reshape(-1, 3), axis=0, return_inverse=True)
            part = md.Manifold(md.Mesh64(vertices, indices.reshape(-1, 3).astype(np.uint64)))
            require(part.status() == md.Error.NoError and part.volume() > 0, 'Invalid solid')
            yield part


def volume_audit(points):
    body = list(solid_parts(points[:10]))
    gear = list(solid_parts(points[12:68]))
    tested = 0
    for a in body:
        lo, hi = np.reshape(a.bounding_box(), (2, 3))
        for b in gear:
            start, end = np.reshape(b.bounding_box(), (2, 3))
            if np.all(lo <= end) and np.all(hi >= start):
                result = a ^ b
                require(result.status() == md.Error.NoError and abs(result.volume()) <= 1e-6,
                        'Closed parts overlap above 1e-6 cubic millimetres')
                tested += 1
    return dict(body_components=len(body), equipment_components=len(gear),
                possible_pairs=len(body)*len(gear), bounding_box_candidates=tested,
                over_1e_6_mm3=0, excluded_groups=[11, 12, 69, 70, 71, 72, 73, 74])


def rows(filename):
    with (POSES / (filename+'.csv')).open(newline='') as f:
        return [(r['case'], int(r['index']),
                 *(float(r[k+'_deg']) for k in ('right', 'bend', 'side', 'left')),
                 tuple(float(r[k+'_mm']) for k in 'xyz'))
                for r in csv.DictReader(f) if r['kind'] == 'wearer']


def model(points):
    test = Test(points)
    test.baseline = test.evaluate(next(configs()))[0]
    return test


def wearer(pairs):
    return {p for p in pairs if p[0] <= 12}


def matched(old, new, poses):
    digest = hashlib.sha256()
    result = dict(positions=len(poses), fewer=0, equal=0, more=0, clear=0,
                  r4_wearer_total=0, r5_wearer_total=0, r5_peak=0,
                  added_wearer=[], added_equipment=[], worse_positions=[])
    for i, pose in enumerate(poses):
        if i % 8 == 0:
            old.cache.clear()
            new.cache.clear()
        a, b = old.evaluate(pose)[0], new.evaluate(pose)[0]
        na, nb = len(wearer(a)), len(wearer(b))
        digest.update(json.dumps([pose, sorted(a), sorted(b)], separators=(',', ':')).encode())
        result['r4_wearer_total'] += na
        result['r5_wearer_total'] += nb
        result['r5_peak'] = max(nb, result['r5_peak'])
        result['fewer' if nb < na else 'more' if nb > na else 'equal'] += 1
        if nb > na:
            result['worse_positions'].append([*pose[:2], na, nb])
        result['clear'] += int(nb == 0)
        for kind, delta in [('wearer', wearer(b-a)), ('equipment', b-a-wearer(b-a))]:
            if delta:
                result['added_'+kind].append([*pose[:2], [list(p) for p in sorted(delta)]])
    result['pose_and_pair_sha256'] = digest.hexdigest()
    return result


def audit():
    before, after = strict('review'), strict('r5')
    require(before == json.loads((FIT/'review-strict.json').read_text()), 'Changed R4 record')
    try:
        clear(before)
    except ValueError as exc:
        require(str(exc) == 'Strict wearer crossings at rest' and
                before['crossing_group_pairs'] == 36, 'Unexpected R4 failure')
    else:
        raise ValueError('The R4 negative control passed')
    clear(after)
    old, new = [model(readmesh(FIT/name)) for name in ('review.npz', 'r5.npz')]
    require(all(np.array_equal(a, b) for a, b in zip(old.points[:12], new.points[:12])),
            'Wearer geometry changed')
    require(len(wearer(old.baseline)) == 38 and not wearer(new.baseline), 'Resting wearer contacts')
    require(old.baseline-wearer(old.baseline) == new.baseline and len(new.baseline) == 123,
            'Resting equipment pair identities changed')
    for scale in (1., .001):
        rounded = [((p*scale).astype('f').astype(float)/scale) for p in new.points]
        for original, reduced in zip(new.points, rounded):
            def normals(points):
                t = points.reshape(-1, 3, 3)
                return np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
            require(np.all((normals(original)*normals(reduced)).sum(axis=1) > 0),
                    'Binary32 changed orientation or collapsed a face')
        require(not wearer(model(rounded).baseline), 'Rounding introduced a surface contact')
    mixed, held = rows('mixed'), rows('holdout')
    require((len(mixed), len(held)) == (128, 512), 'Missing comparisons')
    issue = json.loads((FIT/'review.json').read_text())['issue67_mm']
    c067 = ('offset', 67, 0, 0, 0, 0, tuple(issue))
    j114, = [p for p in mixed if p[1] == 114]
    cuff = {(22, 70), (22, 72)}
    require(cuff <= old.evaluate(j114)[0] and not cuff & new.evaluate(j114)[0],
            'J114 cuff regression')
    require((4, 25) in model(readmesh(FIT/'stable.npz')).evaluate(c067)[0] and
            (4, 25) not in new.evaluate(c067)[0], 'C067 shin regression')
    record = dict(strict=after, r4_strict_rejected=36, r4_touch_inclusive=38,
                  r5_touch_inclusive=0, unchanged_equipment_pairs=123,
                  r5_triangles=sum(len(p)//3 for p in new.points),
                  rounding_checks=['binary32 mm', 'binary32 m'], closed=volume_audit(new.points),
                  absent_in_r5=dict(C067=[[4, 25]], J114=[[22, 70], [22, 72]]))
    for name, samples in [('grid', list(configs())), ('holdout', held), ('mixed', mixed)]:
        stats = matched(old, new, samples)
        print(name, {k: len(v) if isinstance(v, list) else v for k, v in stats.items()}, flush=True)
        record[name] = stats
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report = audit()
    if args.write:
        DEST.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    require(json.loads(DEST.read_text()) == report, 'Result differs from saved geometry audit')
    print('R4 rejected. R5 clear at rest. Checked both known pairs at J114 and the C067 shin.')
