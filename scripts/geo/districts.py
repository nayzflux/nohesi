"""Administrative boundaries for offline façade statistics, never game assets.

Source: IGN BD TOPO 3.5, D069, 2026-09-15, ADMINISTRATIF/COMMUNE and
ARRONDISSEMENT_MUNICIPAL (Licence Ouverte 2.0). Run python -B scripts/geo/districts.py
to regenerate districts.json.gz from the local .geo/BDTOPO.7z with 7-Zip and pyshp.
The extract retains full EPSG:2154 polygons for communes intersecting the map.
"""
import gzip
import json
from functools import cache
from pathlib import Path

from common import GEO
from pyproj import Transformer
import shapely as geo
from shapely.geometry import mapping, shape

DATA = Path(__file__).with_name('districts.json.gz')
CITY = '69123'
LYON = tuple(f'6938{i}' for i in range(1, 10))
# scripts/lyon_sources.py and src/terrain.js use a 240 m tile grid and
# longitude/latitude axes. The older common.py grid is aligned to Lambert.
PLAY = geo.box(-5760, -5760, 7200, 7680)
WGS = Transformer.from_crs(2154, 4326, always_xy=True)


@cache
def _records():
    return json.loads(gzip.decompress(DATA.read_bytes()))


def name(code):
    """Official IGN name. Pass the INSEE code as a string to preserve leading zeroes."""
    return _records()[code][0]


def _local(points):
    lon, lat = WGS.transform(*points.T)
    points[:, 0] = (lon - 4.83365) * 77800
    points[:, 1] = (45.7578 - lat) * 111140
    return points


def _world(record):
    return geo.transform(shape(record[1]), _local)


@cache
def _areas(clip):
    result = {}
    for code, record in _records().items():
        area = _world(record)
        result[code] = area.intersection(PLAY) if clip else area
    return result


def districts(arrondissements=True, *, clip=True) -> dict[str, geo.Geometry]:
    """Disjoint areas in game (x,z) metres. False returns Lyon as 69123.

    By default only playable portions count. Use clip=False for full polygons
    of the same administrative units. For points exactly on a shared edge,
    assign the first covering polygon in returned order (ascending INSEE).
    """
    skip = (CITY,) if arrondissements else LYON
    return {code: area for code, area in _areas(clip).items() if code not in skip}


def _extract():
    import shutil
    import subprocess
    import tempfile
    import shapefile

    archive = GEO / 'BDTOPO.7z'
    seven_zip = shutil.which('7z') or shutil.which('7zz') or 'C:/Program Files/7-Zip/7z.exe'
    layers = {'COMMUNE': 'INSEE_COM', 'ARRONDISSEMENT_MUNICIPAL': 'INSEE_ARM'}
    records = {}
    left, top, right, bottom = PLAY.bounds
    bbox = WGS.transform_bounds(4.83365+left/77800, 45.7578-bottom/111140,
                                4.83365+right/77800, 45.7578-top/111140,
                                direction='INVERSE')
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run([seven_zip, 'e', '-o'+folder, str(archive), '-r',
                        *(f'{layer}.{ext}' for layer in layers
                          for ext in ('prj', 'dbf', 'shp', 'shx'))], check=True)
        for layer, key in layers.items():
            path = Path(folder) / layer
            if 'Lambert_93' not in path.with_suffix('.prj').read_text():
                raise ValueError(f'Expected Lambert-93 for {layer}')
            with shapefile.Reader(str(path.with_suffix('.shp'))) as reader:
                for item in reader.iterShapeRecords(bbox=bbox):
                    code = item.record[key]
                    geom = shape(item.shape)
                    entry = [item.record.NOM, mapping(geom)]
                    if _world(entry).intersection(PLAY).area <= 0:
                        continue
                    if code in records or not geom.is_valid:
                        raise ValueError(f'Ambiguous or invalid IGN polygon {code}')
                    records[code] = entry
    areas = {key: _world(record) for key, record in records.items()}
    if not geo.union_all([areas[c] for c in LYON]).equals(areas.pop(CITY)):
        raise ValueError('Lyon arrondissements do not reproduce the city perimeter')
    coverage = geo.union_all(list(areas.values()))
    if not coverage.covers(PLAY) or abs(coverage.area - sum(g.area for g in areas.values())) > .001:
        raise ValueError('Missing or overlapping administrative boundaries')
    raw = json.dumps(records, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    DATA.write_bytes(gzip.compress(raw.encode(), mtime=0))


if __name__ == '__main__':
    _extract()
