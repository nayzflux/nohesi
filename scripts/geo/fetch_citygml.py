"""Download the CityGML 2018 city model of the communes covering the playable
area (Métropole de Lyon, Licence Ouverte 2.0), keeping only the geometry files.

The archives are stored without compression and list their .gml members first,
so the stream is cut as soon as the photographic textures begin.

Usage: python scripts/geo/fetch_citygml.py [--full] [NAME ...]
"""
import json
import struct
import sys
import time
import urllib.request
from pathlib import Path

from common import WORK, LIDAR, X0, X1, Z0, Z1, E0, N0

TARGET = LIDAR.parent / 'lyon-citygml'
INDEX = ('https://data.grandlyon.com/geoserver/metropole-de-lyon/ows?SERVICE=WFS&VERSION=2.0.0&request=GetFeature'
         '&typename=metropole-de-lyon:ima_gestion_images.imaliencitygml2018&outputFormat=application/json'
         '&SRSNAME=EPSG:2154')


def communes():
    path = WORK / 'citygml_index.json'
    if not path.exists():
        urllib.request.urlretrieve(INDEX, path)
    out = []
    for feature in json.load(open(path, encoding='utf8'))['features']:
        xs, ys = [], []

        def walk(c):
            if isinstance(c[0], (int, float)):
                xs.append(c[0])
                ys.append(c[1])
            else:
                for item in c:
                    walk(item)
        walk(feature['geometry']['coordinates'])
        x0, x1 = min(xs) - E0, max(xs) - E0
        z0, z1 = N0 - max(ys), N0 - min(ys)
        if x1 < X0 or x0 > X1 or z1 < Z0 or z0 > Z1:
            continue
        out.append((feature['properties']['libofficiel'], feature['properties']['lien_citygml']))
    return out


class Stream:
    def __init__(self, url):
        request = urllib.request.Request(url, headers={'User-Agent': 'lyon-map-pipeline'})
        self.response = urllib.request.urlopen(request, timeout=120)
        self.count = 0

    def read(self, n):
        parts = []
        while n > 0:
            chunk = self.response.read(min(n, 1 << 20))
            if not chunk:
                break
            parts.append(chunk)
            n -= len(chunk)
        data = b''.join(parts)
        self.count += len(data)
        return data

    def skip(self, n):
        while n > 0:
            chunk = self.response.read(min(n, 1 << 20))
            if not chunk:
                break
            n -= len(chunk)
            self.count += len(chunk)

    def copy(self, n, path):
        with open(path, 'wb') as f:
            while n > 0:
                chunk = self.response.read(min(n, 1 << 20))
                if not chunk:
                    raise IOError('truncated ' + str(path))
                f.write(chunk)
                n -= len(chunk)
                self.count += len(chunk)


def fetch(name, url, full):
    folder = TARGET / Path(url).stem
    marker = folder / '.done'
    if marker.exists():
        return
    folder.mkdir(parents=True, exist_ok=True)
    started = time.time()
    stream = Stream(url)
    kept, textures = [], 0
    while True:
        head = stream.read(30)
        if len(head) < 30 or head[:4] != b'PK\x03\x04':
            break
        flag, method, _, _, _, csize, usize, nlen, elen = struct.unpack('<HHHHIIIHH', head[6:30])
        filename = stream.read(nlen).decode('cp437')
        stream.skip(elen)
        if flag & 8 or method != 0:
            raise SystemExit(f'{name}: unexpected ZIP layout for {filename}')
        lower = filename.lower()
        if lower.endswith('.gml'):
            stream.copy(csize, folder / Path(filename).name)
            kept.append((Path(filename).name, csize >> 20))
        else:
            textures += 1
            # All geometry precedes the first texture folder.
            if not full and kept and textures > 3:
                break
            stream.skip(csize)
    stream.response.close()
    marker.write_text(json.dumps(kept))
    print(f'{name}: {kept}  read {stream.count >> 20} MB in {time.time() - started:.0f} s', flush=True)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    full = '--full' in sys.argv
    TARGET.mkdir(parents=True, exist_ok=True)
    for name, url in communes():
        if args and not any(a.lower() in url.lower() for a in args):
            continue
        for attempt in range(4):
            try:
                fetch(name, url, full)
                break
            except (IOError, OSError) as error:
                print(name, 'retry', error, flush=True)
                time.sleep(10)
