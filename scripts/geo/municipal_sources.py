"""Fetch the appearance sheets of buildings in the playable communes.

Run after fetch_citygml.py. The regional zips are streamed one at a time,
discarding unrelated entries (including all TIN imagery and non-intersecting
structures) as they arrive. Keep the original district caches for Lyon.
"""
import argparse
import pickle
from pathlib import Path
import time
from facade_common import WORK,CITYGML,DISTRICTS,city_part
from facade_index import index
from survey_textures import fetch


def areas():
    return sorted(p.name[:-5] for p in CITYGML.glob('*_2018')
                  if not p.name.startswith('LYON_') and (p/(p.name[:-5]+'_BATI_2018.gml')).is_file())


def indexed(area):
    return WORK/'index'/(area+'.pkl')


def inside(ring,extra=75):
    x,_,z=ring[0]
    return -5760-extra<=x<7200+extra and -5760-extra<=z<7680+extra


def selection(area):
    data=pickle.loads(indexed(area).read_bytes())
    # One sheet per building is common but not guaranteed. Include all
    # polygons of any clipped owner along the play boundary.
    owners={o for o,ring in zip(data['owner'],data['rings']) if inside(ring)}
    return {s for o,s in zip(data['owner'],data['sheet']) if o in owners},len(owners)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('areas',nargs='*')
    parser.add_argument('--fetch',action='store_true',help='Obtain missing appearance sheets from the Métropole')
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    failures=[]
    needed=[]
    for area in args.areas or areas():
        name=city_part(area)
        if not indexed(area).exists():
            if args.check:
                failures.append(area)
                continue
            index(area)
        sheets,owners=selection(area)
        folder=CITYGML/'appearance'/(name+'_2018')
        missing={s for s in sheets if not (folder/s).is_file()}
        print(area,owners,'objects in extent,',len(sheets),'sheets,',len(missing),'missing',flush=True)
        if missing:
            needed.append((area,missing))
    if args.fetch:
        # Process the largest useful contributions first. A failed transfer
        # can be resumed later without downloading any completed commune.
        for area,missing in sorted(needed,key=lambda rec:-len(rec[1])):
            for i in range(3):
                try:
                    fetch(area,missing)
                    folder=CITYGML/'appearance'/(city_part(area)+'_2018')
                    if any(not (folder/s).is_file() for s in missing):
                        raise FileNotFoundError('Archive missing texture pages')
                    break
                except (ValueError,OSError) as exc:
                    print(area,str(exc),flush=True)
                    if i==2:
                        failures.append(area)
                    else:
                        time.sleep(4)
    elif args.check:
        failures.extend(area for area,_ in needed)
    if failures:
        raise RuntimeError(f'Incomplete regional survey: {failures}')


if __name__=='__main__':
    main()
