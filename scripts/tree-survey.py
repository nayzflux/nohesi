"""Reconcile PCRS trunk axes with the packed map and the Métropole's 2023
MNS/MNT. Run scripts/tree-fetch.py first, then this script from the repo root.
The JS pass checks the resulting trees against actual game geometry.
"""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import zlib

sys.path.insert(0, '.geo/lib')
import numpy as np
from pyproj import Transformer
import rasterio
from rasterio.windows import Window
from scipy.spatial import cKDTree
import shapely as geo

CACHE = Path('.geo')
LIDAR = Path(os.environ.get('LYON_LIDAR', 'F:/lyon-lidar'))


def existing():
    # Read unmodified tiles so a second build never treats the previous
    # additions as source data. Trees and path segments can cross tile edges.
    content = Path('src/map/tiles.js').read_text(encoding='utf8')
    trees, paths, widths = [], [], []
    for key, packed in json.loads(content.split('export default ')[1]).items():
        tile = json.loads(zlib.decompress(base64.b64decode(packed)))
        for kind, x, z, value, *_ in tile[5]:
            if kind in ('tree', 'wood'):
                trees.append([x, z, int(key), kind == 'tree' and value == ''])
        for kind, width, bridge, xy, *_ in tile[4]:
            if kind in ('retaining_wall', 'quay') or bridge:
                continue
            paths.append(geo.LineString(np.asarray(xy).reshape(-1, 2) / 10))
            widths.append(max(width / 20, 1.65 if kind in ('tram', 'rail') else .55) + .4)
    return np.asarray(trees), geo.STRtree(paths), np.asarray(widths)


def measure(east, north, altitude):
    # Group reads in raster blocks. The 8 m halo samples crowns that extend
    # outside a block, including axes near a game-tile boundary.
    result = np.zeros((len(east), 2))
    angle = np.arange(16)[:, None] * np.pi / 8
    radius = np.arange(1, 9)
    dx, dy = np.rint(radius*np.cos(angle)).astype(int), np.rint(radius*np.sin(angle)).astype(int)
    with rasterio.open(LIDAR/'mns_1m.tif') as top, rasterio.open(LIDAR/'mnt_1m.tif') as base:
        if (top.crs.to_epsg() != 2154 or top.crs != base.crs or top.transform != base.transform
                or top.shape != base.shape or top.res != (1., 1.)):
            raise ValueError('Expected aligned 1 m Lambert-93 MNS and MNT')
        x = np.floor(east - top.bounds.left).astype(int)
        y = np.floor(top.bounds.top - north).astype(int)
        valid = (x >= 8) & (x < top.width-8) & (y >= 8) & (y < top.height-8)
        block = (x // 1024) + (y // 1024) * ((top.width+1023)//1024)
        for b in np.unique(block[valid]):
            idx = np.flatnonzero(valid & (block == b))
            x0, y0 = x[idx].min()-8, y[idx].min()-8
            win = Window(x0, y0, x[idx].max()-x0+9, y[idx].max()-y0+9)
            ground = base.read(1, window=win)
            heights = top.read(1, window=win) - ground
            heights[(ground < 140) | (ground > 550) | (heights > 40)] = 0
            i, j = y[idx]-y0, x[idx]-x0
            core = heights[i[:, None] + np.repeat([-1, 0, 1], 3),
                           j[:, None] + np.tile([-1, 0, 1], 3)]
            h = np.percentile(core, 80, axis=1)
            # A canopy must cover the trunk, have support from nearby cells
            # and taper. A solitary pole or a flat roof is not a tree.
            rays = heights[i[:, None, None]+dy, j[:, None, None]+dx]
            foliage = (rays >= np.maximum(2., h*.35)[:, None, None]) & (rays <= h[:, None, None]+3)
            reach = np.cumprod(foliage, axis=2).sum(axis=2)
            diameter = 2*np.mean(np.sort(reach, axis=1)[:, 2:-4], axis=1)+.6
            z = altitude[idx]
            ok = ((h >= 3.6) & (h <= 30) & (core[:, 4] > .35*h)
                  & ((core > .45*h[:, None]).sum(axis=1) >= 5)
                  & (diameter >= 2.) & (np.ptp(rays[:, :, :3], axis=(1, 2)) > .6)
                  & ((z <= 140) | (z >= 550) | (np.abs(z - ground[i, j]) < 2)))
            result[idx[ok], 0] = h[ok]
            result[idx[ok], 1] = np.minimum(diameter[ok], np.minimum(15, h[ok]*.9))
    return np.rint(result*5).astype(int)


def main():
    with np.load(CACHE/'pcrs-trees.npz') as data:
        coords, dates = data['coords'], data['dates']
    lon, lat = Transformer.from_crs(2154, 4326, always_xy=True).transform(*coords[:, :2].T)
    # Quantize first so tile ownership and clearance match the rendered trunk.
    xy = np.rint(np.column_stack([(lon-4.83365)*778000, (45.7578-lat)*1111400])).astype(int)
    inside = ((xy >= [-57600, -57600]) & (xy < [72000, 76800])).all(axis=1)
    xy, coords, dates = xy[inside], coords[inside], dates[inside]
    trees, paths, widths = existing()
    distance, near = cKDTree(trees[:, :2]).query(xy)
    patch = (distance <= 15) & (trees[near, 3] == 1)
    create = distance >= 40
    # Exclude tramways, cycle tracks and paths even when they are stored in
    # another tile. Test actual widths after a cheap envelope query.
    pts = geo.points(xy / 10)
    src, dst = paths.query(pts, predicate='dwithin', distance=widths.max())
    conflict = geo.distance(pts[src], paths.geometries[dst]) < widths[dst]
    create[src[conflict]] = False
    keep = create | patch
    print('In map', len(xy), 'new candidates', create.sum(), 'size candidates', patch.sum(), flush=True)
    xy, coords, dates, near, patch = (v[keep] for v in (xy, coords, dates, near, patch))
    dims = measure(*coords.T)
    priority = np.lexsort((dims[:, 0], dates))[::-1]
    rows = []
    for k in priority:
        h, d = dims[k]
        if h == 0:
            continue
        x, z = xy[k]
        tile = (x//2400)*1000 + z//2400
        if patch[k]:
            x, z, tile = trees[near[k], :3]
        rows.append([int(v) for v in (tile, x, z, h, d, patch[k])])
    print('LiDAR supported', len(rows), flush=True)
    (CACHE/'tree-survey.json').write_text(json.dumps(rows, separators=(',', ':')), encoding='utf8')
    subprocess.run(['node', 'scripts/tree-survey.mjs'], check=True)


if __name__ == '__main__':
    main()
