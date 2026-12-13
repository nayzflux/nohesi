"""Extract the Lyon window of the CRAIG LiDAR 2023 terrain (MNT) and surface
(MNS) models at 1 m, reading only the needed blocks of the remote COG files.

Usage: python scripts/geo/fetch_dem.py [MNT|MNS ...]
"""
import os
import sys
import time

from common import CRAIG, LIDAR, X0, X1, Z0, Z1, to_l93

os.environ.setdefault('GDAL_HTTP_USERPWD', 'opendata:')
os.environ.setdefault('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR')
os.environ.setdefault('CPL_VSIL_CURL_ALLOWED_EXTENSIONS', '.tif')
os.environ.setdefault('GDAL_HTTP_MAX_RETRY', '8')
os.environ.setdefault('GDAL_HTTP_RETRY_DELAY', '3')
os.environ.setdefault('GDAL_HTTP_MULTIRANGE', 'YES')
os.environ.setdefault('GDAL_HTTP_MERGE_CONSECUTIVE_RANGES', 'YES')
os.environ.setdefault('VSI_CACHE', 'TRUE')
os.environ.setdefault('GDAL_CACHEMAX', '1024')

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.windows import from_bounds

MARGIN = 256
RES = 1.0
STRIP = 1024


def fetch(kind):
    target = LIDAR / f'{kind.lower()}_1m.tif'
    if target.exists():
        print(target, 'already present')
        return
    west, north = to_l93(X0 - MARGIN, Z0 - MARGIN)
    east, south = to_l93(X1 + MARGIN, Z1 + MARGIN)
    width = int((east - west) / RES)
    height = int((north - south) / RES)
    url = f'/vsicurl/{CRAIG}Grand_Lyon_2023_{kind}_50cm_L93.cog.tif'
    partial = target.with_suffix('.part.tif')
    profile = dict(
        driver='GTiff', width=width, height=height, count=1, dtype='float32', crs='EPSG:2154',
        transform=from_origin(west, north, RES, RES), nodata=-9999, tiled=True,
        blockxsize=512, blockysize=512, compress='zstd', predictor=3, zstd_level=9, BIGTIFF='IF_SAFER'
    )
    started = time.time()
    with rasterio.open(url) as src, rasterio.open(partial, 'w', **profile) as dst:
        for row in range(0, height, STRIP):
            rows = min(STRIP, height - row)
            top = north - row * RES
            window = from_bounds(west, top - rows * RES, east, top, src.transform)
            for attempt in range(6):
                try:
                    data = src.read(1, window=window, out_shape=(rows, width), resampling=Resampling.average,
                                    boundless=True, fill_value=-9999)
                    break
                except Exception as error:  # network hiccup: wait and retry the strip
                    print('retry', row, error, flush=True)
                    time.sleep(5 + attempt * 10)
            else:
                raise SystemExit(f'failed strip {row}')
            dst.write(data.astype(np.float32), 1, window=rasterio.windows.Window(0, row, width, rows))
            done = (row + rows) / height
            print(f'{kind} {done:6.1%}  {time.time() - started:6.0f} s', flush=True)
    partial.replace(target)
    print('wrote', target, target.stat().st_size >> 20, 'MB')


if __name__ == '__main__':
    LIDAR.mkdir(parents=True, exist_ok=True)
    readme = LIDAR / 'README.txt'
    if not readme.exists():
        readme.write_text(
            'Extraits a 1 m du MNT et du MNS LiDAR 2023 du Grand Lyon (CRAIG, Metropole de Lyon,\n'
            'Licence Ouverte 2.0), limites a la zone de jeu de Rhone Rush.\n'
            'Source: https://drive.opendata.craig.fr/s/opendata?path=/altimetrie/2023_grand_lyon\n'
            'Genere par scripts/geo/fetch_dem.py du projet nohesi. Lambert-93, altitudes IGN69.\n',
            encoding='utf8')
    for kind in sys.argv[1:] or ['MNT', 'MNS']:
        fetch(kind)
