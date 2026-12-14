"""Extract complete municipal solids, including courts, compound polygons and slabs.

The texture index is intentionally separate. Here even untextured polygons
belong to the solid. Work in the game's horizontal frame and keep the original
IGN69 elevation until the final decimetre export.
"""
import argparse
import mmap
from pathlib import Path
import pickle
import re
import time

from facade_common import WORK,CITYGML,DISTRICTS,city_part,local
from municipal_sources import areas
import numpy as np

MUNICIPAL=WORK.parent/'municipal'
SOLIDS=MUNICIPAL/'solids'
BUILDING=re.compile(rb'<bldg:Building gml:id="([^"]+)"[^>]*>(.*?)</bldg:Building>',re.S)
FACES=re.compile(rb'<bldg:(Wall|Roof|Ground)Surface\b[^>]*>(.*?)</bldg:\1Surface>', re.S)
POLYGON=re.compile(rb'<gml:Polygon\b.*?>(.*?)</gml:Polygon>',re.S)
RINGS=re.compile(rb'<gml:posList[^>]*>([^<]+)')


def geometry(body):
    lengths=[]
    source=[]
    unrolled=[]
    for surface,text in FACES.findall(body):
        for polygon in POLYGON.findall(text):
            start=len(source)
            for coords in RINGS.findall(polygon):
                p=coords.split()
                if len(p)<12 or len(p)%3:
                    raise ValueError('Invalid polygon')
                lengths.append(len(p)//3-1)
                source.append(b' '.join(p[:-3]))
            if start==len(source):
                raise ValueError('Missing exterior')
            unrolled.append((surface[:1].decode(),start,len(source)))
    if not unrolled:
        return
    xyz=np.fromstring(b' '.join(source),dtype=np.float64,sep=' ').reshape(-1,3)
    # Share vertices before triangulation. We keep the indices even for
    # a neighbouring face using only part of a long edge.
    coords,index=np.unique(xyz,axis=0,return_inverse=True)
    index=index.reshape(-1)
    cuts=np.cumsum([0,*lengths])
    faces=[]
    for kind,a,b in unrolled:
        faces.append((kind,[tuple(index[cuts[i]:cuts[i+1]].tolist()) for i in range(a,b)]))
    return coords,faces


def project(batch):
    original=np.concatenate([v for _,v,_ in batch])
    x,z=local(original[:,0],original[:,1])
    v=np.stack([x,original[:,2],z],axis=1)
    start=0
    for name,p,polys in batch:
        obj=v[start:start+len(p)]
        start+=len(p)
        if (-5780<=obj[0,0]<7220 and -5780<=obj[0,2]<7700
                and np.isfinite(obj).all() and len(p)<65536):
            yield name,(obj.copy(),polys)


def read(source):
    with open(source,'rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
        batch=[]
        for match in BUILDING.finditer(data):
            name=match[1].decode()
            try:
                shape=geometry(match[2])
            except ValueError:
                continue
            if shape:
                batch.append((name,*shape))
            if len(batch)>=350:
                yield from project(batch)
                batch=[]
        if batch:
            yield from project(batch)


def solids(area):
    return pickle.loads((SOLIDS/(area+'.pkl')).read_bytes())


def communes():
    return sorted(areas()+DISTRICTS,key=lambda k:(k!='VILLEURBANNE',k not in DISTRICTS,k))


def extract(area,resume=False):
    name=city_part(area)
    source=CITYGML/(name+'_2018')/(name+'_BATI_2018.gml')
    target=SOLIDS/(area+'.pkl')
    if resume and target.exists() and target.stat().st_mtime>=max(source.stat().st_mtime,Path(__file__).stat().st_mtime):
        return
    records=dict(read(source))
    temp=target.with_suffix('.partial')
    temp.write_bytes(pickle.dumps(records,protocol=5))
    temp.replace(target)
    counts=[sum(k==kind for _,faces in records.values() for k,_ in faces) for kind in 'WRG']
    print(area,len(records),'buildings,',*counts,'walls roofs slabs,',target.stat().st_size//1000,'KB',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('communes',nargs='*')
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    SOLIDS.mkdir(parents=True,exist_ok=True)
    start=time.monotonic()
    for area in args.communes or communes():
        extract(area,args.resume)
    print(f'{time.monotonic()-start:.1f} s')


if __name__=='__main__':
    main()
