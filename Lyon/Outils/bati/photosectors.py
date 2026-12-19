"""Télécharger uniquement les atlas CityGML du secteur demandé, par plages contiguës."""
from pathlib import Path
import argparse, json, math
from citydata import CACHE
from archives import acquire_photos,inventory,photo_entries,PHOTOS,groups,total_read
import shapely as sh

def photo_selection(ids,radius):
    center=sh.Point(843000,6519100)
    names=set()
    for uid in ids:
        folder=CACHE/'secteurs'/uid
        if not (folder/'done.json').exists():raise FileNotFoundError(folder/'done.json')
        for path in folder.glob('E*_N*.geojson'):
            for feature in json.loads(path.read_bytes())['features']:
                p=feature['properties']
                if not radius or sh.distance(center,sh.geometry.shape(feature['geometry']))<=radius:
                    names.add(p['gml_id'])
    return names

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--fetch',action='store_true')
    a.add_argument('--ids',nargs='+',default=['69382','69383','69387'])
    a.add_argument('--rayon',type=float,default=950)
    args=a.parse_args()
    names=photo_selection(args.ids,args.rayon)
    for uid in args.ids:
        db=inventory(uid,args.fetch)
        photos=photo_entries(db)
        wanted=[f for k,f in photos.items() if k in names and not (PHOTOS/uid/(k+'.jpg')).exists()]
        batches=list(groups(wanted))
        print(uid,len(wanted),len(batches),round(sum(b-a for a,b,g in batches)/1e6,1),'Mo',flush=True)
    if args.fetch:acquire_photos(names,True)

