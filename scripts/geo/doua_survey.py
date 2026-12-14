"""Audit campus buildings against OSM, the 2018 models and 2023 survey."""
from collections import Counter
import json
from pathlib import Path
import pickle
import sys
import argparse

from facade_common import WORK,ROOT
sys.path.insert(0,str(ROOT/'scripts'))
from lyon_sources import osmium,root,geo,xy,number
from roof_source import Patch,cv,np,source,block,footprint_key

OUT=WORK.parent/'campus'/'survey'
OSM=OUT/'inventory.pkl'


class Campus(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.factory=osmium.geom.WKBFactory()
        self.regions=[]
        self.buildings=[]

    def area(self,a):
        tags=a.tags
        kind=tags.get('building','no')
        school=tags.get('amenity') in ('university','college','school','research_institute')
        name=tags.get('name','')
        special=any(word in name.lower() for word in ('insa','la doua','lyontech','campus','claude bernard'))
        if not (school or special or kind!='no'):
            return
        x,z=xy(next(iter(a.outer_rings()))[0])
        if not 1250<x<4450 or not -4310<z<-1950:
            return
        p=geo.from_wkb(self.factory.create_multipolygon(a))
        p=geo.affinity.affine_transform(p,[77800,0,0,-111140,-4.83365*77800,45.7578*111140])
        if not p.is_valid:
            p=geo.make_valid(p)
        if p.area<=2:
            return
        if kind!='no':
            if (tags.get('location')=='underground' or tags.get('parking')=='underground'
                    or number(tags.get('layer'))<0 or number(tags.get('max_level'))<0):
                return
            self.buildings.append((p,a.id,name,kind,number(tags.get('height')),number(tags.get('building:levels')),
                    tags.get('ref',''),number(tags.get('min_height'))))
        elif school or special:
            self.regions.append((p,a.id,name,tags.get('amenity'),tags.get('landuse')))


def inventory(refresh=False):
    if refresh or not OSM.exists():
        target=Campus()
        target.apply_file(str(root/'lyon.osm.pbf'),locations=True)
        OUT.mkdir(exist_ok=True,parents=True)
        OSM.write_bytes(pickle.dumps((target.regions,target.buildings),protocol=5))
    return pickle.loads(OSM.read_bytes())

def study():
    regions,rows=inventory()
    zone=next(p for p,_,n,*_ in regions if n=='Lyon-Tech La Doua')
    # Centroid of a concave building may lie outside its boundary.
    objects=[o for o in rows if zone.contains(o[0].representative_point()) or
             o[0].intersection(zone).area>.5*o[0].area]
    frame=Patch(np.asarray(zone.bounds).reshape(-1,2),.4,pad=65)
    return zone,objects,frame


def measures(tag,frame,refresh):
    import subprocess
    render=OUT/(tag+'.f32')
    if not render.exists() or refresh:
        subprocess.run(['node','scripts/building-section.mjs',str(render),str(frame.x),str(frame.z),
                        str(frame.w),str(frame.h),str(frame.step)],check=True)
    lidar=frame.get(True)*.01
    tops=np.fromfile(render,dtype='<f4').reshape(frame.shape)
    return lidar,tops


def interior(frame,p,offset=.9):
    mask=np.zeros(frame.shape,'B')
    for s in geo.get_parts(p.buffer(-offset)):
        if s.geom_type=='Polygon' and s.area>1:
            rings=[frame.pixel(np.asarray(r.coords)) for r in [s.exterior,*s.interiors]]
            cv.fillPoly(mask,rings,1)
    return mask


def sample(frame,p,offset):
    # Local index windows avoid clearing km-wide scratch masks for sheds.
    small=Patch(np.asarray(p.bounds).reshape(-1,2),frame.step,pad=1.)
    r,c=np.nonzero(interior(small,p,offset))
    return r+round((small.z-frame.z)/frame.step),c+round((small.x-frame.x)/frame.step)


def assess(tag,refresh):
    import csv
    zone,objects,frame=study()
    laser,drawn=measures(tag,frame,refresh)
    results=[]
    samples=[]
    for p,o,name,kind,h,l,ref,m in objects:
        row,col=sample(frame,p,.8)
        if len(row)<12:
            row,col=sample(frame,p,.18)
        if not len(row):
            continue
        model=drawn[row,col]
        truth=laser[row,col]
        valid=truth>0
        # Compare with a reference surface only where a current roof is
        # measurable. Show both exclusions and laser voids in the report.
        found=valid&(model>0)
        err=model[found]-truth[found]
        diff=np.abs(err)
        base=max(1,int(valid.sum()))
        data=dict(id=o,name=name or ref,kind=kind,area=round(p.area,1),x=round(p.centroid.x,1),
                  z=round(p.centroid.y,1),measured=int(valid.sum()),sampled=len(row),
                  present=int(found.sum()),missing=round((valid&~found).sum()/base,3),
                  mismatch=round((diff>2.5).sum()/base,3),high=int((err>2.5).sum()),low=int((err< -2.5).sum()),
                  median=round(float(np.median(diff)),2) if len(diff) else None,
                  level=round(float(np.median(truth[valid])),2) if np.any(valid) else None,
                  drawn=round(float(np.median(model[found])),2) if len(diff) else None,
                  score=int((diff>2.5).sum()+(valid&~found).sum()))
        results.append(data)
        if p.area>30 and kind not in ('shed','roof','bridge'):
            samples.append(diff)
    results.sort(key=lambda d:-d['score'])
    with open(OUT/(tag+'.csv'),'w',newline='',encoding='utf-8-sig') as file:
        writer=csv.DictWriter(file,list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    test=np.concatenate(samples)
    totals={k:sum(r[k] for r in results) for k in ['measured','sampled','present','score','low','high']}
    totals.update(entries=len(results),sample=len(test),mean=round(float(test.mean()),3),
                  within1=int((test<1).sum()),within25=int((test<2.5).sum()),
                  percentiles=np.percentile(test,[50,75,90,95,99]).round(2).tolist())
    print(totals)
    (OUT/(tag+'.json')).write_text(json.dumps(totals,indent=2))
    for r in results[:20]:
        print(r['name'][:29],r['kind'],round(r['x']),round(r['z']),r['area'],r['score'],
              r['missing'],r['level'],r['drawn'],r['median'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag',default='campus')
    parser.add_argument('--update',action='store_true',help='Re-render a previous capture')
    args=parser.parse_args()
    assess(args.tag,args.update)
