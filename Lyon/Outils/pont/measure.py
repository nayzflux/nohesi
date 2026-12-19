"""Observations du tablier sur orthophoto et LiDAR de la Métropole, millésime 2023.

S avance vers rive gauche (Guillotière), T pointe vers l'amont et Z est l'altitude NGF-IGN69.
Les unités sont les mètres de la grille Lambert-93. Sources originales sous Donnees/releves.
"""
from pathlib import Path
import json
import numpy as np
from pyproj import Transformer
import shapely.geometry as geo
from acquire import CACHE, DATA, ROOT
from portable import survey

O = np.array([842796.72434068,6519167.43631219])
END = np.array([842987.40045640,6519090.87539539])
L = np.linalg.norm(END-O)
W = 30.53389392
U = (END-O)/L
V = np.array([-U[1],U[0]])
TO_CC46=Transformer.from_crs(2154,3946,always_xy=True)
TO_L93=Transformer.from_crs(3946,2154,always_xy=True)

def world(s,t):
    return O + np.outer(s,U).reshape(np.shape(s)+(2,)) + np.outer(t,V).reshape(np.shape(t)+(2,))

def local(x,y):
    return U[0]*(x-O[0])+U[1]*(y-O[1]), V[0]*(x-O[0])+V[1]*(y-O[1])

def extent():
    border=world(np.array([0,L,L,0,0]),np.array([-W/2,-W/2,W/2,W/2,-W/2]))
    poly=geo.Polygon(border)
    path=ROOT/'Donnees/voirie/fpcpont.geojson'
    if path.exists():
        features=json.loads(path.read_bytes())['features']
        shape=next(geo.shape(f['geometry']) for f in features if f['id'].endswith('.26'))
        assert poly.hausdorff_distance(shape)<.04
    feature=dict(type='Feature',geometry=geo.mapping(poly),properties=dict(name='Pont de la Guillotière',source='fpcpont.26'))
    fc=dict(type='FeatureCollection',features=[feature],crs={'type':'name','properties':{'name':'urn:ogc:def:crs:EPSG::2154'}})
    (CACHE/'masque.geojson').write_text(json.dumps(fc,ensure_ascii=False,indent=2),encoding='utf-8')
    return poly

def photo():
    import rasterio
    from rasterio.windows import Window
    import cv2
    # Largeur inclut les deux quais pour le contrôle des raccordements. Pixels de 5 cm.
    s,t = np.meshgrid(np.arange(-25,235,.05),np.arange(30,-30,-.05))
    xy = world(s,t)
    x,y = TO_CC46.transform(xy[:,:,0],xy[:,:,1])
    im=np.zeros(s.shape+(3,),np.uint8)
    for name in ['18425_51745','18430_51745']:
        with rasterio.open(survey(f'{name}_5cm_CC46.tif')) as ds:
            c,r = (~ds.transform)*(x,y)
            valid=(c>=0)&(c<ds.width)&(r>=0)&(r<ds.height)
            i = max(0,int(np.min(c[valid]))-3)
            j = max(0,int(np.min(r[valid]))-3)
            width = min(ds.width,int(np.max(c[valid]))+4)-i
            height = min(ds.height,int(np.max(r[valid]))+4)-j
            tile = np.moveaxis(ds.read([3,2,1],window=Window(i,j,width,height)),0,-1)
            im[valid]=cv2.remap(tile,(c-.5-i).astype('f'),(r-.5-j).astype('f'),cv2.INTER_LINEAR,
                                  borderMode=cv2.BORDER_REPLICATE)[valid]
    cv2.imwrite(str(CACHE/'tablier.png'),im)
    grid=im.copy()
    for k in range(-20,231,5):
        cx = int(20*(k+25))
        cv2.line(grid,(cx,0),(cx,1199),(50,255,255),1)
        cv2.putText(grid,str(k),(cx+5,245),cv2.FONT_HERSHEY_DUPLEX,.72,(0,255,255))
        cv2.putText(grid,str(k),(cx+5,965),cv2.FONT_HERSHEY_DUPLEX,.72,(0,255,255))
    for k in range(-15,16):
        cy = int(20*(30-k))
        cv2.line(grid,(0,cy),(5199,cy),(0,0,190) if k%5 else (0,255,255),1)
        for cx in range(100,5100,500):
            cv2.putText(grid,str(k),(cx+5,cy-3),cv2.FONT_HERSHEY_DUPLEX,.54,(0,255,255))
    cv2.imwrite(str(CACHE/'tablier-grille.png'),cv2.addWeighted(grid,.66,im,.34,0))
    cv2.imwrite(str(CACHE/'tablier-vue.jpg'),cv2.resize(im[190:1010],(2000,315),interpolation=cv2.INTER_AREA))

def cloud():
    import laspy
    parts=[]
    for name in ['18425_51745','18430_51745']:
        with laspy.open(survey(f'{name}.laz')) as src:
            for a in src.chunk_iterator(1000000):
                cx,cy = np.asarray(a.x),np.asarray(a.y)
                use=(cx>1842875)&(cx<1843145)&(cy>5174515)&(cy<5174730)
                if not use.any():continue
                s,t=local(*TO_L93.transform(cx[use],cy[use]))
                row=np.stack([s,t,np.asarray(a.z)[use],a.intensity[use],np.asarray(a.classification)[use]],axis=1)
                parts.append(row[(s>-22)&(s<L+22)&(np.abs(t)<34)])
    raw=np.vstack(parts)
    print('number of returns',len(raw),'classes',np.unique(raw[:,4],return_counts=True))
    np.save(CACHE/'lidar.npy',raw.astype('f'))

def stats():
    raw=np.load(CACHE/'lidar.npy')
    s,t,h,i,c=raw.T
    for cls in np.unique(c):
        valid=(c==cls)&(s>0)&(s<L)&(np.abs(t)<15.5)
        if valid.any():print('class',cls,'count',valid.sum(),'quantiles',np.round(np.percentile(h[valid],[0,2,10,50,90,98,100]),3))
    for si in [0,5,20,40,59,80,102,120,146,180,200,L]:
        print('s',round(si,2))
        m=(np.abs(s-si)<2)
        print('  ',['%0.2f'%np.median(h[m&(np.abs(t-ti)<.48)]) for ti in [-16,-15,-14,-13,-12,-11,-10,-9,-8,-6,-3,0,3,6,8,9,10,11,12,13,14,15,16]])
    print('water',np.percentile(h[(s>15)&(s<165)&(np.abs(t)>20)],np.arange(0,101,10)))

if __name__=='__main__':
    CACHE.mkdir(parents=True,exist_ok=True)
    extent()
    photo()
    cloud()
    stats()

