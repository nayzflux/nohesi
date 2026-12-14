"""Fit surveyed walking ramps and staircases to the local classified LAS archive."""
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import os

from common import GEO, LIDAR
import laspy
import numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree
from roof_source import LAMBERT, source, block, Patch
from lyon_breaklines import sample

REVERSE = Transformer.from_crs(2154, 4326, always_xy=True)


@dataclass
class Stair:
    key: int
    data: list
    points: np.ndarray
    distance: np.ndarray
    heights: np.ndarray
    levels: list | None = None


def stairs(grid, only):
    tiles = source('step-survey')
    for key in sorted(tiles) if only is None else [only]:
        for data in block(tiles, key):
            _, kind, _, _, _, _, width, xy, cuts, levels = data
            if kind != 'steps' or levels or len(cuts) < 5 or width < 85:
                continue
            start, end = np.array(xy).reshape(2, 2)/100
            length = np.linalg.norm(end-start)
            edges = np.r_[0, np.array(cuts)/100, length]
            if np.min(np.diff(edges)) <= .07:
                continue
            # A broad PCRS landing contributes no step to the total rise.
            rank = np.r_[0, np.cumsum(np.diff(edges) < .72)]
            at = np.r_[0, (edges[:-1]+edges[1:])/2, length]
            points = start+(end-start)*(at/length)[:, None]
            yield Stair(key, data, points, np.r_[0, rank[1:], rank[-1]], sample(grid, *points.T))


def laser(points):
    """Coalesce requests by 500 m LAZ block, then only retain nearby returns."""
    if not len(points):
        return []
    e, n = LAMBERT.transform(4.83365+points[:, 0]/77800, 45.7578-points[:, 1]/111140)
    tasks = defaultdict(list)
    for i, (x, y) in enumerate(zip(e, n)):
        tasks[(int(x//500)*5, int(y//500)*5+5)].append(i)
    result = [None]*len(points)
    missing = 0
    print(len(tasks), 'laser blocks,', len(points), 'stations', flush=True)
    for count, ((a, b), ids) in enumerate(sorted(tasks.items()), 1):
        path = LIDAR/'global_2023'/f'{a}-{b}.laz'
        if not path.exists():
            missing += 1
            continue
        # A tiny per-block measurement cache keyed by the exact sample
        # positions, collector version and input revision. No pickle data.
        meta = path.stat()
        stamp = hashlib.sha256(f'v1/{meta.st_size}/{meta.st_mtime_ns}'.encode()
                               + points[ids].tobytes()).hexdigest()[:20]
        cache = GEO/'walk-laser'/f'{a}-{b}-{stamp}.npz'
        if cache.exists():
            with np.load(cache) as data:
                offsets, rows = data['offsets'], data['rows']
                for i, lo, hi in zip(ids, offsets, offsets[1:]):
                    if lo < hi:
                        result[i] = rows[lo:hi]
            continue
        # 2 m bins with one cell halo; coordinates in the file are cm.
        u, v = (e[ids]//2-a*50).astype(int), (b*50-n[ids]//2).astype(int)
        keep = np.zeros((253, 253), bool)
        for i in range(3):
            for j in range(3):
                keep[u+i, v+j] = True
        parts = []
        with laspy.open(path, laz_backend=laspy.LazBackend.Lazrs) as cloud:
            if not (np.allclose(cloud.header.scales, .01) and np.allclose(cloud.header.offsets, 0)):
                raise ValueError(f'Unsupported units: {path}')
            for p in cloud.chunk_iterator(1_000_000):
                hit = keep[p.X//200-a*50+1, b*50-p.Y//200+1]
                if not hit.any():
                    continue
                cls = np.asarray(p.classification)[hit]
                x, z = REVERSE.transform(p.X[hit]/100, p.Y[hit]/100)
                pts = np.column_stack(((x-4.83365)*77800, (45.7578-z)*111140,
                                       p.Z[hit]/100, cls))
                parts.append(pts[(cls == 2) | (cls == 1)])
        if parts:
            local = np.concatenate(parts)
            neighbours = cKDTree(local[:, :2]).query_ball_point(points[ids], .56)
            cache.parent.mkdir(exist_ok=True)
            offsets = np.r_[0, np.cumsum([len(x) for x in neighbours])]
            tmp = cache.with_suffix(f'.{os.getpid()}.npz')
            np.savez_compressed(tmp, offsets=offsets,
                                rows=local[[j for rows in neighbours for j in rows]])
            tmp.replace(cache)
            for i, rows in zip(ids, neighbours):
                if len(rows):
                    result[i] = local[rows]
        if count % 10 == 0:
            print('Laser', count, '/', len(tasks), flush=True)
    if missing:
        print('Missing LAZ blocks:', missing, 'of', len(tasks), flush=True)
        if missing == len(tasks):
            raise FileNotFoundError(f'No survey in {LIDAR}/global_2023')
    return result


def stair_fit(item, readings):
    """Fit a constant riser to independent height modes, not a min-height DTM.

    On the upper part of a flight the stair returns may be class 1 while
    returns from the street below remain in class 2. Require increasing
    support across the surveyed PCRS tread positions to select a level.
    """
    axis = item.points[-1]-item.points[0]
    axis /= np.linalg.norm(axis)
    modes = []
    for i, (point, cloud) in enumerate(zip(item.points, readings)):
        if cloud is None:
            continue
        select = np.abs((cloud[:, :2]-point)@axis) <= .125
        y = np.sort(cloud[select, 2])
        for group in np.split(y, np.flatnonzero(np.diff(y) > .10)+1):
            if len(group) >= 4 and group[-1]-group[0] <= .28:
                modes.append((i, np.median(group)))
    count = len(item.points)
    if len(modes) < .72*count:
        return
    i, y = np.array(modes).T
    rank = item.distance[i.astype(int)]
    best = None
    for sign in (-1, 1):
        for step in np.arange(.113, .212, .003):
            start = y-sign*step*rank
            median = np.median(start)
            # Multiple levels on a single tread must not count twice.
            delta = np.full(count, np.inf)
            np.minimum.at(delta, i.astype(int), abs(start-median))
            seen = np.flatnonzero(delta < .107)
            if len(seen) < count*.73 or seen[0] > 2 or seen[-1] < count-3:
                continue
            weight = np.sum(np.maximum(0, .107-delta))
            if best is None or weight > best[0]:
                ok = abs(start-median) < .107
                best = weight, np.polyfit(rank[ok], y[ok], 1)
    if best is None:
        return
    slope, origin = best[1]
    prediction = origin+slope*item.distance
    # A short first or final interval can already be on the adjacent
    # landing. Trust a direct return there within one riser of the fit.
    for j in (0, count-1):
        landings = y[i == j]
        if len(landings):
            nearest = landings[np.argmin(np.abs(landings-prediction[j]))]
            if abs(nearest-prediction[j]) < .237:
                prediction[j] = nearest
    error = np.abs(prediction-item.heights)
    if (.108 < abs(slope) < .216 and np.median(error) < .86 and error.max() < 2.6
            and abs(prediction[-1]-prediction[0]) < .79*np.linalg.norm(item.points[-1]-item.points[0])):
        return np.rint(prediction[[0, -1]]*100).astype(int).tolist()


def profile(points, base, raw, edges):
    """Use ground-class returns for an open ramp supported by the terrain."""
    distance = np.r_[0, np.linalg.norm(np.diff(points, axis=0), axis=1).cumsum()]
    heights = np.full(len(points), np.nan)
    for i, cloud in enumerate(raw):
        if cloud is None:
            continue
        ground = cloud[cloud[:, 3] == 2, 2]
        if len(ground) >= 5 and np.ptp(np.percentile(ground, [15, 85])) < .34:
            heights[i] = np.median(ground)
    if edges is not None:
        # Interpolate through a canopy or the shadow of a wall only if
        # both surveyed sides identify the same grade.
        agree = (np.abs(edges[:, 0]-edges[:, 1]) < .30) & ~np.isfinite(heights)
        heights[agree] = np.mean(edges[agree], axis=1)
    ok = np.isfinite(heights) & (np.abs(heights-base) < 1.6)
    if ok.sum() < max(4, .58*len(points)):
        return
    observed = distance[ok]
    if observed[0] > 2.2 or distance[-1]-observed[-1] > 2.2 or np.diff(observed).max() > 8:
        return
    y = np.interp(distance, observed, heights[ok])
    # Endpoint readings are shared by all parts. Smooth isolated outliers
    # inside the ramp but do not extrapolate a large step to a junction.
    chord = (distance[1:-1]-distance[:-2])/(distance[2:]-distance[:-2])
    mid = y[:-2]+(y[2:]-y[:-2])*chord
    y[1:-1] = np.clip(y[1:-1], mid-.095, mid+.095)
    if np.max(np.abs(np.diff(y))/np.diff(distance)) > .36:
        return
    return y


def ortho_check(walk):
    """Veto widening over a clearly visible grass verge, never through canopy."""
    p = walk.points
    frame = Patch(np.array(walk.axis.bounds).reshape(2, 2), .16, pad=6)
    try:
        photo = frame.get()
    except FileNotFoundError:
        return
    tangent = np.gradient(p, axis=0)
    normal = np.column_stack((-tangent[:, 1], tangent[:, 0]))
    normal /= np.maximum(np.linalg.norm(normal, axis=1)[:, None], .001)
    def green(offset):
        x, y = frame.pixel(p+normal*offset[:, None]).T
        b, g, r = photo[y, x].astype(float).T
        return (g > r*1.14) & (g > b*1.17) & (g > 65)
    offsets = .43*walk.widths
    centre = green(offsets*0)
    outer = green(offsets) | green(-offsets)
    if centre.mean() > .15:
        return
    run = np.convolve((outer & ~centre).astype(int), [1, 1, 1], mode='same')
    wide = (run == 3) & (walk.widths > walk.width*1.25)
    walk.widths[wide] = np.minimum(walk.widths[wide], walk.width*1.25)
