"""Contrôle complémentaire des axes de travées sur le CityGML texturé de 2018.

Les obliques sont lues en local depuis les extractions du module bati.
Elles servent de documents de repérage, pas de placage dans le moteur.
"""
from functools import lru_cache
import cv2,json
import numpy as np
from batie import index, CACHE,ROOT
from reperes import wallset, text
from implantation import Sol
from façades_data import FACES,SECONDAIRES
from maillage import tri,Polygon
from scipy.spatial import cKDTree

@lru_cache(maxsize=3)
def image(key):
    path=CACHE.parent/f'bati/atlas/{key}.json'
    if not path.exists():return None,None
    d=json.loads(path.read_bytes())
    return d,cv2.imread(str(ROOT/d['jpeg']))
def document(w,sol,tw=400,th=500):
    d,im=image(w['id'])
    if im is None:return
    base=np.median(sol.profil(w))
    dest=np.full((th,tw,3),34,np.uint8)
    for i in w['indices']:
        rings=d['walls'][i]['rings']
        def project(r):
            xyz=np.asarray(r['xyz'])
            a=((xyz[:,:2]-w['left'])@w['u'])*tw/w['length']
            b=(w['top']-xyz[:,2])*th/(w['top']-base)
            return np.c_[a,b]
        projected=[project(r) for r in rings]
        poly=Polygon(projected[0],projected[1:])
        xy=np.vstack(projected)
        xp=np.vstack([np.asarray(r['uv']) for r in rings])
        uv=(xp-[0.,1.])*[d['width_px']-1,1-d['height_px']]
        tree=cKDTree(xy)
        for t in tri(poly):
            delta,ind=tree.query(t)
            T=cv2.getAffineTransform(uv[ind].astype('f'),t.astype('f'))
            mask=np.zeros(dest.shape[:2],dtype='u1')
            cv2.fillConvexPoly(mask,t.round().astype('i'),1)
            warp=cv2.warpAffine(im,T,(tw,th))
            dest[mask>0]=warp[mask>0]
    return dest

def planche(tags=None):
    walls=wallset(index(),{**FACES,**SECONDAIRES})
    sol=Sol();i=0
    for tag in (tags or walls.keys()):
        w=walls[tag]
        img=document(w,sol,300,375)
        if img is None:continue
        if not i%9:sheet=np.full((1200,1050,3),34,np.uint8)
        x=i%3*350;y=i%9//3*400
        sheet[y:y+375,x:x+300]=img
        for line in range(0,500,50):
            text(sheet,str(line),(x+307,y+7+round(line*.75)),size=.38)
        text(sheet,tag,(x,y+393))
        i+=1
        if i%9==0:cv2.imwrite(str(CACHE/f'obliques_{i//9-1}.jpg'),sheet,[1,94])
    if i%9:cv2.imwrite(str(CACHE/f'obliques_{i//9}.jpg'),sheet[:400*((i%9+2)//3)],[1,94])
if __name__=='__main__':
    import sys
    planche(sys.argv[1:] or None)
