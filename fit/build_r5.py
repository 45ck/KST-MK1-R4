"""Rebuild the R5 costume mesh and check the committed arrays by default.

Run with NumPy 2.3.5, SciPy 1.17.0 and manifold3d 4.0.0. Coordinates are mm.
Only --write replaces the reference. These edits apply to the digital model.
"""
import argparse
import hashlib
import io
from pathlib import Path

import manifold3d as md
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
INPUTS = {
    'review.npz': '8379248b01c3dae2d95fa873c95bd1c32fc1cdd081e940b4a10db31d1b567f07',
    'mesh.npz': 'a19cc2766a643f764a7a88a76303f02957e8ce6f16fc0cf1f334d496a451426a',
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(name):
    payload = (HERE / name).read_bytes()
    require(hashlib.sha256(payload).hexdigest() == INPUTS[name], f'Unexpected source {name}')
    with np.load(io.BytesIO(payload), allow_pickle=False) as archive:
        return dict(archive)


def indexed(triangles):
    v, f = np.unique(triangles.reshape(-1, 3), axis=0, return_inverse=True)
    return v, f.reshape(-1, 3)


def components(xyz, ids):
    # Sort groups by ID. Label connected triangles by their first unique vertex.
    for group in range(74):
        rows = np.flatnonzero(ids == group)
        vertices, faces = indexed(xyz[rows])
        a, b = faces.ravel(), faces[:, [1, 2, 0]].ravel()
        edges = coo_matrix((np.ones(a.size), (a, b)), shape=(len(vertices),) * 2)
        count, label = connected_components(edges, directed=False)
        for k in range(count):
            yield group, rows[label[faces[:, 0]] == k]


def check_solid(solid, label, *, connected=True):
    require(solid.status() == md.Error.NoError and solid.volume() > 0, f'Invalid volume in {label}')
    shells = solid.decompose()
    require(all(item.volume() > 0 for item in shells), f'Nonpositive shell in {label}')
    if connected:
        require(len(shells) == 1, f'Split component in {label}')
    return solid


def solid(triangles, label, *, connected=True):
    vertices, faces = indexed(triangles)
    mesh = md.Manifold(md.Mesh64(vertices, faces.astype(np.uint64)))
    return check_solid(mesh, label, connected=connected)


def cross(t):
    return np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])


def normals(t):
    n = cross(t)
    length = np.linalg.norm(n, axis=1)
    require((length > 0).all(), 'Collapsed face')
    return n / length[:, None]


def bounds(t):
    return t.min((0, 1)), t.max((0, 1))


def overlaps(a, b):
    return np.all(a[1] >= b[0]) and np.all(b[1] >= a[0])


def cutter(t):
    # Offset each shared vertex along the mean direction of its adjacent
    # unit normals. This parameter is not a guaranteed minimum gap.
    v, f = indexed(t)
    summed = np.zeros_like(v)
    np.add.at(summed, f.ravel(), np.repeat(normals(t), 3, axis=0))
    v += 0.7 * summed / np.maximum(1e-9, np.linalg.norm(summed, axis=1))[:, None]
    expanded = v[f]
    return bounds(expanded), solid(expanded, 'wearer proxy')


def regularise(raw):
    # Very thin triangles can reverse during float32 export. Relax shared
    # vertices using the gradient of projected double area on each face.
    v, f = indexed(raw)
    n = normals(raw)
    for _ in range(110):
        t = v[f]
        edge = t[:, [1, 2, 0]] - t[:, [2, 0, 1]]
        longest = np.linalg.norm(edge, axis=2).max(axis=1)
        deficit = 0.001 * longest - (cross(t) * n).sum(axis=1)
        if deficit.max() < 1e-10:
            break
        bad = np.flatnonzero(deficit > 0)
        gradient = np.cross(edge[bad], n[bad, None, :])
        step = gradient * (deficit[bad] / np.sum(gradient**2, axis=(1, 2)))[:, None, None]
        dz = np.zeros_like(v)
        np.add.at(dz, f[bad].ravel(), step.reshape(-1, 3))
        v += dz * 0.6
    result = v[f]
    require(((cross(result) * n).sum(axis=1) > 0).all(), 'Face reversed in cleanup')
    return result


def rebuild():
    review, original = load('review.npz'), load('mesh.npz')
    ids, rgb = review['part'], review['rgb']
    x = review['xyz'].astype(float)
    require(np.array_equal(ids, original['part']), 'Different group order')
    cuffs = (ids == 21) | (ids == 29)
    x[cuffs] = original['xyz'][cuffs]

    pieces = list(components(x, ids))
    # Groups 1–10 supply temporary proxies. Face, hair and helmet are unchanged.
    cutters = [cutter(x[rows]) for g, rows in pieces if g < 10]
    equipment = [(g, rows) for g, rows in pieces if g >= 12]
    require(len(equipment) == 646, 'Unexpected equipment component count')
    wearer = ids < 12
    coords, tags, colours = [x[wearer]], [ids[wearer]], [rgb[wearer]]
    changed = set()
    groups = set()
    for k, (group, rows) in enumerate(equipment, start=1):
        t, colours_k = x[rows], rgb[rows]
        if k == 27:
            require(group == 13, 'Unexpected chest component')
            t = t * (1.05, 1.06, 1.0)
        box = bounds(t)
        nearby = [body for limits, body in cutters if overlaps(box, limits)]
        if group < 68 and nearby:
            # Some unchanged R4 pieces touch only at a vertex. Each actual
            # cut must start and finish as one connected, positive shell.
            source = solid(t, k, connected=False)
            cut = md.Manifold.batch_boolean([source, *nearby], md.OpType.Subtract)
            require(cut.status() == md.Error.NoError, f'Subtraction error in {k}')
            if cut.volume() / source.volume() < 1 - 1e-9:
                check_solid(source, k)
                check_solid(cut, k)
                out = check_solid(cut.simplify(0.028), k).to_mesh64()
                revised = out.vert_properties[out.tri_verts]
                nearest = cKDTree(t.mean(1)).query(revised.mean(1))[1]
                colours_k = colours_k[nearest]
                t = revised
                changed.add(k)
                groups.add(group)
        coords.append(t)
        colours.append(colours_k)
        tags.append(np.full(len(t), group, dtype=ids.dtype))
    raw, part, rgb = map(np.concatenate, (coords, tags, colours))
    require(len(raw) == 66732 and len(changed) == 116 and len(groups) == 26,
            f'Unexpected {len(changed)} cuts in {len(groups)} groups, {len(raw)} faces')
    xyz = raw.copy()
    for group in range(12, 68):
        xyz[part == group] = regularise(raw[part == group])
    distance = np.linalg.norm(xyz - raw, axis=2)
    require(distance.max() <= 0.000674, 'Cleanup displacement exceeded the regression limit')
    require(np.array_equal(xyz[part < 12], x[wearer]), 'Wearer coordinates changed')
    offsets = np.cumsum([len(block) for block in coords])
    for k, (group, _) in enumerate(equipment, start=1):
        if group < 68:
            t = xyz[offsets[k - 1]:offsets[k]]
            solid(t, f'final piece {k}', connected=k in changed)
    print(f'{len(changed)} cuts in {len(groups)} groups, {len(x)} to {len(raw)} triangles. '
          f'Maximum cleanup shift {distance.max():.12f} mm.')
    return dict(xyz=xyz, part=part, rgb=rgb)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--write', action='store_true', help='Replace fit/r5.npz after checks')
    args = parser.parse_args()
    target = HERE / 'r5.npz'
    model = rebuild()
    if args.write:
        np.savez_compressed(target, **model)
    with np.load(target, allow_pickle=False) as ref:
        require(set(ref.files) == set(model), 'Wrong array names')
        for key, value in model.items():
            expected = ref[key]
            require(expected.dtype == value.dtype and expected.shape == value.shape and
                    expected.tobytes() == value.tobytes(),
                    f'R5 rebuild mismatch in {key}')
    print('R5 coordinates, group IDs and RGB bytes all match exactly.')


if __name__ == '__main__':
    main()
