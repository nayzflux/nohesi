"""Relevés des ponts Wilson et de l'Université en Lambert 93 et NGF-IGN69."""
from pathlib import Path
import numpy as np
from pyproj import Transformer
import shapely.geometry as geo
import json

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'Donnees/ouvrages'
CACHE=ROOT/'Cache/ouvrages'
SRC=Path(__file__).resolve().parent
TILES=ROOT/'Donnees/releves'
L93=Transformer.from_crs(3946,2154,always_xy=True)
CC46=Transformer.from_crs(2154,3946,always_xy=True)
CRS={'type':'name','properties':{'name':'urn:ogc:def:crs:EPSG::2154'}}
FPC_FILE=SRC/'emprises.json'
SOURCES={'wilson':(1246,['18425_51745','18425_51750','18430_51745','18430_51750']),
         'universite':(6,['18425_51740'])}

def save(p,item):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(item,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')

def footprint():
    fc=json.loads((ROOT/'Donnees/rhone/fpcpont.geojson').read_bytes())['features']
    out={}
    for title,(number,tiles) in SOURCES.items():
        feature=next(f for f in fc if f['id'].endswith('.'+str(number)))
        shape=geo.shape(feature['geometry']).geoms[0]
        rect=np.asarray(shape.minimum_rotated_rectangle.exterior.coords)[:4,:2]
        pt=np.asarray(shape.exterior.coords)[:,:2]
        corners=np.array([pt[np.argmin(np.linalg.norm(pt-q,axis=1))] for q in rect])
        q=corners[np.argsort(corners[:,0])]
        a=q[np.argsort(q[:2,1])]
        b=q[2:][np.argsort(q[2:,1])]
        out[title]=dict(id=number,tiles=tiles,corners=np.stack([a[0],b[0],b[1],a[1]]).tolist(),
                        polygon=pt.tolist())
    save(FPC_FILE,out)

class Frame:
    def __init__(self,title):
        meta=json.loads(FPC_FILE.read_bytes())[title]
        self.name=title
        self.id=meta['id']
        self.tiles=meta['tiles']
        self.polygon=geo.Polygon(meta['polygon'])
        self.corners=np.array(meta['corners'])
        a,b,c,d=self.corners
        self.O=(a+d)*.5
        self.A=(b+c)*.5
        self.L=np.linalg.norm(self.A-self.O)
        self.W=(np.linalg.norm(d-a)+np.linalg.norm(c-b))*.5
        self.U=(self.A-self.O)/self.L
        self.V=np.array([-self.U[1],self.U[0]])
        self.cross0=(d-a)/self.W
        self.cross1=(c-b)/self.W
        self.folder=CACHE/title
    def world(self,s,t):
        s,t=np.broadcast_arrays(s,t)
        p=s[...,None]
        return self.O+p*self.U+t[...,None]*(self.cross0+p/self.L*(self.cross1-self.cross0))
    def local(self,x,y):
        dx=x-self.O[0];dy=y-self.O[1]
        s=dx*self.U[0]+dy*self.U[1]
        t=dx*self.V[0]+dy*self.V[1]
        for j in range(2):
            q=self.world(s,t)
            ex=x-q[...,0];ey=y-q[...,1]
            s+=ex*self.U[0]+ey*self.U[1]
            t+=ex*self.V[0]+ey*self.V[1]
        return s,t
    def lift(self,p):
        p=np.asarray(p)
        return np.concatenate([self.world(p[...,0],p[...,1]),p[...,2:3]],axis=-1)
    def photo(self):
        import rasterio,cv2
        from rasterio.windows import Window
        # Pixels 5 cm, 20 mètres de contexte longitudinal et 30 m de chaque côté.
        s,t=np.meshgrid(np.arange(-20,self.L+20,.05),np.arange(30,-30,-.05))
        points=self.world(s,t)
        x,y=CC46.transform(points[:,:,0],points[:,:,1])
        im=np.zeros(s.shape+(3,),np.uint8)
        for tag in self.tiles:
            with rasterio.open(TILES/f'{tag}_5cm_CC46.tif') as ds:
                c,r=(~ds.transform)*(x,y)
                valid=(c>=0)&(c<ds.width)&(r>=0)&(r<ds.height)
                if not valid.any():continue
                i=max(0,int(np.min(c[valid]))-3)
                j=max(0,int(np.min(r[valid]))-3)
                width=min(ds.width,int(np.max(c[valid]))+4)-i
                height=min(ds.height,int(np.max(r[valid]))+4)-j
                tile=np.moveaxis(ds.read([3,2,1],window=Window(i,j,width,height)),0,-1)
                im[valid]=cv2.remap(tile,(c-.5-i).astype('f'),(r-.5-j).astype('f'),
                                      cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)[valid]
        cv2.imwrite(str(self.folder/'ortho.png'),im)
        cv2.imwrite(str(self.folder/'vue.jpg'),cv2.resize(im[200:1000],(1800,300),interpolation=cv2.INTER_AREA))
        print(self.name,'photo',im.shape)
    def cloud(self):
        import laspy
        outlines=self.world([-22,self.L+22,self.L+22,-22],[-32,-32,32,32])
        x,y=CC46.transform(*outlines.T)
        chunks=[]
        for tag in self.tiles:
            with laspy.open(TILES/f'{tag}.laz') as src:
                for a in src.chunk_iterator(600000):
                    xx=np.asarray(a.x)
                    yy=np.asarray(a.y)
                    valid=(xx>x.min()-1)&(xx<x.max()+1)&(yy>y.min()-1)&(yy<y.max()+1)
                    if not valid.any():continue
                    s,t=self.local(*L93.transform(xx[valid],yy[valid]))
                    h=np.asarray(a.z)[valid]
                    rows=np.stack([s,t,h,a.intensity[valid],np.asarray(a.classification)[valid]],axis=1)
                    chunks.append(rows[(s>-22)&(s<self.L+22)&(np.abs(t)<32)])
        cloud=np.vstack(chunks).astype('f')
        np.save(self.folder/'lidar.npy',cloud)
        print(self.name,'points',len(cloud))
    def mask(self):
        return dict(type='Feature',geometry=geo.mapping(self.polygon),
                    properties=dict(id=self.id,pont=self.name,source='fpcpont.'+str(self.id)))

def frames():
    return [Frame(name) for name in SOURCES]

def mask():
    collection=dict(type='FeatureCollection',crs=CRS,features=[f.mask() for f in frames()])
    save(CACHE/'emprises-etude.geojson',collection)

if __name__=='__main__':
    footprint()
    mask()
    for f in frames():
        f.folder.mkdir(parents=True,exist_ok=True)
        print(f.name,f.corners,'L',f.L,'W',f.W,'erreur de contour',geo.Polygon(f.corners).hausdorff_distance(f.polygon))
        f.photo()
    for f in frames():f.cloud()


