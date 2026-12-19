"""Primitives de maillage en mètres, repère local orienté est/nord/haut."""
from nuage import *
from collections import defaultdict
from functools import lru_cache

Z=np.array([0.,0.,1.])
def z3(xy,h):
    a=np.asarray(xy)[...,:2]
    return np.concatenate([a,np.broadcast_to(np.asarray(h),a.shape[:-1])[...,None]],axis=-1)
def unit(v):
    return np.asarray(v)/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1.e-12)
def chain(v):
    return np.cumsum(np.r_[0.,np.linalg.norm(np.diff(v[:,:2],axis=0),axis=1)])
def sample(v,t):
    v=np.asarray(v)
    q=chain(v)
    return np.stack([np.interp(t,q,a) for a in v.T],axis=-1)
def terms(v,step):
    q=chain(v)
    return np.r_[0.,np.concatenate([np.linspace(a,b,max(int(np.ceil((b-a)/step)),1)+1)[1:] for a,b in zip(q[:-1],q[1:])])]
def refine(v,step=1.):
    return sample(v,terms(v,step))
def cut(v,start,end):
    q=chain(v)
    return sample(v,np.r_[start,q[(q>start+1e-4)&(q<end-1e-4)],end])
def strip_indices(n,m):
    r=np.arange(n*m).reshape(n,m)[:-1,:-1].ravel()
    return np.concatenate([r[:,None]+[0,m,m+1],r[:,None]+[0,m+1,1]])
def triangles(geom):
    # Chaque triangle reprend exactement les sommets XY(Z) de la géométrie.
    parts=sh.get_parts(sh.constrained_delaunay_triangles(geom))
    coords=sh.get_coordinates(parts,include_z=sh.get_coordinate_dimension(geom)==3)
    return coords.reshape(len(parts),4,coords.shape[1])[:,:3]

class Meshes:
    def __init__(self):
        self.items=defaultdict(list)
    def mesh(self,mat,role,v,f,col,uv=None,direction=None):
        v=np.asarray(v,dtype='f8').reshape(-1,3)
        f=np.asarray(f,dtype='i4').reshape(-1,3)
        if not len(f):return
        colour=np.broadcast_to(np.asarray(col),v.shape).clip(0,255).astype('u1')
        if uv is not None:uv=np.asarray(uv,dtype='f4').reshape(len(v),2)
        assert np.isfinite(v).all() and (uv is None or np.isfinite(uv).all())
        if direction is not None:
            e=v[f[:,1:]]-v[f[:,:1]]
            invert=(np.cross(e[:,0],e[:,1])*direction).sum(axis=1)<0
            f=f.copy()
            f[invert]=f[invert][:,::-1]
        self.items[mat,role].append((v,f,colour,uv))
    def tri(self,mat,role,t,col,direction=Z,uv=None):
        t=np.asarray(t,dtype='f8').reshape(-1,3,3)
        f=np.arange(3*len(t)).reshape(-1,3)
        self.mesh(mat,role,t,f,col,uv,direction)
    def loft(self,mat,role,a,b,col,direction=Z):
        a,b=np.asarray(a),np.asarray(b)
        assert a.shape==b.shape and a.ndim==2
        d=np.asarray(direction) if direction is not None else None
        if d is not None and d.ndim==2:d=np.tile(d,(2,1))
        self.mesh(mat,role,np.stack([a,b],axis=1),strip_indices(len(a),2),col,direction=d)
    def quad(self,mat,role,a,b,c,d,col,direction):
        self.mesh(mat,role,[a,b,c,d],[[0,1,2],[0,2,3]],col,direction=direction)
    def plane(self,mat,role,geom,col,height=None):
        t=triangles(geom)
        if not len(t):return
        if height is not None:
            h=height(t[...,:2]) if callable(height) else height
            t=z3(t,h)
        self.tri(mat,role,t,col)
    def export(self,folder=OUT/'meshes'):
        folder.mkdir(parents=True,exist_ok=True)
        counts={}
        for (mat,role),pieces in self.items.items():
            first=np.cumsum([0]+[len(v) for v,f,c,uv in pieces[:-1]])
            args=dict(material=np.array(mat),role=np.array(role))
            if pieces[0][3] is not None:
                args['uv']=np.concatenate([uv for v,f,c,uv in pieces])
            v=np.concatenate([v for v,f,c,uv in pieces])+[*XY,0.]
            f=np.concatenate([f+np.int32(n) for n,(v,f,c,uv) in zip(first,pieces)])
            c=np.concatenate([c for v,f,c,uv in pieces])
            edge=v[f[:,1:]]-v[f[:,:1]]
            area2=np.linalg.norm(np.cross(edge[:,0],edge[:,1]),axis=1)
            f=f[area2>2e-6]
            # Ne pas conserver d'orphelins issus de triangles réduits à une arête.
            use=np.zeros(len(v),bool);use[f]=True
            if not np.all(use):
                v=v[use];c=c[use]
                f=np.cumsum(use,dtype=np.int32)[f]-1
                if 'uv' in args:args['uv']=args['uv'][use]
            assert len(v) and len(f) and f.dtype==np.int32
            assert np.isfinite(v).all() and v[:,2].min()>120 and v[:,2].max()<210
            name=f'{mat}_{role}'
            dst=folder/f'{name}.npz'
            tmp=dst.with_suffix('.partial')
            with tmp.open('wb') as out:
                np.savez_compressed(out,vertices=v,faces=f,color=c,**args)
            tmp.replace(dst)
            counts[name]=dict(vertices=len(v),triangles=len(f),degenerate=int(len(area2)-len(f)))
            print(name,counts[name],flush=True)
        return counts

def write_geom(geom,name,props=None):
    assert geom.is_valid
    geometries=[g for g in sh.get_parts(geom) if g.area>1e-5 and g.geom_type=='Polygon']
    assert geometries
    features=[dict(type='Feature',geometry=mapping(absolute(g)),properties=props or {}) for g in geometries]
    data=dict(type='FeatureCollection',crs=dict(type='name',properties=dict(name='EPSG:2154')),features=features)
    dst=OUT/f'{name}.geojson'
    tmp=dst.with_suffix('.partial')
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    tmp.replace(dst)
