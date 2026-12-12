"""Terrain height grid at 4 m, conformed to the road profiles.

Inside every ground-level road corridor the grid takes the road altitude, so
the asphalt never floats above or sinks into the relief. Everything else keeps
the LiDAR ground: quays, river banks, cuttings and embankments.

Output: public/lyon/t_<bx>_<bz>.js (257 x 257 heights per 1024 m block).
"""
import pickle
import time

from common import WORK, X0, X1, Z0, Z1, BX, BZ, BLOCK, Raster, write_chunk

import numpy as np
from scipy.ndimage import uniform_filter, distance_transform_edt
from scipy.spatial import cKDTree

CELL = 4
BASE = 140.0      # heights are stored in STEP units above this altitude
STEP = 0.05
DROP = 0.10       # the ground sits this far under the asphalt


def corridor(section):
    side = 1.0 if section['cls'] < 2 else 2.8
    return section['half'] + side


def main():
    started = time.time()
    mnt = Raster('mnt_1m.tif')
    data = mnt.data
    bad = np.isnan(data)
    print(f'terrain model {data.shape}, {bad.mean():.2%} empty, range {np.nanmin(data):.1f}..{np.nanmax(data):.1f}')
    if bad.any():
        # Fill holes (mostly water) from the nearest measured cell, on a coarse copy to save memory.
        coarse = data[::4, ::4]
        hole = np.isnan(coarse)
        index = distance_transform_edt(hole, return_distances=False, return_indices=True)
        filled = coarse[tuple(index)]
        rows, cols = np.nonzero(bad)
        data[rows, cols] = filled[np.minimum(rows // 4, filled.shape[0] - 1), np.minimum(cols // 4, filled.shape[1] - 1)]
    smooth = uniform_filter(data, size=CELL, mode='nearest')
    # Node (i, j) is at world x = X0 + 4 i, z = Z0 + 4 j; raster cell centres are offset by half a metre.
    col0 = int(round(X0 - mnt.west))
    row0 = int(round(Z0 - mnt.north))
    nx = (X1 - X0) // CELL + 1
    nz = (Z1 - Z0) // CELL + 1
    grid = smooth[row0:row0 + (nz - 1) * CELL + 1:CELL, col0:col0 + (nx - 1) * CELL + 1:CELL].astype(np.float64).copy()
    assert grid.shape == (nz, nx), grid.shape
    natural = grid.copy()

    roads = pickle.load(open(WORK / 'roads.pkl', 'rb'))
    xs, zs, ys, rs = [], [], [], []
    for axis in roads['axes']:
        sec = axis['station_section']
        structure = np.array([s['structure'] for s in axis['sections']])[sec]
        passage = np.array([s['passage'] for s in axis['sections']])[sec]
        radius = np.array([corridor(s) for s in axis['sections']])[sec]
        ground = (structure == 0) & ~passage
        # Open the first metres of every tunnel so the relief does not close the portal.
        tunnel = structure == 2
        edge = np.zeros(len(sec), bool)
        for shift in range(1, 5):
            edge[shift:] |= ground[:-shift]
            edge[:-shift] |= ground[shift:]
        keep = ground | (tunnel & edge)
        xs.append(axis['xz'][keep, 0])
        zs.append(axis['xz'][keep, 1])
        ys.append(axis['y'][keep])
        rs.append(radius[keep])
    px, pz, py, pr = (np.concatenate(v) for v in (xs, zs, ys, rs))
    tree = cKDTree(np.column_stack([px, pz]))
    print(f'{len(px)} ground stations, {time.time() - started:.0f} s')

    # Every node inside a corridor takes the lowest road passing there.
    margin = 5.0
    gx, gz = np.meshgrid(X0 + np.arange(nx) * CELL, Z0 + np.arange(nz) * CELL)
    burned = np.zeros(grid.shape, bool)
    rows_per_pass = 256
    reach = float(pr.max() + margin)
    for start in range(0, nz, rows_per_pass):
        sl = slice(start, min(nz, start + rows_per_pass))
        points = np.column_stack([gx[sl].ravel(), gz[sl].ravel()])
        dist, index = tree.query(points, k=8, distance_upper_bound=reach, workers=-1)
        valid = np.isfinite(dist)
        index = np.where(valid, index, 0)
        inside = valid & (dist < pr[index] + margin)
        level = np.where(inside, py[index] - DROP, np.inf).min(axis=1)
        hit = np.isfinite(level)
        block = grid[sl].ravel()
        block[hit] = level[hit]
        grid[sl] = block.reshape(grid[sl].shape)
        burned[sl] = hit.reshape(grid[sl].shape)
    change = np.abs(grid - natural)[burned]
    print(f'burned {burned.mean():.1%} of the nodes, median move {np.median(change):.2f} m, '
          f'95% {np.percentile(change, 95):.2f} m, max {change.max():.1f} m, {time.time() - started:.0f} s')

    np.save(WORK / 'terrain.npy', grid.astype(np.float32))
    np.save(WORK / 'terrain_natural.npy', natural.astype(np.float32))
    total = 0
    per = BLOCK // CELL
    for bz in range(BZ):
        for bx in range(BX):
            part = grid[bz * per:(bz + 1) * per + 1, bx * per:(bx + 1) * per + 1]
            v = np.clip(np.round((part - BASE) / STEP), 0, 65535).astype(np.int64)
            # Residual of the plane predictor left + up - upleft; the game undoes it.
            d = v.copy()
            d[1:, 1:] = v[1:, 1:] - v[1:, :-1] - v[:-1, 1:] + v[:-1, :-1]
            d[0, 1:] = v[0, 1:] - v[0, :-1]
            d[1:, 0] = v[1:, 0] - v[:-1, 0]
            total += write_chunk(f't_{bx}_{bz}', {'h': (d & 0xffff).astype(np.uint16)})
    print(f'{BX * BZ} terrain blocks, {total >> 20} MB, {time.time() - started:.0f} s')


if __name__ == '__main__':
    main()
