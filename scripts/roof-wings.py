"""Second pass over complex roofs not explained by a single roof family."""
import argparse
from collections import Counter
import gzip
import pickle
import time

from roof_source import WORK, block, footprint_key, source
from roof_wings import offset_ridge, wings


def scan(tiles,key,path):
    _, shells = pickle.loads(gzip.decompress(path.read_bytes()))
    pairs, offsets = {}, {}
    if not shells:
        return pairs, offsets
    for h, _, _, rings, landmark, *extra in block(tiles,key)[3]:
        if landmark or (extra and extra[0]):
            continue
        handle = footprint_key(rings)
        if handle not in shells or shells[handle][2] is not None:
            continue
        fit = wings(rings,shells[handle][1],h/10)
        if fit:
            pairs[handle] = fit
        else:
            profile = offset_ridge(rings,h/10)
            if profile:
                offsets[handle] = profile
    return pairs, offsets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--watch', type=int, default=0,
                        help='Wait up to this many minutes for remaining roof-survey.py jobs')
    parser.add_argument('--redo', action='store_true')
    args = parser.parse_args()
    tiles = source('tiles')
    pending = set(tiles)
    out = WORK / 'wings'
    out.mkdir(exist_ok=True, parents=True)
    stats = Counter()
    start = time.monotonic()
    while pending:
        for path in (WORK / 'blocks').glob('*.pkl.gz'):
            key = int(path.name.split('.')[0])
            if key not in pending:
                continue
            pending.remove(key)
            target = out / path.name
            if not args.redo and target.exists() and target.stat().st_mtime >= path.stat().st_mtime:
                stats['reused'] += 1
                continue
            data = scan(tiles,key,path)
            tmp = target.with_suffix('.partial')
            tmp.write_bytes(gzip.compress(pickle.dumps(data, protocol=5)))
            tmp.replace(target)
            stats.update(tiles=1, wings=len(data[0]), offsets=len(data[1]))
            if stats['tiles'] % 160 == 0:
                print(stats, round(time.monotonic()-start,1), 's', flush=True)
        if not pending or time.monotonic()-start >= args.watch*60:
            break
        time.sleep(45)
    print(stats,len(pending),'pending',round(time.monotonic()-start,1),'s')


if __name__ == '__main__':
    main()
