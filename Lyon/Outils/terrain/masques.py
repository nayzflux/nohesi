"""Cartes PBR disjointes R herbe, G sol minéral non revêtu, B talus. Valeurs linéaires."""
import argparse
import json
import math
import shutil
import time
from pathlib import Path
import cv2
import numpy as np
import pyogrio.raw as ogr
import rasterio as rio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.windows import Window
import shapely as sh

from relief import ROOT,CACHE,TEXTURES,INDEX
from sources_sol import DEM,PILOT,matrix,warp
from construire import save,write
from occupation import sector,GPKG
from herbes import OUTPUT as LOW
from complement import OUTPUT as RGE

MASKS=CACHE/'masques'
MASK_INDEX=CACHE/'masques.json'
SIZE=1024
ALLOWED={2:'Zone perméable',5:'Sol nu',10:'Broussaille',12:'Pelouse'}

def label(bounds,n):
    x,y,x1,y1=bounds
    gpkg=GPKG/sector(bounds)
    # Ignorer dès la requête OGR le polygone routier parfois constitué de millions de sommets.
    meta,_,wkb,values=ogr.read(gpkg,columns=['numero','classe'],bbox=tuple(bounds),
                              where='numero IN (2,5,10,12)')
    if meta['crs']!='EPSG:2154':
        raise ValueError(f'Projection inattendue {gpkg}')
    if not len(wkb):
        return np.zeros((n,n),'uint8')
    codes,names=values
    if not all(ALLOWED[int(c)]==s for c,s in zip(codes,names)):
        raise ValueError(f'Nomenclature CoSIA inattendue {gpkg}')
    shapes=sh.from_wkb(wkb)
    return rasterize(zip(shapes,map(int,codes)),out_shape=(n,n),dtype='uint8',
                     transform=from_origin(x,y1,(x1-x)/n,(y1-y)/n))

def slope(ds,bounds,n,rge):
    """Gradient du MNT mesuré en m/m sur un support lissé de 1,25 m avec garde périphérique."""
    x,y,x1,y1=bounds
    scale=(x1-x)/n
    m,err=matrix(bounds,n,ds)
    pad=math.ceil(6/scale)
    m[:,2]-=pad*m[:,:2].sum(1)
    extent=n+2*pad
    p=extent-1
    corners=m@np.array([[0,0,p,p],[0,p,0,p],[1,1,1,1]])
    left,top=np.maximum([0,0],np.floor(corners.min(1)).astype(int)-2)
    right,bottom=np.minimum([ds.width,ds.height],np.ceil(corners.max(1)).astype(int)+3)
    if right>left and bottom>top:
        m[:,2]-=[left,top]
        h=ds.read(1,window=Window(left,top,right-left,bottom-top))
        shape=warp(h,m,extent,edge=cv2.BORDER_CONSTANT)
    else:
        shape=np.zeros((extent,extent),'float32')
    valid=(shape>100)&(shape<800)
    if not valid.all():
        # Lecture stricte de l'appoint IGN 5 m là où la mesure Grand Lyon est absente.
        u0=(x+(.5-pad)*scale-rge.bounds.left)/5-.5
        v0=(rge.bounds.top-y1+(.5-pad)*scale)/5-.5
        col,row=math.floor(u0),math.floor(v0)
        side=math.ceil(extent*scale/5)+2
        win=Window(col,row,side,side)
        local=np.array([[scale/5,0,u0-col],[0,scale/5,v0-row]])
        other=warp(rge.read(1,window=win,boundless=True),local,extent)
        shape[~valid]=other[~valid]
        valid=(shape>100)&(shape<800)
    sigma=1.25/scale
    # Propager les lacunes au filtre pour ne jamais fabriquer un talus aux bords NoData.
    if not valid.all():
        shape[~valid]=0
        valid=cv2.boxFilter(valid.astype('float32'),-1,(pad*2+1,pad*2+1))>.999999
    smooth=cv2.GaussianBlur(shape,(0,0),sigma)
    dx=cv2.Sobel(smooth,cv2.CV_32F,1,0,scale=1/(8*scale))
    dy=cv2.Sobel(smooth,cv2.CV_32F,0,1,scale=1/(8*scale))
    result=cv2.magnitude(dx,dy)
    result[~valid]=0
    return result[pad:-pad,pad:-pad]

def low_vegetation(low,box,n):
    x,y,x1,y1=box
    a,b,c,d=PILOT
    step=(x1-x)/n*4
    m=np.array([[step,0,4*(x-a)+.5*step-.5],[0,step,4*(d-y1)+.5*step-.5]])
    return warp(low,m,n,cv2.BORDER_CONSTANT,cv2.INTER_NEAREST)>0

def generate(row,ds,low,rge):
    key=row['id']
    n=SIZE
    bounds=row['bbox']
    labels=label(bounds,n)
    grass=(labels==12)
    stone=(labels==2)|(labels==5)
    extra=0
    if row['pilot']:
        # Les retours LiDAR doivent être confirmés en couleur. Les catégories bâties,
        # aquatiques ou revêtues restent inéligibles, même près d'un arbre.
        observed=low_vegetation(low,bounds,n)
        image=cv2.imread(str(TEXTURES/(key+'.jpg')),cv2.IMREAD_REDUCED_COLOR_2)
        b,g,r=cv2.split(image.astype('int16'))
        plausible=((2*g-r-b)>14)&(g>r-7)&(g>b)
        added=observed&plausible&(stone|(labels==10))
        extra=int(added.sum())
        grass|=added
        stone&=~added
    if stone.any() or (labels==10).any():
        rise=slope(ds,bounds,n,rge)
        # 0,45 m/m ≈ 24 degrés. Le talus n'est pas assimilé à un affleurement géologique.
        bank=(rise>.45)&(stone|(labels==10))&~grass
        stone&=~bank
    else:
        bank=np.zeros_like(grass)
    rgb=np.stack([grass,stone,bank],axis=2).astype('uint8')*255
    if (rgb.sum(axis=2)>255).any():
        raise ValueError('Chevauchement des matières')
    ok,data=cv2.imencode('.png',rgb[:,:,::-1],[cv2.IMWRITE_PNG_COMPRESSION,3])
    if not ok:
        raise OSError('Échec encodage PNG')
    write(MASKS/(key+'.png'),data.tobytes())
    return dict(id=key,bbox=bounds,pixels=n,bytes=int(data.size),low_added_px=extra,rge_checked=True,
                grass_px=int(grass.sum()),mineral_px=int(stone.sum()),slope_px=int(bank.sum()))

def process(limit=None,pilot=False,force=False):
    cv2.setNumThreads(1)
    MASKS.mkdir(parents=True,exist_ok=True)
    records=json.loads(INDEX.read_bytes())['tiles']
    old=json.loads(MASK_INDEX.read_bytes())['tiles'] if MASK_INDEX.exists() else []
    current={t['id']:t for t in old if (MASKS/(t['id']+'.png')).is_file()
             and (MASKS/(t['id']+'.png')).stat().st_size==t['bytes']}
    tasks=[t for t in records if (force or t['id'] not in current or
            (t.get('rge_vertices') and not current[t['id']].get('rge_checked')))
            and (not pilot or t['pilot'])][:limit]
    with rio.open(LOW) as low:
        values=low.read(1)
        if tuple(low.bounds)!=PILOT or low.res!=(.25,.25):
            raise ValueError('Grille LiDAR incohérente')
    observed=(cv2.boxFilter(values,cv2.CV_32F,(3,3),normalize=False)>=2).astype('uint8')
    with rio.Env(GDAL_CACHEMAX=300*2**20),rio.open(DEM) as ds,rio.open(RGE) as rge:
        for i,row in enumerate(tasks):
            if (i%10==0 and (shutil.disk_usage(ROOT).free<15*2**30
                             or sum(t['bytes'] for t in current.values())>750_000_000)):
                raise OSError('Espace libre ou budget masques insuffisant')
            mark=time.monotonic()
            result=generate(row,ds,observed,rge)
            current[row['id']]=result
            if i<32 or i%10==9 or i==len(tasks)-1:
                save(MASK_INDEX,dict(version=1,crs='EPSG:2154',color='linear',uv_origin='northwest',
                    channels=['herbe','sol minéral non revêtu','talus'],count=len(current),
                    complete=len(current)==len(records),tiles=list(current.values())))
            print(len(current),row['id'],result['grass_px'],result['mineral_px'],result['slope_px'],
                  f"{result['bytes']/1000:.1f} ko",f'{time.monotonic()-mark:.2f} s',flush=True)

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--pilot',action='store_true')
    args.add_argument('--limit',type=int)
    args.add_argument('--force',action='store_true')
    p=args.parse_args()
    process(p.limit,p.pilot,p.force)
