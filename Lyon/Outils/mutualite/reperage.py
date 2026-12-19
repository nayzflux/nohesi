"""Repérage des élévations par les obliques CityGML et les panoramiques IGN."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OPENCV_FOR_THREADS_NUM'):os.environ[k]='1'
import sys,json,re,mmap
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
FACADE=ROOT/'Outils/facades'
sys.path.insert(0,str(FACADE))
import numpy as np
import cv2
cv2.setNumThreads(1)
from batie import index,planes,ORIGIN,footprint,DATA,CITY
from implantation import Sol
from reperes import text
from panoramas import catalogue,PHOTO,depth_plane
import obliques
from functools import lru_cache

TARGET=ROOT/'Cache/mutualite'
TARGET.mkdir(parents=True,exist_ok=True)
PALAIS='69383AL84'
ANG='69383AL83'
JETEE='69383AL82'
BATIMENTS=(PALAIS,ANG,JETEE)

@lru_cache(maxsize=3)
def atlas_oblique(key):
    path=DATA/'LYON_3EME_BATI_2018.gml'
    photo=ROOT/f'Donnees/bati/photos/69383/{key}.jpg'
    img=cv2.imread(str(photo))
    if img is None:return None,None
    with path.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as doc:
        i=doc.find(b'/'+key.encode('ascii')+b'.jpg</app:imageURI>')
        if i<0:raise ValueError(key)
        j=doc.find(b'</app:ParameterizedTexture>',i)
        lookup=dict(re.findall(rb'<app:textureCoordinates ring="#([^"]+)">([^<]+)',doc[i:j]))
        i=doc.find(b'<bldg:Building gml:id="'+key.encode('ascii')+b'">')
        j=doc.find(b'</bldg:Building>',i)
        surfaces=[]
        for part in re.findall(rb'<bldg:WallSurface[^>]*>(.*?)</bldg:WallSurface>',doc[i:j],re.DOTALL):
            for poly in re.findall(rb'<gml:Polygon [^>]+>(.*?)</gml:Polygon>',part,re.DOTALL):
                rings=[]
                for name,coords in re.findall(rb'<gml:LinearRing gml:id="([^"]+)">\s*<gml:posList>([^<]+)',poly):
                    xyz=np.fromstring(coords.decode(),sep=' ').reshape(-1,3)
                    xyz[:,:2]=np.column_stack(CITY.transform(xyz[:,0],xyz[:,1]))
                    uv=np.fromstring(lookup.get(name,b'').decode(),sep=' ').reshape(-1,2)
                    rings.append(dict(xyz=xyz.tolist(),uv=uv.tolist()))
                if rings:surfaces.append(dict(rings=rings))
    return dict(width_px=img.shape[1],height_px=img.shape[0],walls=surfaces),img

def render_obliques():
    data=index();sol=Sol()
    obliques.image=atlas_oblique
    for id_,indices in [(PALAIS,[7,42,34,53,56,54]),(ANG,[13,14,15,16]),(JETEE,[9])]:
        b=data[id_]
        for w in planes(b):
            if w['index'] not in indices:continue
            w['indices']=[w['index']]
            z0=float(np.median(sol.profil(w)))
            if w['base']>190:z0=w['base']
            tw=max(130,round(w['length']*25));th=max(110,round((w['top']-z0)*25))
            from types import SimpleNamespace
            frame=obliques.document(w,SimpleNamespace(profil=lambda _:z0),tw,th)
            if frame is None:continue
            cv2.imwrite(str(TARGET/f'obs_{id_}_{w["index"]}.jpg'),frame,[1,96])

def panoramas(sequences):
    rows=catalogue();w=next(w for w in planes(index()[PALAIS]) if w['index']==42).copy()
    w['top']=208;w['base']=170.
    for i,prefix in enumerate(sequences):
        key,=[k for k in rows if k.startswith(prefix)]
        src=PHOTO/'hd'/(key+'.jpg')
        if not src.exists():src=PHOTO/'sd'/(key+'.jpg')
        if not src.exists():continue
        img=depth_plane(w,cv2.imread(str(src)),rows[key],margin=15,ppm=12)
        cv2.imwrite(str(TARGET/f'obs_{prefix}.jpg'),img,[1,94])
if __name__=='__main__':
    render_obliques()
    panoramas(['4d950a2','0a0419d','9af8d5d','71284f8'])
