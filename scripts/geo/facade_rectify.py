"""Rectify the photograph of a game wall from the CityGML texture sheets.

A game wall is a vertical rectangle: origin, unit direction, width and height.
Every CityGML wall ring lying in (nearly) the same plane and facing the same
way is warped onto it through the projective map fitted to its own texture
coordinates. The result is an RGB raster plus a coverage mask.
"""
import pickle
from collections import OrderedDict, defaultdict

import cv2
import numpy as np

from facade_common import CITYGML, WORK, DISTRICTS

CELL = 24
SCALE = 8


class City:
    """Wall and roof rings of the nine districts, indexed on a 24 m grid."""

    def __init__(self, districts=DISTRICTS):
        self.rings, self.uv, self.sheet, self.owner, self.roof = [], [], [], [], []
        self.buildings = []
        for area in districts:
            data = pickle.loads((WORK / 'index' / (area + '.pkl')).read_bytes())
            start = len(self.buildings)
            folder = CITYGML / 'appearance' / data['district']
            self.buildings += [(name, facts, folder) for name, facts in data['buildings']]
            self.rings += data['rings']
            self.uv += data['uv']
            self.sheet += [folder / s for s in data['sheet']]
            self.owner += (data['owner'] + start).tolist()
            self.roof += data['roof'].tolist()
        n = len(self.rings)
        self.normal = np.zeros((n, 3))
        self.centre = np.zeros((n, 3))
        self.low = np.zeros((n, 3))
        self.high = np.zeros((n, 3))
        for i, ring in enumerate(self.rings):
            nxt = np.roll(ring, -1, axis=0)
            # Newell's method: rings run anticlockwise seen from outside.
            normal = np.array([
                ((ring[:, 1] - nxt[:, 1]) * (ring[:, 2] + nxt[:, 2])).sum(),
                ((ring[:, 2] - nxt[:, 2]) * (ring[:, 0] + nxt[:, 0])).sum(),
                ((ring[:, 0] - nxt[:, 0]) * (ring[:, 1] + nxt[:, 1])).sum()])
            self.normal[i] = normal / (np.linalg.norm(normal) or 1)
            self.centre[i] = ring.mean(axis=0)
            self.low[i] = ring.min(axis=0)
            self.high[i] = ring.max(axis=0)
        self.roof = np.array(self.roof)
        self.owner = np.array(self.owner)
        self.grid = defaultdict(list)
        for i in np.flatnonzero(~self.roof):
            a = np.floor(self.low[i, [0, 2]] / CELL).astype(int)
            b = np.floor(self.high[i, [0, 2]] / CELL).astype(int)
            for u in range(a[0], b[0] + 1):
                for v in range(a[1], b[1] + 1):
                    self.grid[u, v].append(i)
        self.grid = {k: np.array(v) for k, v in self.grid.items()}
        self.cache = OrderedDict()

    def image(self, path):
        if path in self.cache:
            self.cache.move_to_end(path)
            return self.cache[path]
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        self.cache[path] = image
        if len(self.cache) > 48:
            self.cache.popitem(last=False)
        return image

    def candidates(self, x0, z0, x1, z1):
        a = np.floor(np.array([min(x0, x1) - 3, min(z0, z1) - 3]) / CELL).astype(int)
        b = np.floor(np.array([max(x0, x1) + 3, max(z0, z1) + 3]) / CELL).astype(int)
        found = [self.grid[u, v] for u in range(a[0], b[0] + 1) for v in range(a[1], b[1] + 1) if (u, v) in self.grid]
        return np.unique(np.concatenate(found)) if found else np.zeros(0, dtype=int)


def rectify(city, origin, direction, width, base, top, facing=0, reach=0.9, scale=SCALE):
    """origin: (x, z) of the left end. direction: unit (dx, dz) towards the right end.
    facing: +1 when the wall looks towards (-dz, dx), -1 the other way, 0 unknown."""
    dx, dz = direction
    x0, z0 = origin
    height = top - base
    w, h = max(1, int(round(width * scale))), max(1, int(round(height * scale)))
    image = np.zeros((h, w, 3), np.uint8)
    mask = np.zeros((h, w), np.uint8)
    ids = city.candidates(x0, z0, x0 + dx * width, z0 + dz * width)
    if not len(ids):
        return image, mask, []
    normal = city.normal[ids]
    across = normal[:, 0] * -dz + normal[:, 2] * dx
    centre = city.centre[ids]
    depth = (centre[:, 0] - x0) * -dz + (centre[:, 2] - z0) * dx
    keep = (np.abs(across) > 0.97) & (np.abs(depth) < reach) & (np.abs(normal[:, 1]) < 0.3)
    if facing:
        keep &= across * facing > 0
    keep &= (city.high[ids, 1] > base + 0.5) & (city.low[ids, 1] < top - 0.5)
    used = []
    order = np.argsort(np.abs(depth[keep]))
    for i in ids[keep][order]:
        ring = city.rings[i]
        s = (ring[:, 0] - x0) * dx + (ring[:, 2] - z0) * dz
        t = ring[:, 1] - base
        if s.max() < 0.3 or s.min() > width - 0.3 or s.max() - s.min() < 0.3:
            continue
        source = city.image(city.sheet[i])
        if source is None:
            continue
        sh, sw = source.shape[:2]
        uv = city.uv[i]
        pixels = np.stack([uv[:, 0] * sw, (1 - uv[:, 1]) * sh], axis=1)
        target = np.stack([s * scale, (height - t) * scale], axis=1)
        matrix = projection(target, pixels)
        if matrix is None:
            continue
        patch = cv2.warpPerspective(source, matrix, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
        cover = np.zeros((h, w), np.uint8)
        cv2.fillPoly(cover, [np.round(target).astype(np.int32)], 255)
        cover[mask > 0] = 0
        if not cover.any():
            continue
        image[cover > 0] = patch[cover > 0]
        mask |= cover
        used.append(int(i))
    return image, mask, used


def projection(target, pixels):
    """Map from raster pixels to sheet pixels: projective when the ring allows it."""
    a = np.concatenate([target, np.ones((len(target), 1))], axis=1)
    affine, residual, rank, _ = np.linalg.lstsq(a, pixels, rcond=None)
    if rank < 3:
        return None
    matrix = np.eye(3)
    matrix[:2] = affine.T
    if len(target) >= 5:
        error = np.abs(a @ affine - pixels).max()
        if error > 1.5:
            found, _ = cv2.findHomography(target, pixels, 0)
            if found is not None:
                projected = cv2.perspectiveTransform(target[None].astype(np.float64), found)[0]
                if np.abs(projected - pixels).max() < error * 0.6:
                    matrix = found
    return matrix
