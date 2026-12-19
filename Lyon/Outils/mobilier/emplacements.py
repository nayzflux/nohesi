"""Calage horizontal d'après PCRS et interprétation, vertical sur les faces livrées."""
from functools import lru_cache
import numpy as np
from pathlib import Path
import math, json,shapely as sh
from scipy.spatial import cKDTree
from survey import R, C, O, street, ground, dump
from volume import Scene
V=R/'Cache'/'voirie'
class Surface:
    def __init__(self):
        self.layers=[]
        for code in ('trottoirs','chaussees'):
            fname=V/'meshes'/(code+'.npz')
            with np.load(fname,allow_pickle=False)as f:
                pts=f['vertices'].copy()
                pts[:,:2]-=O
                triangles=pts[f['faces']]
            box=sh.box(triangles[:,:,0].min(axis=1),triangles[:,:,1].min(axis=1),
                       triangles[:,:,0].max(axis=1),triangles[:,:,1].max(axis=1))
            self.layers.append((code,triangles,sh.STRtree(box)))
        self.polys={}
        for code in ('chaussees','trottoirs','ouvertures'):
            src=V/(code+'.geojson')
            if not src.is_file():continue
            raw=json.loads(src.read_bytes())['features']
            self.polys[code]=sh.unary_union([sh.geometry.shape(r['geometry'])for r in raw])
            sh.prepare(self.polys[code])
    @lru_cache(maxsize=16384)
    def sample(self,x,y):
        pos=sh.Point(x,y)
        for code,tri,tree in self.layers:
            for i in tree.query(pos):
                a,b,c=tri[int(i)]
                u=b-a;v=c-a
                dx=x-a[0];dy=y-a[1]
                det=u[0]*v[1]-u[1]*v[0]
                if abs(det)<1e-10:continue
                l1=(dx*v[1]-dy*v[0])/det;l2=(u[0]*dy-u[1]*dx)/det
                if l1>=-1e-6 and l2>=-1e-6 and l1+l2<=1+1e-6:
                    return float(a[2]+l1*u[2]+l2*v[2]),code
        return float(ground(float(x),float(y))),'MNT'
    def z(self,x,y):return self.sample(float(x),float(y))[0]
class Site:
    def __init__(self):
        self.scene=Scene();self.land=Surface();self.items={}
    def place(self,name,x,y,bearing,kind,source,role='decor',z=None,info=None):
        if name in self.items:raise KeyError('Emplacement en double '+name)
        alt,base=self.land.sample(float(x),float(y))
        if z is None:z=alt
        point=np.array([O[0]+x,O[1]+y,z])
        self.items[name]=dict(type=kind,source=source,ancrage=base,E=float(point[0]),N=float(point[1]),H=float(z),az=float(bearing),role=role)
        if info is not None:self.items[name]['details']=info
        return self.scene.node(point,bearing,role)
    def pcrs(self,key,bearing,kind,role='barrier',info=None,rx=0.,ry=0.):
        name,gid,x,y,p=street()[key]
        meta=dict(couche=name,gid=gid)
        if p.get('dateleve'):meta['leve']=p['dateleve']
        if rx or ry:meta['correction']=[rx,ry]
        if info:meta.update(info)
        return self.place(key,x+rx,y+ry,bearing,kind,'Métropole de Lyon – '+name,role,info=meta)
    def save(self):
        dump(C/'implantation.json',dict(crs='EPSG:2154',z='IGN69',items=self.items))
        dump(C/'implantation.geojson',dict(type='FeatureCollection',crs=dict(type='name',properties=dict(name='EPSG:2154')),features=[
            dict(type='Feature',id=k,geometry=dict(type='Point',coordinates=[p['E'],p['N'],p['H']]),properties={'nom':k,**p}) for k,p in self.items.items()]))
        return self.scene.write()
if __name__=='__main__':
    s=Site()
    from panneaux import directions
    directions(s)
    for k,item in s.items.items():print(k,item['ancrage'],round(item['H'],2))
    for k,(name,gid,x,y,p) in street().items():
        if k[1]!='S' or math.hypot(x-(753 if x<900 else 1047),y-(183 if x<900 else 65))>74:continue
        print(k,x.round(2),y.round(2),s.land.sample(x,y))
    for i,j in [(1073.96,76.65),(1068.96,76.65),(1078.96,76.65),(1073.96,71.65),(1073.96,81.65)]: print(i,j,s.land.sample(i,j))

