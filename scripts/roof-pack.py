"""Pack the offline roof observations as independently streamable map tiles.

No photographs, point clouds or sampled height maps go into this module.
Use --ready only for local previews while the survey is still running.
"""
import argparse
import base64
from collections import Counter
import gzip
import json
import pickle
from pathlib import Path
import struct
import zlib

from roof_source import WORK, source, block
from roof_municipal import additions


def varuint(n):
    while n >= 128:
        yield (n & 127) | 128
        n >>= 7
    yield n


def ordered(ids):
    yield from varuint(len(ids))
    last = 0
    for i in sorted(ids):
        yield from varuint(i - last)
        last = i


def pack(key, models, shells, wings, offsets, multiple, extra, skipped, base, municipal, fallback):
    # Local dm coordinates allow overhangs and buildings crossing tile edges.
    col = round(key/1000)
    row = key - col*1000
    if extra.keys() & models.keys():
        raise ValueError(f'Overlapping municipal model IDs on {key}')
    data = bytearray(struct.pack('<HH', len(models)+len(extra), len(shells)))

    def features(details, model, stats):
        out = bytearray([len(details)])
        for _, triangle, x, z, w, d, h, angle, kind in details:
            if model:
                out.extend(varuint(triangle))
            code = (kind << 6) | min(63, round(h*20))
            out.extend(struct.pack('<hhBBBB', round(x*10) - col*2400, round(z*10) - row*2400,
                                   round(w*10), round(d*10), code, angle))
            stats[('stacks', 'units', 'lights')[kind]] += 1
        return out

    for i, (signature, common, spans, ridges, details) in sorted((models | extra).items()):
        stats = municipal if i in extra else base
        stats['models'] += 1
        record = bytearray(varuint(len(spans)))
        for colour, style, angle, slope, triangles in spans:
            record.extend(struct.pack('<HBBB', colour, style, angle, slope))
            record.extend(ordered(triangles))
            stats['pans'] += 1
            stats['triangles'] += len(triangles)
        record.extend(ordered([edge for length, edge in ridges]))
        stats['ridges'] += len(ridges)
        record.extend(features(details, True, stats))
        # A separate length lets distant LODs skip all the expensive detail.
        data.extend(struct.pack('<HIHB', i, signature, *common))
        data.extend(len(record).to_bytes(3, 'little'))
        data.extend(record)
    for handle, (common, angle, form, details) in sorted(shells.items()):
        # A tile can fall back to its original OSM buildings during streaming.
        # Keep their colours, profiles and details, but never count both.
        stats = fallback if handle in skipped else base
        stats['footprints'] += 1
        kind, rise = form[:2] if form else (255, 0)
        if handle in wings:
            if form or details:
                raise ValueError(f'Stale wing survey on {key}/{handle}')
            kind = 254
        if handle in offsets:
            if form or details:
                raise ValueError(f'Stale offset survey on {key}/{handle}')
            angle, fraction, left, right, _ = offsets[handle]
            kind = 253
            rise = max(left,right)*.1
            if not (common[1]&3):
                colour,style = common
                common = colour, style | (2 if style>=8 and (colour>>11)<17 else 3)
        if handle in multiple:
            if kind!=255 or details:
                raise ValueError(f'Overlapping roof surveys on {key}/{handle}')
            kind = 252
        size = len(multiple[handle]) if kind==252 else round(rise*10)
        data.extend(handle.to_bytes(3, 'little'))
        data.extend(struct.pack('<HBBBB', *common, angle, kind, size))
        data.extend(features(details, False, stats))
        if kind == 252:
            data.extend(multiple[handle])
            stats['multiple'] += 1
        elif kind == 253:
            data.extend((fraction, left, right))
            stats['offsets'] += 1
        elif kind == 254:
            normal, distance, parts, _ = wings[handle]
            data.extend(struct.pack('<Bh', normal, distance))
            for part in parts:
                data.extend(struct.pack('<HBBBBB', *part))
            stats['wings'] += 1
        else:
            stats['unknown' if kind == 255 else 'sloped' if kind else 'flat'] += 1
    return base64.b64encode(zlib.compress(data, 9)).decode('ascii')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ready', action='store_true')
    args = parser.parse_args()
    stats, added, fallback = Counter(), Counter(), Counter()
    tiles = {}
    observations = WORK/'multiple.pkl.gz'
    profiles = {} if args.ready and not observations.exists() else pickle.loads(gzip.decompress(observations.read_bytes()))
    volumes = source('volumes')
    originals, outlines, municipal = source('models'), source('tiles'), source('municipal')
    if municipal.keys()-outlines.keys():
        raise ValueError('Municipal tiles outside map')
    for key in sorted(outlines):
        target = WORK / 'blocks' / f'{key}.pkl.gz'
        if args.ready and not target.exists():
            continue
        models, shells = pickle.loads(gzip.decompress(target.read_bytes()))
        extra, skipped = {}, set()
        if key in municipal:
            extra, skipped = additions(key,municipal,outlines,originals,args.ready)
        if models or shells or extra:
            path = WORK / 'wings' / target.name
            if not shells or args.ready and not path.exists():
                wings, offsets = {}, {}
            else:
                if path.stat().st_mtime < target.stat().st_mtime:
                    raise ValueError('Run scripts/roof-wings.py again')
                wings, offsets = pickle.loads(gzip.decompress(path.read_bytes()))
            existing = block(volumes,key)
            multiple = {i:m for i,m in profiles.get(key,{}).items() if str(i) not in existing}
            tiles[key] = pack(key, models, shells, wings, offsets, multiple, extra, skipped,
                              stats, added, fallback)
    if not tiles:
        raise ValueError('Run scripts/roof-survey.py first')
    js = 'export default ' + json.dumps(tiles, separators=(',', ':')) + '\n'
    target = Path('src/map/roof.js')
    tmp = target.with_suffix('.partial')
    tmp.write_bytes(js.encode('ascii'))
    tmp.replace(target)
    print('Active roofs', stats+added)
    print('Of which municipal', added)
    print('OSM fallback only, excluded from active roof totals', fallback)
    print(f'{len(tiles)} tiles with observations, {len(js):,} bytes')


if __name__ == '__main__':
    main()
