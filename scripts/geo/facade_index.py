"""Index the textured walls and roofs of the Métropole CityGML (LoD2, 2018).

For each district: every wall or roof ring in the game frame (metres east and
south of Bellecour, IGN69 altitude) with its texture coordinates and sheet.
The result is cached for facade_survey.py.

Usage: python scripts/geo/facade_index.py [1ER 2EME ...]
"""
import pickle
import re
import sys
from pathlib import Path

import numpy as np

from facade_common import CITYGML, WORK, DISTRICTS, local, city_part

RING = re.compile(rb'<gml:LinearRing gml:id="([^"]+)">\s*<gml:posList[^>]*>([^<]+)')
SURFACE = re.compile(rb'<bldg:(Wall|Roof)Surface\b(.*?)</bldg:(?:Wall|Roof)Surface>', re.S)
ATTRIBUTE = re.compile(rb'<gen:stringAttribute name="(APPDATMIN|NIVAPP|NBCOMIN|ADRESSE)">\s*<gen:value>([^<]*)')


def index(area):
    name = city_part(area)
    district = name + '_2018'
    gml = (CITYGML / district / (name + '_BATI_2018.gml')).read_bytes()
    head, _, body = gml.partition(b'<core:cityObjectMember>')
    textures = {}
    for block in head.split(b'<app:ParameterizedTexture>')[1:]:
        image = Path(re.search(rb'<app:imageURI>(.*?)</app:imageURI>', block)[1].decode()).name
        for ring, uv in re.findall(rb'<app:textureCoordinates ring="#([^"]+)">([^<]+)', block):
            textures[ring] = (image, uv)
    buildings, kinds, owners, sheets, rings, uvs = [], [], [], [], [], []
    for block in body.split(b'<bldg:Building gml:id="')[1:]:
        name = block[:block.index(b'"')].decode()
        facts = {k.decode(): v.decode('utf8', 'replace') for k, v in ATTRIBUTE.findall(block)}
        buildings.append((name, facts))
        for kind, surface in SURFACE.findall(block):
            # Interior rings are rare (376 in the 1st district) and ignored.
            for ring, positions in RING.findall(surface.partition(b'<gml:interior>')[0]):
                if ring not in textures:
                    continue
                image, uv = textures[ring]
                xyz = np.array(positions.split(), dtype=np.float64).reshape(-1, 3)
                uv = np.array(uv.split(), dtype=np.float64).reshape(-1, 2)
                if len(uv) != len(xyz) or len(xyz) < 4:
                    continue
                kinds.append(kind == b'Roof')
                owners.append(len(buildings) - 1)
                sheets.append(image)
                rings.append(xyz[:-1])
                uvs.append(uv[:-1])
    flat = np.concatenate(rings)
    x, z = local(flat[:, 0], flat[:, 1])
    flat = np.stack([x, flat[:, 2], z], axis=1)
    cuts = np.cumsum([len(r) for r in rings])[:-1]
    data = {
        'district': district, 'buildings': buildings, 'roof': np.array(kinds), 'owner': np.array(owners),
        'sheet': sheets, 'rings': np.split(flat, cuts), 'uv': uvs,
    }
    (WORK / 'index').mkdir(parents=True, exist_ok=True)
    (WORK / 'index' / (area + '.pkl')).write_bytes(pickle.dumps(data, protocol=5))
    print(area, len(buildings), 'buildings', int((~data['roof']).sum()), 'walls', int(data['roof'].sum()), 'roofs', flush=True)


if __name__ == '__main__':
    for district in sys.argv[1:] or DISTRICTS:
        index(district)
