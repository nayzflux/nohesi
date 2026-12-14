"""Local data for the roof survey. All projections use the game's metre frame."""
import base64
from functools import lru_cache
import json
import os
from pathlib import Path
import zlib

from ortho import Survey, cv, forward, np, Transformer

WORK = Path(os.environ.get('LYON_ROOF', 'F:/lyon-work/roof'))
RAW = Path(os.environ.get('LYON_LIDAR', 'F:/lyon-lidar')) / 'global_2023'
LAMBERT = Transformer.from_crs(4326, 2154, always_xy=True)
cv.setNumThreads(1)


def source(name):
    js = Path('src/map', name + '.js').read_text('utf8')
    return {int(k): v for k, v in json.loads(js[js.index('{'):js.rindex('}') + 1]).items()}


def block(js, key):
    return json.loads(zlib.decompress(base64.b64decode(js[key]))) if key in js else []


def footprint_key(rings):
    # Same stable identity as footprintKey in facades.js.
    h = 2166136261
    for v in rings[0]:
        h = (h ^ (v & 65535)) * 16777619 & 0xffffffff
    return (h >> 4) & 0xffffff


def metres(points, transform):
    x, z = np.asarray(points, np.float64).T
    e, n = transform.transform(4.83365 + x / 77800, 45.7578 - z / 111140)
    return np.column_stack([e, -n])


@lru_cache(maxsize=1)
def survey():
    return Survey(False)


@lru_cache(maxsize=18)
def strip(row):
    return survey().read(row)


@lru_cache(maxsize=192)
def photograph(row, col):
    s = survey()
    if not (s.left <= col <= s.right and row in s.rows):
        return None
    a = int(s.offset[row, col]) - s.region(row)[0]
    b = a + int(s.length[row, col])
    buf = s.table + strip(row)[a + 2:b]
    image = cv.imdecode(np.frombuffer(buf, np.uint8), cv.IMREAD_COLOR)
    if image is None or image.shape != (512, 512, 3):
        raise ValueError(f'Bad JPEG {row}, {col}')
    return image


@lru_cache(maxsize=48)
def heights(row, col):
    name = f'{col * 5}-{(-row) * 5}'
    path = WORK / 'heights' / (name + '.npy')
    if path.exists():
        return np.load(path, mmap_mode='r')
    if (RAW / (name + '.laz')).exists():
        raise FileNotFoundError(2, 'Run scripts/roof-lidar.py before sampling this grid', str(path))
    return None


class Patch:
    """Regular pixel centres in local x,z. Interpolate only the orthophoto.

    With a single Lambert transform per block, a small roof window has the
    same local coordinates in the two rasters and the packed building mesh.
    """
    def __init__(self, xz, step, pad=.5):
        self.step = step
        self.start = np.floor((xz.min(0) - pad) / step) * step
        self.w, self.h = np.ceil((xz.max(0) + pad - self.start) / step).astype(int)
        self.h = int(self.h)
        self.w = int(self.w)
        self.shape = self.h, self.w
        self.x, self.z = self.start

    def pixel(self, points):
        return np.rint((points - self.start) / self.step).astype('i')

    def finer(self):
        tile = object.__new__(Patch)
        tile.step = self.step / 2
        tile.x, tile.z, tile.start = self.x, self.z, self.start
        tile.h, tile.w = self.h * 2, self.w * 2
        tile.shape = tile.h, tile.w
        return tile

    def region(self, rings):
        mask = np.zeros(self.shape, np.uint8)
        cv.fillPoly(mask, [self.pixel(p) for p in rings], 255)
        return mask

    def get(self, lidar=False):
        if lidar:
            sample, size, scale = heights, 2000, 4
            origin, transform = (0, 0), LAMBERT
            blank = np.zeros(self.shape, '<u2')
        else:
            sample, size, scale = photograph, 512, 10
            origin, transform = (survey().e, -survey().n), forward
            blank = np.zeros((*self.shape, 3), np.uint8)
        # Affine over a single block. Compute the transform at three
        # separate points to avoid losing subpixel precision in CC46.
        xy = np.array([[0, 0], [self.w, 0], [0, self.h]], 'd')
        uv = (metres(self.start + xy * self.step, transform) - origin) * scale - .5
        corners = np.vstack([uv, uv[1] + uv[2] - uv[0]])
        x0, y0 = np.floor(corners.min(0) - 1).astype(int)
        x1, y1 = np.ceil(corners.max(0) + 2).astype(int)
        img = np.zeros((y1-y0, x1-x0, *blank.shape[2:]), blank.dtype)
        for row in range(y0 // size, (y1 - 1) // size + 1):
            for col in range(x0 // size, (x1 - 1) // size + 1):
                part = sample(row, col)
                if part is None:
                    continue
                x, y = col * size, row * size
                l, t, r, b = max(x0, x), max(y0, y), min(x1, x + size), min(y1, y + size)
                img[t-y0:b-y0, l-x0:r-x0] = part[t-y:b-y, l-x:r-x]
        mat = cv.getAffineTransform(xy.astype('f'), (uv - (x0, y0)).astype('f'))
        mode = cv.INTER_NEAREST if lidar else cv.INTER_LINEAR
        cv.warpAffine(img, mat, (self.w, self.h), dst=blank, flags=cv.WARP_INVERSE_MAP | mode)
        return blank
