"""Cache nearby textured CityGML walls for the offline atlas compiler."""
import json
import re
import struct
import sys
from pathlib import Path

from common import GEO
from fetch_citygml import Stream
from pyproj import Transformer

# Same local projection as lyon_sources.local and lyon_models.objects.
project = Transformer.from_crs(3946, 4326, always_xy=True)
areas = {
    '1ER': [(140, -1140, 170)],
    '2EME': [(-160, -96, 235), (-1239, 2627, 180), (-680, 1756, 115)],
    '3EME': [(1357, -391, 210), (644, 238, 170), (1559, 689, 160)],
    '4EME': [(-325, -2260, 195)],
    '5EME': [(-514, -174, 215), (-1017, 301, 210), (-921, -542, 170)],
}
folder = GEO / 'facades'
url = 'https://download.data.grandlyon.com/files/grandlyon/imagerie/2018/maquette/'


def walls(gml, zones):
    textures = {}
    for block in gml.split(b'<app:ParameterizedTexture>')[1:]:
        block = block.partition(b'</app:ParameterizedTexture>')[0]
        path = re.search(rb'<app:imageURI>(.*?)</app:imageURI>', block)[1]
        image = Path(path.decode()).name
        for ring, uv in re.findall(rb'<app:textureCoordinates ring="#([^"]+)">([^<]+)', block):
            textures[ring] = (image, uv)

    result = {}
    for ring, positions in re.findall(rb'<gml:LinearRing gml:id="([^"]+)">\s*<gml:posList[^>]*>([^<]+)', gml):
        if ring not in textures:
            continue
        coords = list(map(float, positions.split()))
        if max(coords[2::3]) - min(coords[2::3]) < 3:
            continue
        lon, lat = project.transform(coords[0], coords[1])
        x = (lon - 4.83365) * 77800
        z = (45.7578 - lat) * 111140
        if not any((x - a)**2 + (z - b)**2 < radius**2 for a, b, radius in zones):
            continue
        image, uv = textures[ring]
        uv = list(map(float, uv.split()))
        if len(uv) * 3 != len(coords) * 2:
            continue
        vertices = []
        for i in range(len(uv) // 2 - 1):
            east, north, y = coords[3*i:3*i+3]
            lon, lat = project.transform(east, north)
            vertices.append([round((lon - 4.83365) * 778000), round(y * 10),
                             round((45.7578 - lat) * 1111400), *uv[2*i:2*i+2]])
        result.setdefault(image, []).append(vertices)
    return result


def fetch(area):
    index = folder / (area + '.json')
    stream = Stream(url + 'LYON_' + area + '_2018.zip')
    pending = set()
    with stream.response:
        while True:
            header = stream.read(30)
            if header[:4] != b'PK\x03\x04':
                break
            flag, method, _, _, _, size, _, n, m = struct.unpack('<HHHHIIIHH', header[6:])
            name = Path(stream.read(n).decode('cp437')).name
            stream.skip(m)
            if flag & 8 or method != 0:
                raise ValueError('Expected stored entries with a known size')
            if name.endswith('_BATI_2018.gml'):
                data = walls(stream.read(size), areas[area])
                index.write_text(json.dumps(data), encoding='utf8')
                pending = set(data)
                print(area, len(data), 'sources', flush=True)
            elif name in pending:
                stream.copy(size, folder / name)
                pending.remove(name)
                if not pending:
                    break
            elif name.endswith('.jpg') and '_TIN_' in name:
                break
            else:
                stream.skip(size)
        print(area, 'missing', len(pending), 'read', stream.count >> 20, 'MiB', flush=True)


if __name__ == '__main__':
    folder.mkdir(parents=True, exist_ok=True)
    for district in sys.argv[1:] or areas:
        fetch(district)
