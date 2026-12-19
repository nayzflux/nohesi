"""Visual QC only. Lambert-93 x/y offsets in metres, north at top."""
from acquisition import ROOT,DATA,CACHE
import cv2 as cv
import shapely as sh
import numpy as np
from pathlib import Path
import json,sys,functools,math
from shapely.geometry import shape,box,LineString

O=np.array([843000.,6519000.])
def shift(g,d=-O):
    return sh.transform(sh.force_2d(g),lambda p: p+d)

@functools.lru_cache(maxsize=32)
def load(name):
    for p in (DATA/(name+'.geojson'),CACHE/(name+'.geojson')):
        if p.exists():break
    j=json.loads(p.read_bytes())
    rows=[]
    for f in j['features']:
        b=f['geometry']
        try: q=shape(b)
        except ValueError:
            # Certaines géométries GeoServer alternent des sommets 2D et 3D.
            # Ici seules les abscisses et ordonnées sont utiles.
            def xy(c):
                if not c:return c
                if isinstance(c[0],(int,float)):return c[:2]
                return [xy(e) for e in c]
            q=shape({'type':b['type'],'coordinates':xy(b['coordinates'])})
        rows.append((shift(q),f['properties']))
    return rows

@functools.lru_cache(maxsize=32)
def src(name):
    return sh.STRtree([g for g,_ in load(name)])

def in_box(name,b):
    rows=load(name)
    return [rows[i] for i in sorted(src(name).query(b,predicate='intersects'))]

def components(g):
    if g is None or g.is_empty: return
    if hasattr(g,'geoms'):
        for h in g.geoms:yield from components(h)
    else:
        yield g

class Map:
    def __init__(self,bounds,r=3,white=False):
        self.x0,self.y0,self.x1,self.y1=bounds
        self.r=r;self.h=round((self.y1-self.y0)*r);self.w=round((self.x1-self.x0)*r)
        self.image=np.zeros((self.h,self.w,3),np.uint8)+(244 if white else 23)
        self.box=box(*bounds)
        self.center=np.array([self.x0,self.y1])
    def img(self,points):
        return np.round((np.asarray(points)-self.center)*[self.r,-self.r]).astype(np.int32)
    def dot(self,p,color,radius=2):
        cv.circle(self.image,tuple(self.img(p)),radius,color,-1,cv.LINE_AA)
    def text(self,p,t,color=(210,210,210),size=.36):
        px=tuple(self.img(p));cv.putText(self.image,t,px,cv.FONT_HERSHEY_SIMPLEX,size,(10,10,10),3,cv.LINE_AA)
        cv.putText(self.image,t,px,cv.FONT_HERSHEY_SIMPLEX,size,color,1,cv.LINE_AA)
    def draw(self,g,color,w=1,opacity=1,fill=False):
        if not self.box.intersects(g):return
        img=self.image if opacity==1 else self.image.copy()
        for line in components(g):
            if line.geom_type=='Point':
                cv.circle(img,tuple(self.img(line.coords[0])),w,color,-1,cv.LINE_AA);continue
            if line.geom_type=='Polygon':
                pts=[self.img(r.coords) for r in [line.exterior,*line.interiors]]
                if fill:cv.fillPoly(img,pts,color,cv.LINE_AA)
                else:cv.polylines(img,pts,True,color,w,cv.LINE_AA)
            else:cv.polylines(img,[self.img(line.coords)],False,color,w,cv.LINE_AA)
        if opacity!=1:cv.addWeighted(self.image,1-opacity,img,opacity,0,self.image)
    def layer(self,name,*args,**kw):
        for g,_ in in_box(name,self.box):self.draw(g,*args,**kw)
    def ortho(self,opacity=1):
        import rasterio
        from rasterio.windows import from_bounds
        with rasterio.open(ROOT/'Cache/releves/ortho.tif') as ds:
            crop=from_bounds(*(np.asarray(self.box.bounds)+np.tile(O,2)),ds.transform)
            rgb=ds.read([3,2,1],window=crop,out_shape=(3,self.h,self.w),boundless=True,resampling=rasterio.enums.Resampling.bilinear)
            self.image=np.ascontiguousarray((rgb.transpose(1,2,0)*opacity).astype(np.uint8))
    def grid(self,step=25):
        for x in range(math.ceil(self.x0/step)*step,math.ceil(self.x1),step):
            for y in range(math.ceil(self.y0/step)*step,math.ceil(self.y1),step):
                self.dot((x,y),(150,150,150),1)
                if self.r*step>=90 or x%(step*2)==y%(step*2)==0:
                    self.text((x,y),f"{x},{y}",(180,230,200))
    def save(self,name,quality=95):
        cv.imwrite(str(CACHE/name),self.image,[cv.IMWRITE_JPEG_QUALITY,quality])

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extent",type=int,nargs=4,default=[-560,-90,350,330]);parser.add_argument("--ratio",type=float,default=2)
    parser.add_argument("--grid",type=int,default=50)
    parser.add_argument("--out",default="diagnostic.png")
    parser.add_argument("--layers",default="afpb")
    a=parser.parse_args()
    m=Map(a.extent,a.ratio)
    if 'o' in a.layers:m.ortho(.82)
    if 'w' in a.layers:m.layer('fpcplandeau',(100,55,34),fill=True)
    if 'i' in a.layers:m.layer('fpcilot',(100,100,115),fill=False)
    if 'd' in a.layers:m.layer('facadepcrs',(118,100,87),1)
    if 'a' in a.layers:
        for g,p in in_box('pvochausseetrottoir',m.box):
            if not p['largeurchaussee']:continue
            m.draw(g,(95,55,60) if not p['nombrevoies'] else (65,88,64),max(1,round(a.ratio*p['largeurchaussee'])))
    if 'r' in a.layers:m.layer('railpcrs',(80,25,196),1)
    if 't' in a.layers:m.layer('fpclignerupture',(80,25,196),1)
    if 'p' in a.layers:
        for g,p in in_box('limitevoiriepcrs',m.box):
            m.draw(g,(70,190,228) if (p['dateleve'] or '0')<'2024' else (140,14,255),1)
    if 'f' in a.layers:m.layer('fpcbordchaussee',(241,164,45),1)
    if 'b' in a.layers:m.layer('fpcpont',(249,255,255),2)
    if 's' in a.layers:
        for g,p in in_box('pvochausseetrottoir',m.box):
            m.draw(g,(237,243,235),1)
            m.text(g.centroid.coords[0],str(p['gid']))
    if 'c' in a.layers:m.layer('pvoamenagementcyclable',(65,209,55),1)
    if 'h' in a.layers:
        for g,p in in_box('fpcpointcotesol',m.box):
            m.text(g.coords[0],str(p['altitude']),(190,225,249),.40)
    if a.grid>0:m.grid(a.grid)
    m.save(a.out)

