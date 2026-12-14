"""Cache complete leaf sets for an offline geometric survey. No game assets.

Use --bounds X0 Z0 X1 Z1 (game metres, repeatable) and --levels BASE TOP.
Without --fetch, only report the coverage already available on disk.
Use --fetch --index-only to measure the amount missing without reading leaves.
"""
import argparse
import shutil
from mesh_tiles import MeshCity, BudgetExhausted


def rectangle(city, bounds, levels, fetch, index_only=False, reserve_gb=10):
    x, z, right, bottom = bounds
    if not right > x or not bottom > z or not levels[1] > levels[0]:
        raise ValueError('Expected ordered horizontal and vertical bounds')
    unknown = None if fetch else []
    needed = set(city.candidates((x, (z+bottom)/2), (1., 0.), right-x, *levels,
                                 0, (bottom-z)/2, holes=unknown))
    if index_only:
        missing = sum(not (city.store.path / name).is_file() for name in needed)
        return len(needed)-missing, missing
    if fetch:
        store = city.store
        pending = [name for name in sorted(needed) if not (store.path/name).is_file()]
        for n, name in enumerate(pending, 1):
            if n%20 == 1 and shutil.disk_usage(store.path).free < reserve_gb*1e9:
                raise BudgetExhausted('Insufficient free space')
            store.read(name)
            if n%200 == 0:
                print(bounds, f'{n}/{len(pending)}', store.calls, 'requests,',
                      round(store.downloaded/1e6, 2), 'MB', flush=True)
    return len(needed), len(unknown or [])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bounds', nargs=4, type=float, action='append', required=True)
    parser.add_argument('--levels', nargs=2, type=float, required=True)
    parser.add_argument('--fetch', action='store_true')
    parser.add_argument('--index-only',action='store_true')
    parser.add_argument('--requests', type=int, default=100)
    parser.add_argument('--megabytes', type=int, default=100)
    parser.add_argument('--interval', type=float, default=.5)
    parser.add_argument('--reserve-gb', type=float, default=10)
    args = parser.parse_args()
    if args.index_only and not args.fetch:
        parser.error('Use --fetch --index-only to allow retrieval of missing index data')
    city = MeshCity(fetch=args.fetch, requests_limit=args.requests)
    store = city.store
    store.interval = max(.25, args.interval)
    store.max_download = min(store.max_download, args.megabytes*1_000_000)
    for bounds in args.bounds:
        count, holes = rectangle(city, bounds, args.levels, args.fetch, args.index_only, args.reserve_gb)
        print(bounds, count, 'leaves available,', holes, 'missing regions,',
              store.calls, 'requests,', round(store.downloaded/1e6, 2), 'MB', flush=True)


if __name__ == '__main__':
    main()
