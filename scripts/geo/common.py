"""Shared settings for the Lyon data pipeline.

World frame used by the game: metres east (x) and south (z) of the origin near
Place Bellecour, aligned with the Lambert-93 grid. Altitudes are IGN69 metres.
"""
import base64
import os
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def _find_geo():
    if os.environ.get('LYON_GEO'):
        return Path(os.environ['LYON_GEO'])
    for folder in [ROOT, *ROOT.parents]:
        if (folder / '.geo' / 'lyon.osm.pbf').exists():
            return folder / '.geo'
    return ROOT / '.geo'


# Source downloads (OSM extract, BD TOPO, tree inventory, Python wheels).
GEO = _find_geo()
sys.path.insert(0, str(GEO / 'lib'))

# Large rasters and intermediate files live on the big drive, shared between tools.
LIDAR = Path(os.environ.get('LYON_LIDAR', 'F:/lyon-lidar'))
CITYGML = Path(os.environ.get('LYON_CITYGML', 'F:/lyon-citygml'))
WORK = Path(os.environ.get('LYON_WORK', 'F:/lyon-work'))
OUT = ROOT / 'public' / 'lyon'

ORIGIN_LON, ORIGIN_LAT = 4.83365, 45.7578
E0, N0 = 842523.353365948, 6519232.335506919

# Playable area in world metres. Multiples of the 1024 m block.
TILE = 256
BLOCK = 1024
X0, X1 = -4608, 6656
Z0, Z1 = -6144, 7168
BX = (X1 - X0) // BLOCK
BZ = (Z1 - Z0) // BLOCK

CRAIG = 'https://drive.opendata.craig.fr/public.php/webdav/altimetrie/2023_grand_lyon/'


def to_world(e, n):
    return e - E0, N0 - n


def to_l93(x, z):
    return x + E0, N0 - z


def transformer(source=4326):
    import pyproj
    return pyproj.Transformer.from_crs(source, 2154, always_xy=True)


class Raster:
    """A 1 m LiDAR raster addressed in world metres with bilinear sampling."""

    def __init__(self, name):
        import rasterio
        with rasterio.open(LIDAR / name) as src:
            self.data = src.read(1)
            self.west = src.transform.c - E0
            self.north = N0 - src.transform.f
        self.data[self.data < -1000] = np.nan
        self.h, self.w = self.data.shape

    def index(self, x, z):
        return np.asarray(x) - self.west - 0.5, np.asarray(z) - self.north - 0.5

    def sample(self, x, z):
        fx, fz = self.index(x, z)
        fx = np.clip(fx, 0, self.w - 1.001)
        fz = np.clip(fz, 0, self.h - 1.001)
        ix = fx.astype(np.int64)
        iz = fz.astype(np.int64)
        tx = fx - ix
        tz = fz - iz
        d = self.data
        a = d[iz, ix] * (1 - tx) + d[iz, ix + 1] * tx
        b = d[iz + 1, ix] * (1 - tx) + d[iz + 1, ix + 1] * tx
        return a * (1 - tz) + b * tz

    def window(self, x0, z0, x1, z1):
        c0 = int(round(x0 - self.west))
        r0 = int(round(z0 - self.north))
        return self.data[r0:r0 + int(z1 - z0), c0:c0 + int(x1 - x0)]


# ---- Compact container shipped to the game -------------------------------
# name, dtype and raw little-endian data for each array, deflated as a whole
# and wrapped in a script so it loads from file:// without fetch().
_CODES = {'uint8': 0, 'int8': 1, 'uint16': 2, 'int16': 3, 'uint32': 4, 'int32': 5, 'float32': 6}


def pack(arrays):
    parts = [struct.pack('<I', len(arrays))]
    for name, value in arrays.items():
        if isinstance(value, str):
            value = np.frombuffer(value.encode('utf8'), dtype=np.uint8)
        value = np.ascontiguousarray(value)
        code = _CODES[str(value.dtype)]
        raw = value.tobytes()
        label = name.encode('utf8')
        parts.append(struct.pack('<B', len(label)) + label + struct.pack('<BI', code, value.size))
        offset = sum(len(p) for p in parts)
        parts.append(b'\0' * (-offset % 4))
        parts.append(raw)
    return zlib.compress(b''.join(parts), 9)


def write_chunk(name, arrays):
    OUT.mkdir(parents=True, exist_ok=True)
    blob = pack(arrays)
    text = '__lyon("' + name + '","' + base64.b64encode(blob).decode('ascii') + '")\n'
    (OUT / (name + '.js')).write_text(text, encoding='ascii')
    return len(text)
