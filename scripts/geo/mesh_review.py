"""Check the cached 2023 observations, depth masks and 2018 wall frame alignment.

python -B scripts/geo/mesh_review.py [--tiles 7999 -3993] [--compare-2018]
Runs offline. Use on a completed cache, not during a write of the same tile.
"""
import argparse
from collections import Counter
import json
import pickle

from mesh_tiles import CACHE, WORK
from mesh_survey import frame_signature
from facade_images import CACHE as OLD, SCALE, read_png, walls
import cv2
import numpy as np


def audit(path,compare):
    current=pickle.loads(path.read_bytes())
    depth=pickle.loads((CACHE/'depth'/path.name).read_bytes())
    if set(current)!=set(depth):
        raise ValueError(f'Colour/depth key mismatch at {path.name}')
    survey=pickle.loads((WORK/'survey'/path.name).read_bytes())
    frames={}
    for key,_,w in walls(survey):
        if key in current:
            frames.setdefault(key,{})[frame_signature(w)]=w
    old=OLD/path.name
    prior=pickle.loads(old.read_bytes()) if compare and old.exists() else None
    stats=Counter()
    for key,entry in current.items():
        image,mask=read_png(entry)
        shapes=[(round((w['top']-w['base'])*SCALE),round(w['width']*SCALE))
                for w in frames[key].values()]
        if shapes.count(mask.shape)!=1:
            raise ValueError(f'No unique matching wall frame at {path.name} {key}')
        if len(shapes)>1:
            stats['legacy_duplicate_keys']+=1
        shape=mask.shape
        mm=cv2.imdecode(np.frombuffer(depth[key],np.uint8),cv2.IMREAD_UNCHANGED)
        if mm is None or mm.dtype!=np.uint16 or mm.shape!=shape or mask.shape!=shape:
            raise ValueError(f'Bad wall dimensions {path.name} {key}')
        if np.any((mm>0)!=(mask>0)) or np.any(image[mask==0]):
            raise ValueError(f'Inconsistent occlusion {path.name} {key}')
        valid=cv2.countNonZero(mask)
        if valid<.12*mask.size or not entry[1]:
            raise ValueError(f'Empty observation {path.name} {key}')
        stats['observations']+=1
        stats[key[0]]+=1
        stats['visible_pixels']+=valid
        stats['total_pixels']+=mask.size
        stats['coverage_ge_55pct']+=int(valid>=.55*mask.size)
        if prior is not None:
            stats['compared']+=1
            if key not in prior:
                stats['absent_2018_cache']+=1
                continue
            _,before=read_png(prior[key])
            if before.shape!=mask.shape:
                raise ValueError(f'2018 survey changed at {path.name} {key}')
            gained=cv2.countNonZero((mask>0).astype('u1') & (before==0).astype('u1'))
            stats['newly_visible_pixels']+=gained
            stats['adds_20pct_area']+=int(gained>=.2*mask.size)
    return stats


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tiles',nargs='+',type=int)
    parser.add_argument('--compare-2018',action='store_true')
    args=parser.parse_args()
    cv2.setNumThreads(1)
    paths=sorted((CACHE/'walls').glob('*.pkl')) if not args.tiles else [
        CACHE/'walls'/f'{key}.pkl' for key in args.tiles]
    if not paths: raise SystemExit('Missing 2023 observations')
    totals=Counter()
    for path in paths:
        result=audit(path,args.compare_2018)
        print(path.stem,dict(result),flush=True)
        totals.update(result)
    print(json.dumps(dict(totals),sort_keys=True))
