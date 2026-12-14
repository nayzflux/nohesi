"""Repeatable local audit against 2023 laser returns, before game elevation
alignment. Evaluates fitted shape, not the absolute altitude in gameplay.
"""
import argparse
from collections import Counter
import gzip
import pickle
import random

from roof_source import Patch, WORK, block, cv, footprint_key, np, source
from roof_geometry import fit, fitted_height, plan
from roof_municipal import additions


def sample(key, handles, tiles, scores, stats):
    for _, _, _, raw, name, *_ in block(tiles,key)[3]:
        if name or footprint_key(raw) not in handles:
            continue
        stats['attempted'] += 1
        rings = [np.asarray(c).reshape(-1,2)/10 for c in raw]
        patch = Patch(rings[0],.25)
        laser = patch.get(True)
        mask = cv.erode(patch.region(rings),np.ones((5,5),'B'))
        valid = (mask>0) & (laser>0)
        y,x = np.indices(patch.shape)
        hold = valid & ((x+2*y)%5==0)
        train = valid & ~hold
        angle = handles[footprint_key(raw)]
        # Refit the basic family on four out of five interleaved pixels.
        # Neither the selection of a family nor the regressed slope can see
        # the remaining returns. Secondary wing fits are audited separately.
        result = fit(patch,rings,laser,train,angle)
        if not result or hold.sum()<12:
            stats['rejected'] += 1
            continue
        if not result[0]:
            stats['terraces'] += 1
            continue
        stats['pitched'] += 1
        observed = laser[hold]*.01
        baseline = np.median(laser[train])*.01
        xy = np.column_stack([x[hold],y[hold]])*patch.step + patch.start
        predicted = fitted_height(xy,rings,angle,result)
        scores['flat'].append(np.median(np.abs(observed-baseline)))
        scores['sloped'].append(np.median(np.abs(observed-predicted)))


def compare(ids, meshes, scores):
    for i in ids:
        _, xyz, indices = meshes[i]
        points = np.asarray(xyz).reshape(-1,3)/10
        patch = Patch(points[:,[0,2]],.25)
        _, surface, groups, _, _ = plan(patch,points,np.asarray(indices).reshape(-1,3))
        laser = patch.get(True)
        mask = cv.erode((groups>0).astype('B'),np.ones((5,5),'B'))
        valid = (mask>0)&(laser>0)
        if valid.sum()>=32:
            scores.append(np.median(np.abs(surface[valid]-laser[valid]*.01)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tiles',type=int,default=200)
    args = parser.parse_args()
    rng = random.Random(2023)
    tiles, models, municipal = source('tiles'), source('models'), source('municipal')
    keys = sorted(int(p.name.split('.')[0]) for p in (WORK/'blocks').glob('*.pkl.gz'))
    rng.shuffle(keys)
    scores = {'flat':[], 'sloped':[], 'CityGML':[], 'Municipal':[]}
    stats = Counter()
    for key in keys[:args.tiles]:
        data = (WORK/'blocks'/f'{key}.pkl.gz').read_bytes()
        city, shells = pickle.loads(gzip.decompress(data))
        if key in municipal:
            extra, skipped = additions(key,municipal,tiles,models)
            for handle in skipped:
                if shells.pop(handle,None) is not None:
                    stats['excluded OSM fallback'] += 1
            if extra:
                _,start,_,meshes = block(municipal,key)[:4]
                ids = rng.sample(sorted(extra),min(12,len(extra)))
                compare([i-start for i in ids],meshes,scores['Municipal'])
        if shells:
            ids = rng.sample(sorted(shells),min(10,len(shells)))
            sample(key,{i:shells[i][1] for i in ids},tiles,scores,stats)
        if city:
            compare(rng.sample(sorted(city),min(12,len(city))),block(models,key),scores['CityGML'])
    print('Independent fit on a sample of OSM outlines:',stats)
    for label, errors in scores.items():
        if errors:
            print(label,len(errors),'median absolute height residual per roof (m), P50 and P90:',
                  np.round(np.percentile(errors,[50,90]),3))


if __name__ == '__main__':
    main()
