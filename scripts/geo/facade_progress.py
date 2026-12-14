"""Count surveyed wall slots once, independent of how many vintages see them.

This is the input funnel for facade_compile, not the number of walls actually
rendered (check-facade-geometry.mjs). No estimates from file counts.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import pickle
from facade_compile import REGION, WORK, MESH, walls


def read(path, fallback):
    return pickle.loads(path.read_bytes()) if path.exists() else fallback


def counters(model, keys):
    totals = Counter()
    for tile in keys:
        name = f'{tile}.pkl'
        all_keys = {}
        for key,_,wall in walls(read(REGION/'survey'/name,None)):
            wide = wall['width']>=2.35 and wall['top']-wall['base']>=3
            all_keys[key] = wide
        usable = {k for k,v in all_keys.items() if v}
        views = []
        stamps = set()
        for year in [18,23]:
            keys_by_date = set()
            for suffix in ('','-regional'):
                page=model/f'proposals-{year}{suffix}'/name
                if page.exists():
                    stamp,proposals = read(page,None)
                    stamps.add(stamp)
                    keys_by_date.update(proposals)
            views.append(keys_by_date & all_keys.keys())
        if len(stamps)>1:
            raise ValueError(f'Inconsistent model in {name}')
        depth = set(read(MESH.parent/'depth'/name,{}))
        depth.update(read(REGION/'depth'/name,{}))
        old,recent = views
        tally = {'survey':all_keys.keys(),'ai2018':old,'ai2023':recent,'any':old|recent,
                 'both':old&recent,'depth_ai':recent&depth, 'depth_any':depth&all_keys.keys()}
        for name,group in tally.items():
            totals[name]+=len(group)
            totals['large_'+name]+=len(group&usable)
            totals['objects_'+name]+=len({q[:2] for q in group})
    return dict(totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model',type=Path,default=WORK.parent/'vision'/'paired')
    parser.add_argument('--tiles',type=int,nargs='+')
    args=parser.parse_args()
    keys,_=read(REGION/'facts.pkl',None)
    print(json.dumps(counters(args.model,args.tiles or keys),indent=2))


if __name__ == '__main__':
    main()
