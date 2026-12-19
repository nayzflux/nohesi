"""Primitives de construction métriques pour les compléments au LOD2."""
from collections import defaultdict
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
import shapely as sh
from shell import earcut
from prepare import save_npz,combine

def flat(g,z,down=False):
    for poly in sh.get_parts(sh.orient_polygons(g)):
        if poly.geom_type!='Polygon' or poly.area<.0001:continue
        rings=[np.asarray(r.coords,dtype=np.float64)[:-1,:2] for r in [poly.exterior,*poly.interiors]]
        coord=np.concatenate(rings)
        uv=np.ascontiguousarray(coord-coord.min(axis=0))
        end=np.cumsum([len(r) for r in rings],dtype=np.uint32)
        f=earcut.triangulate_float64(uv,end).reshape(-1,3).astype(np.int32)
        if not len(f):continue
        if down:f=f[:,::-1]
        yield np.column_stack((coord,np.full(len(coord),z))),f,uv

def edges(g):
    for poly in sh.get_parts(sh.orient_polygons(g)):
        if poly.geom_type!='Polygon':continue
        for ring in [poly.exterior,*poly.interiors]:
            p=np.asarray(ring.coords)[:,:2]
            for a,b in zip(p,p[1:]):
                if np.linalg.norm(a-b)>.001:yield a,b

class Builder:
    def __init__(self):
        self.parts=defaultdict(list)
        self.index=defaultdict(int)
        self.bid=0
        self.levels=0
        self.faces=[]
        self.v=[]
        self.uv=[]
        self.rgb=[]
        self.mats=[]
        self.bids=[]
        self.levs=[]
        self.surfaces=[]

    def begin(self,bid,levels=0):
        self.bid=int(bid)
        self.levels=int(levels)

    def push(self,mat,col,xyz,faces,uv):
        n=len(xyz)
        i=self.index[self.bid]
        self.index[self.bid]+=1
        self.parts[mat].append(dict(vertices=np.asarray(xyz,dtype=np.float64),faces=np.asarray(faces,dtype=np.int32),
            uv=np.asarray(uv,dtype=np.float32),color=np.broadcast_to(np.array(col,dtype=np.uint8),(n,3)),
            building_id=np.full(len(faces),self.bid,np.int32),surface_id=np.full(len(faces),i,np.int32),
            levels=np.full(n,self.levels,np.uint8),wall_size=np.broadcast_to(np.ptp(uv,axis=0).astype(np.float32),(n,2)),
            color_source=np.zeros(n,np.uint8)))

    def quad(self,points,mat,col):
        self.v.append(points)
        self.rgb.append(col)
        self.mats.append(mat)
        self.bids.append(self.bid)
        self.levs.append(self.levels)
        self.surfaces.append(self.index[self.bid])
        self.index[self.bid]+=1

    def wall(self,a,b,z0,z1,mat,col):
        if z1-z0<.0001:return
        self.quad(((a[0],a[1],z0),(b[0],b[1],z0),(b[0],b[1],z1),(a[0],a[1],z1)),mat,col)

    def horizontal(self,g,z,mat,col,down=False):
        for p,f,uv in flat(g,z,down):self.push(mat,col,p,f,uv)

    def extrusion(self,g,z0,z1,mat,col,cap=None):
        for a,b in edges(g):self.wall(a,b,z0,z1,mat,col)
        if cap:self.horizontal(g,z1,cap[0],cap[1])

    def flush_quads(self):
        if not self.v:return
        v=np.asarray(self.v,dtype=np.float64)
        mats=np.asarray(self.mats)
        ids=np.asarray(self.bids,dtype=np.int32)
        levels=np.asarray(self.levs,dtype=np.uint8)
        colors=np.asarray(self.rgb,dtype=np.uint8)
        surfaces=np.asarray(self.surfaces,dtype=np.int32)
        for mat in sorted(set(self.mats)):
            k=mats==mat
            p=v[k]
            w=np.linalg.norm(p[:,1]-p[:,0],axis=1)
            h=np.linalg.norm(p[:,3]-p[:,0],axis=1)
            sizes=np.column_stack((w,h)).astype(np.float32)
            uv=np.array([[[0,0],[1,0],[1,1],[0,1]]],np.float32)*sizes[:,None,:]
            faces=(4*np.arange(len(p),dtype=np.int32)[:,None,None]+np.array([[[0,1,2],[0,2,3]]],np.int32)).reshape(-1,3)
            self.parts[mat].append(dict(vertices=p.reshape(-1,3),faces=faces,uv=uv.reshape(-1,2),
                color=np.repeat(colors[k],4,axis=0),building_id=np.repeat(ids[k],2),
                surface_id=np.repeat(surfaces[k],2),levels=np.repeat(levels[k],4),
                wall_size=np.repeat(sizes,4,axis=0),color_source=np.zeros(len(p)*4,np.uint8)))
        self.v.clear();self.rgb.clear();self.mats.clear();self.bids.clear();self.levs.clear();self.surfaces.clear()

    def arrays(self):
        self.flush_quads()
        for mat,parts in self.parts.items():
            d=combine(parts)
            d['material']=np.array(mat)
            d['role']=np.array('barrier')
            p=d['vertices'];f=d['faces'];s=p[f[:,1:]]-p[f[:,:1]]
            bad=np.linalg.norm(np.cross(s[:,0],s[:,1]),axis=1)<1e-8
            if bad.any():
                for k in ('faces','building_id','surface_id'):d[k]=d[k][~bad]
                vert,idx=np.unique(d['faces'].ravel(),return_inverse=True)
                d['faces']=idx.astype(np.int32).reshape(-1,3)
                for k in ('vertices','uv','levels','color','color_source','wall_size'):d[k]=d[k][vert]
            if not np.isfinite(d['vertices']).all() or not np.isfinite(d['uv']).all():raise ValueError(mat)
            if len(d['faces']):yield mat,d

    def save(self,folder,tile):
        folder.mkdir(parents=True,exist_ok=True)
        counts={}
        for mat,d in self.arrays():
            save_npz(folder/(tile+'_'+mat+'.npz'),d,compress=True)
            counts[mat]=len(d['faces'])
        return counts

