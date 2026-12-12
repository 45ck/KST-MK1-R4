"""Rebuild Rust's planar inputs and check R5 directly on the unreduced mesh."""
import argparse
import csv
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

from run import NAMES, margins, project, sweep, verdict, vertices

PATH = Path(__file__).with_name('footprints.csv')
PROFILES = (*NAMES, 'r5')


def check_r5(xyz, height):
    """The outline stayed unchanged. Test that assumption against the original R4 rows."""
    # No hull data enters this calculation. In a quarter turn, the largest
    # reachable projection of a point is its radius if it can align with the
    # axis, otherwise one of its endpoint projections. Use all R5 vertices.
    (lo, _), (hi, _) = sweep(xyz)
    # Independent uniform grid uses every distinct XY coordinate. An interior
    # extremum can fall at most half a sample away. The worst possible loss
    # of projected radius there is r * (1 - cos(half step)).
    xy = np.unique(xyz[:, :2], axis=0)
    low, high = np.inf, -np.inf
    for degrees in np.array_split(np.linspace(0., 90., 9001), 96):
        theta = np.deg2rad(degrees)
        points = xy @ np.stack((np.cos(theta), -np.sin(theta)))
        low, high = min(low, points.min()), max(high, points.max())
    radius = np.max(np.linalg.norm(xy, axis=1))
    bound = radius * (1 - np.cos(np.deg2rad(0.005))) + 1e-9
    if not (-1e-9 <= low - lo <= bound and -1e-9 <= hi - high <= bound):
        raise ValueError('R5 quarter turn disagrees with 9,001 sampled angles')
    extents = {str(i): project(xyz, i) for i in range(0, 91, 5)}
    extents['full turn'] = lo, hi
    seen = set()
    with PATH.with_name('cases.csv').open(newline='') as f:
        for row in csv.DictReader(f):
            if row['model'] != 'review':
                continue
            yaw = row['yaw_deg']
            width, opening, shift = (int(row[k]) for k in ('width_mm', 'height_mm', 'offset_mm'))
            key = yaw, width, opening, shift
            if key in seen:
                raise ValueError(f'Duplicate R4 case {key}')
            seen.add(key)
            gaps = margins(*extents[yaw], height, width, opening, shift)
            expected = [float(row[k]) for k in ('left_gap_mm', 'right_gap_mm', 'top_gap_mm')]
            if not np.allclose(gaps, expected, atol=5.01e-7, rtol=0) or verdict(gaps) != row['result']:
                raise ValueError(f'R5 projection differs from R4 at {key}. Review both references.')
    if len(seen) != 400:
        raise ValueError('Incomplete R4 projection grid')


def export():
    rows = ['model,x_mm,y_mm,height_mm']
    for name in PROFILES:
        xyz, _ = vertices(name)
        height = np.ptp(xyz[:, 2])
        if name == 'r5':
            check_r5(xyz, height)
        # Use sorted distinct points so repeated source vertices and mesh order
        # cannot influence the order of the exported vertices.
        xy = np.unique(xyz[:, :2], axis=0)
        hull = ConvexHull(xy)
        for x, y in xy[sorted(hull.vertices)]:
            rows.append(f'{name},{x:.17g},{y:.17g},{height:.17g}')
    return ('\n'.join(rows) + '\n').encode('ascii')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = export()
    if args.write:
        PATH.write_bytes(result)
    elif PATH.read_bytes() != result:
        raise SystemExit('Footprint mismatch. Inspect source coordinates before replacing the table.')
    print(f'Checked {len(PROFILES)} planar hulls, {len(result.splitlines()) - 1} extreme points '
          'and 400 full-mesh R5 projections.')
