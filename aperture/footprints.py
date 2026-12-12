"""Rebuild Rust's planar inputs from all 169,296 vertices of each display."""
import argparse
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

from run import NAMES, vertices

PATH = Path(__file__).with_name('footprints.csv')


def export():
    rows = ['model,x_mm,y_mm,height_mm']
    for name in NAMES:
        xyz, _ = vertices(name)
        height = np.ptp(xyz[:, 2])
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
    print(f'Checked {len(NAMES)} planar hulls and {len(result.splitlines()) - 1} extreme points.')
