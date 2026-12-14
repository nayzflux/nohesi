"""Measure ground-level facade setback in the precise game frame, offline.

Inputs:
  python scripts/fetch-pcrs.py --facades
  .geo/terrain-shared.npy, facade_survey.py and facade_frames.py frame export
  Optional mesh_survey.py depth images (original survey frame).
Source: https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-facade
(Métropole de Lyon, Licence Ouverte 2.0).

  python -B scripts/geo/mesh_recess.py --tiles 0 -1 -999 --dry-run
  python -B scripts/geo/mesh_recess.py
  python -B scripts/geo/mesh_recess.py --depth-tiles
  python -B scripts/geo/mesh_recess.py --municipal

recess/<tile>.pkl maps (group, id, slot) to (metres inward, quality byte).
Positive = wall behind model, negative = nearer street. Zero is observed
coincidence. Missing = unknown. Quality ranks support, not a probability.
Quality 160..180 is from the mesh alone. Above 180 requires a PCRS survey.
slopes/<tile>.pkl contains only the independently confirmed gentle slopes.
If present, apply offset + slope * (u - width/2), metres, u along direction.
"""
import argparse
import json
from collections import Counter, defaultdict
from itertools import chain
import math
import pickle
import time

from mesh_tiles import CACHE, ROOT, WORK
from facade_images import SCALE, write_cache
from mesh_survey import distinct_walls
from facade_frames import FRAMES, frame, frames
from mesh_municipal import MUNICIPAL, changed
import cv2
import numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree


class Edges:
    """PCRS segments. Do not join consecutive features or count a gap as support."""

    def __init__(self, xyz, offsets):
        delta = np.diff(xyz, axis=0)
        valid = np.hypot(*delta[:, :2].T) > .08
        valid[offsets[1:-1] - 1] = False
        start = xyz[:-1][valid]
        delta = delta[valid]
        # Bound segment mid-point lookups even along very long buildings.
        count = np.ceil(np.hypot(*delta[:, :2].T) / 8).astype(int)
        idx = np.repeat(np.arange(len(count)), count)
        order = np.arange(len(idx)) - (np.cumsum(count) - count)[idx]
        a, b = start.T[2], (start + delta).T[2]
        known = (a > 120) & (b > 120) & (a < 500) & (b < 500)
        start = start[idx]
        delta = delta[idx] / count[idx, None]
        center = start + delta * (order + .5)[:, None]
        center[~known[idx], 2] = 0  # many altitudes are 0 or 999.99
        self.cx, self.cz, self.alt = center.T
        self.vx, self.vz = delta[:, :2].T
        self.tree = cKDTree(center[:, :2])

    @classmethod
    def load(cls):
        with np.load(ROOT / '.geo/pcrs-facades.npz') as data:
            xyz = data['coords'].astype(float)
            lon, lat = Transformer.from_crs(2154, 4326, always_xy=True).transform(*xyz[:, :2].T)
            xyz[:, 0] = (lon - 4.83365) * 77800
            xyz[:, 1] = (45.7578 - lat) * 111140
            return cls(xyz, data['offsets'])

    def candidates(self, batch):
        """Return parallel intervals in wall metres, plus their per-edge extents."""
        result = defaultdict(list)
        if not batch:
            return result
        data = np.asarray([(*w['origin'], *w['direction'], w['width'], w['facing'], w['street'])
                           for w in batch])
        x, z, dx, dz, width, f, ground = data.T
        centers = np.column_stack((x + dx*width/2, z + dz*width/2))
        neighbors = self.tree.query_ball_point(centers, width/2 + 6, return_sorted=True)
        i = np.repeat(np.arange(len(batch)), [len(ns) for ns in neighbors])
        if not len(i):
            return result
        j = np.fromiter(chain.from_iterable(neighbors), dtype=int, count=len(i))
        x, z, dx, dz, width, f, ground = data[i].T
        ex, ez, alt = self.cx[j] - x, self.cz[j] - z, self.alt[j]
        vx, vz = self.vx[j], self.vz[j]
        mid = ex * dx + ez * dz
        span = vx * dx + vz * dz
        # The outward normal is f*(-dz,dx). Setback is inward.
        off = f * (ex * dz - ez * dx)
        tilt = f * (vx * dz - vz * dx)
        left = np.maximum(0, mid - np.abs(span)/2)
        right = np.minimum(width, mid + np.abs(span)/2)
        keep = (right - left > .08) & (np.abs(tilt) < math.tan(math.radians(3))*np.abs(span))
        keep &= (np.abs(off) < 1.8) & ((alt == 0) | (np.abs(alt - ground) < 1.8))
        for k in np.flatnonzero(keep):
            lo = (left[k] - mid[k]) / span[k]
            hi = (right[k] - mid[k]) / span[k]
            a, b = off[k] + lo*tilt[k], off[k] + hi*tilt[k]
            result[i[k]].append((left[k], right[k], a, b, bool(alt[k]), j[k],
                                 min(lo, hi)*abs(span[k]), max(lo, hi)*abs(span[k])))
        return result


def frontage(width, segments):
    """Vote once on each interval, even if a survey line is duplicated."""
    # Use one vote per length, even when two survey lines coincide.
    count = max(32, min(256, math.ceil(width / .15)))
    votes = [None] * count
    with_z = 0
    for lo, hi, a, b, known, *_ in segments:
        for i in range(round(lo*count/width), round(hi*count/width)):
            value = a + (b-a)*((i+.5)*width/count-lo)/(hi-lo)
            if votes[i] is not None:
                if abs(votes[i] - value) > .18:
                    return None  # more than one credible parallel target
                continue
            votes[i] = value
            with_z += known
    return votes, with_z


def support(width, segments):
    """Fit one flat continuous front. A doorway does not become a second plane."""
    data = frontage(width, segments)
    if data is None:
        return None
    votes, with_z = data
    count = len(votes)
    values = sorted(v for v in votes if v is not None)
    if len(values) < .68*count or values[-1] - values[0] > .25:
        return None
    if not any(v is not None for v in votes[:count//5]) or not any(v is not None for v in votes[-count//5:]):
        return None
    n = len(values)
    median = (values[n//2] + values[(n-1)//2]) / 2
    if abs(median) > 1.4:
        return None
    return median, n/count, values[-1]-values[0], with_z/count


def line_profile(values, width, tolerance):
    """Fit equally weighted bins and reject curved, stepped or partial fronts."""
    n = len(values)
    i = np.flatnonzero(np.isfinite(values))
    if len(i) < .80*n or i[0] >= .1*n or i[-1] < .9*n-1:
        return None
    u = ((i+.5)/n-.5)*width
    d = values[i]
    slope = np.sum((u-u.mean())*(d-d.mean())) / np.sum((u-u.mean())**2)
    center = np.median(d - slope*u)
    residual = np.abs(d - center - slope*u)
    if abs(slope) >= math.tan(math.radians(3)) or np.max(residual) > tolerance:
        return None
    return center, slope


def matched_slope(points, wall, segments):
    """PCRS foot line and independent upper-storey samples must both agree."""
    width = wall['width']
    if points is None or width < 6 or not segments:
        return None
    data = frontage(width, segments)
    if data is None:
        return None
    pcrs = line_profile(np.asarray(data[0], dtype=float), width, .09)
    if pcrs is None:
        return None
    center, slope = pcrs
    if abs(slope)*width < .14 or abs(center) + abs(slope)*width/2 > 1.40:
        return None
    # Do not let narrow, inconsistent survey fragments vanish between bins.
    for lo, hi, a, b, *_ in segments:
        if max(abs(a-center-slope*(lo-width/2)), abs(b-center-slope*(hi-width/2))) > .10:
            return None
    along, height, d = points
    v = (wall['top'] - height)/(wall['top'] - wall['base'])
    use = (along >= 0) & (along < width) & (v > .15) & (v < .65)
    n = max(10, min(160, round(width/.8)))
    columns = np.minimum((along[use]*n/width).astype(int), n-1)
    expected = width*(wall['top'] - wall['base'])*.5*(SCALE/2)**2/n
    depths = d[use]
    cells = np.full(n, np.nan)
    for i in range(n):
        readings = depths[columns == i]
        if len(readings) >= .42*expected:
            cells[i] = np.median(readings)
    mesh = line_profile(cells, width, .16)
    if mesh is None:
        return None
    delta = abs(center-mesh[0])
    drift = abs(slope-mesh[1])*width
    if slope*mesh[1] <= 0 or delta + drift/2 > .20 or drift > .15:
        return None
    quality = 242 - round(70*delta + 50*drift)
    return (round(float(center), 3), quality), round(float(slope), 6)


def depth_points(png, original, wall):
    """Reproject depth samples from the old, rounded frame into the game wall."""
    if not png:
        return None
    mm = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED)
    if mm is None or mm.dtype != np.uint16 or mm.ndim != 2:
        raise ValueError('Expected millimetre depth PNG')
    # Sample about every 17 cm. Unknown depth stays absent.
    rows, cols = np.nonzero(mm[::2, ::2])
    if len(cols) < 60:
        return None
    dx, dz = original['direction']
    x, z = original['origin']
    u, v = wall['direction']
    x0, z0 = wall['origin']
    f = wall['facing']
    # mesh_rectify projects by dot product with the old, rounded basis.
    # Invert that projection before measuring in the new unit basis.
    along = (2*cols + .5)/SCALE
    d = (mm[rows*2, cols*2].astype(float) - 32768)/1000
    a = x-x0 + (along*dx - f*d*dz)/(dx*dx + dz*dz)
    b = z-z0 + (along*dz + f*d*dx)/(dx*dx + dz*dz)
    return a*u+b*v, original['top'] - (2*rows+.5)/SCALE, f*(a*v-b*u)


def depth_offset(points, wall):
    """Check PCRS against well-observed 2023 surfaces."""
    if points is None:
        return None
    along, height, estimate = points
    width = wall['width']
    h = wall['top'] - wall['base']
    core = (along > width/12) & (along < width*11/12)
    core &= (height > wall['base'] + h/6) & (height < wall['top'] - h/6)
    samples = width*5/6 * h*4/6 * (SCALE/2)**2
    if core.sum() < max(40, .38*samples) or np.ptp(along[core]) < .65*width*5/6:
        return None
    q25, q50, q75 = np.percentile(estimate[core], [25, 50, 75])
    return float(q50) if q75-q25 < .32 else None


def mesh_only(points, wall, intervals):
    """Require the same plane across both ground floor and upper storeys."""
    if points is None:
        return None
    along, y, d = points
    width, street = wall['width'], wall['street']
    n = max(12, min(160, round(width/.6)))
    windows = [(street+.55, street+3.1), (street+3.8, wall['top']-.80)]
    levels, support = [], []
    for bottom, top in windows:
        if top - bottom < 1.6:
            return None
        inside = (along >= 0) & (along < width) & (y >= bottom) & (y < top)
        expected = width*(top-bottom)*(SCALE/2)**2
        if inside.sum() < .42*expected:
            return None
        depths = d[inside]
        center = np.median(depths)
        flat = np.abs(depths - center) <= .17
        columns = np.minimum((along[inside]*n/width).astype(int), n-1)
        votes = np.bincount(columns[flat], minlength=n)
        seen = np.bincount(columns, minlength=n)
        good = (votes > .37*expected/n) & (votes >= .68*seen)
        if good.mean() <= .60:
            return None
        support.append(good)
        levels.append(float(np.median(depths[flat & good[columns]])))
    common = np.logical_and(*support).mean()
    delta = abs(levels[0] - levels[1])
    offset = sum(levels)/2
    if common <= .60 or delta > .115 or not -.60 <= offset <= 1.15:
        return None
    # Even a partial PCRS line can veto an incompatible plane.
    if any(max(abs(offset-a), abs(offset-b)) > .24 for lo,hi,a,b,*_ in intervals):
        return None
    quality = 160 + round(14*(common-.60)/.4 + 6*(1-delta/.115))
    return round(offset, 3), quality


def reconcile(match, mesh):
    offset, fraction, spread, known = match
    if mesh is None:
        # Without a second survey do not follow a distant parallel line,
        # particularly towards the carriageway.
        if offset < -.60 or offset > .90:
            return None
        if abs(offset) > .50 and (fraction < .84 or spread > .15):
            return None
        bonus = 0
    else:
        residual = abs(mesh - offset)
        if residual > .25:
            return None
        bonus = 30 - 60*residual
    quality = 185 + 41*fraction - 96*spread - 20*abs(offset) + 10*known + bonus
    return round(float(offset), 3), max(181, min(255, round(quality)))


def conflicts(proposals):
    """A PCRS interval cannot back two different model fronts on one tile."""
    uses = defaultdict(list)
    rejected = set()
    for key, (out, confirmed, segments) in proposals.items():
        for *_, j, lo, hi in segments:
            uses[j].append((key, out[0], confirmed, lo, hi))
    for group in uses.values():
        for i, (ka, a, ca, la, ha) in enumerate(group):
            for kb, b, cb, lb, hb in group[:i]:
                if min(ha, hb) - max(la, lb) < .35:
                    continue
                if ca and cb:
                    continue
                if ca or (not cb and abs(a) + .25 < abs(b)):
                    rejected.add(kb)
                elif cb or abs(b) + .25 < abs(a):
                    rejected.add(ka)
                else:
                    rejected.update((ka, kb))
    return rejected


def original_walls(path):
    tile = pickle.loads(path.read_bytes())
    index = frames(tile)
    for key, _, wall in distinct_walls(tile):
        yield key, wall, frame(index,key,wall)


def municipal_walls(path, metadata):
    tile = json.loads(path.read_bytes())
    old = FRAMES / path.name
    prior = json.loads(old.read_bytes()) if old.exists() else {}
    models = {b['id']: b['walls'] for b in tile['models']}
    footprints = {b['key']: b for b in tile['footprints']}
    first = metadata.get(int(path.stem), (math.inf,))[0]
    for key, data in changed(tile, first, prior):
        kind, ident, slot = key
        xz, direction, width, base, top, facing, reach = data
        if kind == 'models':
            *_, covered, street = models[ident][slot]
        else:
            fp = footprints[ident]
            if fp['clearance']:
                continue
            covered, street = width*(top-base), fp['walls'][slot][5]
        wall = dict(origin=xz, direction=direction, width=width, base=base, top=top,
                    facing=facing, reach=reach, covered=covered, street=max(base,street))
        # Both photograph and candidate are in the precise frame already.
        yield key, wall, wall


def process(path, edges, terrain, stats, errors, blind_errors, dry_run, metadata=None):
    folder = CACHE if metadata is None else MUNICIPAL
    name = path.with_suffix('.pkl').name
    depth = folder / 'depth' / name
    depth_data = pickle.loads(depth.read_bytes()) if depth.exists() else {}
    records = []
    inputs = original_walls(path) if metadata is None else municipal_walls(path, metadata)
    for key, wall, current in inputs:
        stats['total'] += 1
        if wall['width'] < 3 or wall['top'] - wall['base'] < 2.5:
            continue
        if current is None:
            stats['stale'] += 1
            continue
        # PCRS measures feet, so an upper volume or gable is not a match.
        x, z = current['origin']
        dx, dz = current['direction']
        w = current['width']
        i = round((x + dx*w/2 + 5760)/2)
        j = round((z + dz*w/2 + 5760)/2)
        if not (0 <= i < terrain.shape[1] and 0 <= j < terrain.shape[0]):
            continue
        if current['base'] > terrain[j, i] + 1.8 or current['top'] < terrain[j, i] + 2:
            continue
        # A non-planar rectangular CityGML face can be split into two
        # independently grouped triangles. Keep halves only with depth data
        # and subsequently require an independent photographic confirmation.
        area = w*(current['top'] - current['base'])
        coverage = current.get('covered', math.inf)/area
        if coverage < .48 or (coverage < .55 and key not in depth_data):
            continue
        records.append((key, wall, current))
        stats['eligible_' + key[0]] += 1
    proposals, slopes = {}, {}
    batch = [w for k, old, w in records]
    matches = edges.candidates(batch)
    for i, (key, old, w) in enumerate(records):
        if i not in matches and key not in depth_data:
            continue
        intervals = matches[i]
        points = depth_points(depth_data.get(key), old, w)
        area = w['width']*(w['top'] - w['base'])
        partial = w.get('covered', math.inf) < .55*area
        sloped = matched_slope(points, w, intervals)
        if sloped is not None:
            value, slopes[key] = sloped
            proposals[key] = (value, True, intervals)
            stats['pcrs'] += 1
            continue
        fit = support(w['width'], intervals)
        if fit is None:
            if partial:
                continue
            inferred = mesh_only(points, w, intervals)
            if inferred is not None:
                proposals[key] = (inferred, False, intervals)
            continue
        stats['pcrs'] += 1
        # Blind check on the independent survey before either source can veto
        # the other. Do not mix these predictions into the retained offsets.
        predicted = mesh_only(points, w, [])
        if predicted:
            blind_errors.append(predicted[0] - fit[0])
        mesh = depth_offset(points, w)
        if partial and mesh is None:
            continue
        if mesh is not None:
            errors.append(mesh - fit[0])
        value = reconcile(fit, mesh)
        if value is not None:
            proposals[key] = (value, mesh is not None, intervals)
        elif mesh is not None:
            stats['disagree'] += 1
    rejected = conflicts(proposals)
    stats['ambiguous'] += len(rejected)
    out = {}
    for key, (value, confirmed, intervals) in proposals.items():
        if key in rejected:
            continue
        stats['kept_' + key[0]] += 1
        stats['confirmed'] += confirmed
        if value[1] <= 180:
            stats['mesh_only'] += 1
            stats['mesh_only_20cm'] += abs(value[0]) >= .20
        out[key] = value
    slopes = {key: value for key, value in slopes.items() if key in out}
    stats['slopes'] += len(slopes)
    if not dry_run and (metadata is None or out or (folder/'recess'/name).exists()):
        write_cache(folder / 'recess' / name, out)
        write_cache(folder / 'slopes' / name, slopes)
    return list(out.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tiles', nargs='+', type=int)
    parser.add_argument('--depth-tiles', action='store_true', help='Refresh tiles observed in 2023')
    parser.add_argument('--municipal',action='store_true',help='Only new frames in the municipal cache')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    start = time.monotonic()
    edges = Edges.load()
    terrain = np.load(ROOT / '.geo/terrain-shared.npy', mmap_mode='r')
    folder = MUNICIPAL if args.municipal else CACHE
    metadata = pickle.loads((folder/'metadata.pkl').read_bytes()) if args.municipal else None
    inputs = (folder/'frames').glob('*.json') if args.municipal else (WORK/'survey').glob('*.pkl')
    paths = sorted(inputs, key=lambda p: int(p.stem))
    if args.tiles:
        paths = [p for p in paths if int(p.stem) in args.tiles]
    if args.depth_tiles:
        paths = [p for p in paths if (folder / 'depth' / p.with_suffix('.pkl').name).is_file()]
    if not args.dry_run:
        (folder / 'recess').mkdir(parents=True, exist_ok=True)
        (folder / 'slopes').mkdir(parents=True, exist_ok=True)
    stats, errors, blind_errors, values = Counter(), [], [], []
    for i, path in enumerate(paths, 1):
        values.extend(process(path, edges, terrain, stats, errors, blind_errors, args.dry_run, metadata))
        if i % 200 == 0 or i == len(paths):
            print(f'{i}/{len(paths)} tiles, {len(values)} retained, {time.monotonic()-start:.1f}s', flush=True)
    print(dict(stats))
    if values:
        offsets, quality = np.asarray(values).T
        print('Setback p05/25/50/75/95', np.percentile(offsets, [5, 25, 50, 75, 95]).round(3),
              'quality', np.percentile(quality, [5, 25, 50, 75, 95]).round(),
              'absolute >=20cm', np.sum(np.abs(offsets) >= .20))
    if errors:
        print('Mesh minus PCRS before rejection, p05/25/50/75/95',
              np.percentile(errors, [5, 25, 50, 75, 95]).round(3), 'n', len(errors))
    if blind_errors:
        print('Blind mesh-only estimate absolute error against PCRS, p50/75/90/95',
              np.percentile(np.abs(blind_errors), [50, 75, 90, 95]).round(3),
              'n', len(blind_errors), 'over 25cm', np.sum(np.abs(blind_errors) > .25))


if __name__ == '__main__':
    main()
