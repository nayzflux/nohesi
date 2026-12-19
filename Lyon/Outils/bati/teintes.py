"""Estimer une teinte de crépi ou de parement par mur à partir des vues obliques 2018."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse, json, mmap, re, time
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
from citydata import CACHE,catalog,locate,atomic_json
from archives import PHOTOS
from atlas import UV,RING
from shell import SURFACE,POLYGON,BLD

cv2.setNumThreads(1)
URI=re.compile(rb'<app:imageURI>[^<]+/([^/<]+)\.jpg</app:imageURI>')
OUT=CACHE/'teintes'
CORE=CACHE/'teintes-par-secteur'

def pixels(img,uvs,allow_green=False):
    h,w,_=img.shape
    if not uvs or len(uvs[0])<4:return None
    scale=np.array([w,-h])
    shift=np.array([-.5,h-.5])
    pts=[uv*scale+shift for uv in uvs if len(uv)>3]
    x,y=np.floor(np.min(pts[0],axis=0)).astype(int)
    a,b=np.ceil(np.max(pts[0],axis=0)).astype(int)+1
    x=max(0,x);y=max(0,y);a=min(w,a);b=min(h,b)
    if a-x<2 or b-y<2:return None
    parts=[np.rint((p-[x,y])*16).astype(np.int32) for p in pts]
    mask=np.zeros((b-y,a-x),dtype=np.uint8)
    cv2.fillPoly(mask,parts,1,shift=4)
    if min(mask.shape)>=7:
        inside=cv2.erode(mask,np.ones((3,3),np.uint8),borderType=cv2.BORDER_CONSTANT,borderValue=0)
        if inside.sum()>=12:mask=inside
    rgb=img[y:b,x:a][mask!=0,::-1].astype(np.int16)
    if len(rgb)<8:return None
    if len(rgb)>10000:rgb=rgb[::len(rgb)//10000]
    r,g,b=rgb.T
    valid=((r+g+b)>135)&((r+g+b)<752)
    if not allow_green:valid&=~((g>r+9)&(g>b+10))
    if valid.sum()<8 or valid.mean()<.19:return None
    rgb=rgb[valid]
    lum=rgb@np.array([3,6,1],np.int16)
    # Les ouvertures sombres biaisent les moyennes. Relever les tons majoritaires
    # de la partie plus claire du mur en évitant les reflets spéculaires.
    a,b=int(.56*len(lum)),int(.83*len(lum))
    ix=np.argpartition(lum,[a,b])[a:b+1]
    color=np.median(rgb[ix],axis=0)
    return color,len(rgb)

def measure(task):
    path,surfaces=task
    arr=cv2.imdecode(np.frombuffer(path.read_bytes(),np.uint8),cv2.IMREAD_REDUCED_COLOR_4)
    if arr is None:raise ValueError(f'JPEG illisible {path}')
    measurements={}
    for i,coords in surfaces.items():
        uv=[np.fromstring(q.decode('ascii'),sep=' ').reshape(-1,2) for q in coords]
        # Le Pavillon Vert, 56 quai Rambaud, a une peau réellement verte.
        sample=pixels(arr,uv,allow_green=path.stem=='69382BH54')
        if sample:measurements[i]=sample
    return measurements

def finish(measurements,count):
    if not measurements:return {}
    raw=np.array([q[0] for q in measurements.values()])
    area=np.array([q[1] for q in measurements.values()])
    weight=np.clip(np.sqrt(area),1,70)
    brightness=raw@np.array([.3,.6,.1])
    order=np.argsort(brightness)
    cumulative=np.cumsum(weight[order])
    reference=raw[order[np.searchsorted(cumulative,cumulative[-1]*.70)]]
    result={}
    for i in range(count):
        direct=i in measurements and measurements[i][1]>=12
        if direct:
            rgb,ns=measurements[i]
            # Compensation limitée de l'ombre photographique avant éclairage temps réel.
            grey=rgb.mean()
            mult=np.clip((reference.mean()/max(grey,1))**.45,.95,1.30)
            calibrated=(rgb*mult*.91+reference*.09)
        else:
            rgb=reference
            ns=0
            calibrated=reference
        srgb=np.clip(np.rint(calibrated),0,255).astype(int).tolist()
        result[i]=srgb+[2 if direct else 4]+np.rint(rgb).astype(int).tolist()+[int(ns)]
    return result

def sector(uid,workers,force):
    sources=PHOTOS/uid
    photos={p.stem:p for p in sources.glob('*.jpg')}
    folder=CORE/uid
    folder.mkdir(exist_ok=True,parents=True)
    by_tile=defaultdict(dict)
    previous={}
    if not force:
        for path in folder.glob('E*_N*.json'):
            for k,v in json.loads(path.read_bytes()).items():previous.setdefault(int(k)>>32,{})[k]=v
    sheet={}
    for path in (CACHE/'secteurs'/uid).glob('E*_N*.geojson'):
        for f in json.loads(path.read_bytes())['features']:
            p=f['properties']
            sheet[p['gml_id']]=(p['building_id'],p['tile'])
    q=catalog()[uid]
    stats=Counter()
    fail=[]
    start=time.monotonic()
    with locate(q).open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data, ThreadPoolExecutor(max_workers=workers) as pool:
        # Les cibles sont indexées par id d'anneau GML. Les doublons identiques
        # de textureCoordinates observés dans les exports FME sont ignorés.
        ringmap={}
        for m in URI.finditer(data):
            name=m[1].decode('utf8')
            if name not in photos:continue
            end=data.find(b'</app:ParameterizedTexture>',m.end())
            if end<0:raise ValueError('Texture tronquée')
            for uv in UV.finditer(data,m.end(),end):
                ringmap[uv[1]]=(name,uv[2])
        pending=[]
        def consume(item):
            name,bid,tile,group_count,futures=item
            measures={}
            for future in futures:measures.update(future.result())
            colors=finish(measures,group_count)
            if not colors:fail.append(name)
            for i,v in colors.items():
                by_tile[tile][str((bid<<32)+i)]=v
                stats['direct' if v[3]==2 else 'borrowed']+=1
            stats['objects']+=1
            if stats['objects']%200==0:print(uid,stats['objects'],round(time.monotonic()-start,1),'s',flush=True)
        for match in BLD.finditer(data):
            name=match[1].decode()
            if name not in sheet:continue
            bid,tile=sheet[name]
            if bid in previous:
                by_tile[tile].update(previous[bid])
                stats['cached']+=1
                continue
            end=data.find(b'</bldg:Building>',match.end())
            pieces=defaultdict(dict)
            index=0
            for part in SURFACE.finditer(data,match.end(),end):
                if part[1]!=b'Wall':continue
                for poly in POLYGON.finditer(part[2]):
                    ids=[r[1] for r in RING.finditer(poly[1])]
                    if ids and ids[0] in ringmap:
                        photo=ringmap[ids[0]][0]
                        pieces[photo][index]=[ringmap[i][1] for i in ids if i in ringmap and ringmap[i][0]==photo]
                    index+=1
            if not pieces:
                if name in photos:fail.append(name)
                continue
            futures=[pool.submit(measure,(photos[photo],surfaces)) for photo,surfaces in pieces.items()]
            pending.append((name,bid,tile,index,futures))
            if len(pending)>workers*4:consume(pending.pop(0))
        for item in pending:consume(item)
    for tile,tones in by_tile.items():atomic_json(folder/(tile+'.json'),tones)
    stats['photos']=len(photos)
    stats['unmeasured']=len(fail)
    atomic_json(folder/'bilan.json',dict(stats=stats,unmeasured=fail))
    print(uid,stats,flush=True)
    return by_tile

def publish():
    OUT.mkdir(exist_ok=True,parents=True)
    bytile=defaultdict(list)
    for p in CORE.glob('*/E*_N*.json'):bytile[p.stem].append(p)
    for tile,paths in bytile.items():
        target=OUT/(tile+'.json')
        d={}
        for p in sorted(paths):d.update(json.loads(p.read_bytes()))
        if not target.exists() or d!=json.loads(target.read_bytes()):atomic_json(target,d)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--ids',nargs='+',default=['69382','69383','69387'])
    a.add_argument('--workers',type=int,default=1)
    a.add_argument('--force',action='store_true')
    args=a.parse_args()
    for uid in args.ids:
        sector(uid,args.workers,args.force)
        publish()

