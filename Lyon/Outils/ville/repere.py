"""Repère unique du jeu et codec de livraison. Toutes les mesures source restent en double."""
from pathlib import Path
import struct
import numpy as np
from pyproj import Transformer
from collecte import ROOT,C,D,RAF_SHA,validate
GAME=ROOT/'Jeu'/'Content'/'Territoire'
ORIGIN=np.array([843000.,6519000.,160.]) # Est, Nord Lambert 93, IGN69 (mètres)
AXES=np.array([1.,-1.,1.]) # Repère Unreal X est, Y sud, Z haut
def ue(positions): return (np.asarray(positions,dtype=np.float64)-ORIGIN)*AXES
def enu(xyz):return np.asarray(xyz)*AXES+ORIGIN
def unit(a):
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1.e-10)

class Geodesie:
    def __init__(self):
        raw=(D/'RAF20.tac').read_bytes()
        validate('RAF20.tac',raw)
        first,_,body=raw.partition(b'\n')
        w,e,s,n,dx,dy=map(float,first.split()[:6])
        self.raf=(w,n,dx,dy)
        z=np.fromstring(body.decode('ascii'),sep=' ')
        self.values=z[::2].reshape(1+round((n-s)/dy),1+round((e-w)/dx))
        self.wgs=Transformer.from_crs(4978,4979,always_xy=True)
        self.map=Transformer.from_crs(4326,2154,always_xy=True)
    def grid(self,lng,lat):
        w,n,dx,dy=self.raf
        i,f=np.divmod((lng-w)/dx,1.)
        j,g=np.divmod((n-lat)/dy,1.)
        i,j=i.astype(int),j.astype(int)
        h=self.values
        return (h[j,i]*(1-f)+h[j,i+1]*f)*(1-g)+(h[j+1,i]*(1-f)+h[j+1,i+1]*f)*g
    def absolute(self,p):
        lon,lat,h=self.wgs.transform(*p.T)
        e,n=self.map.transform(lon,lat)
        return np.stack([e,n,h-self.grid(lon,lat)],axis=1)
    def jacobian(self,c):
        q=c+np.r_[np.eye(3),-np.eye(3)]
        p=self.absolute(q)
        return .5*(p[:3]-p[3:])

def colors8(c):
    # Le flux GPU FColor du ProceduralMesh est un UNORM linéaire.
    x=np.arange(256,dtype=float)/255
    return np.int32(np.rint(np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)*255))[np.asarray(c,dtype=np.uint8)].astype('u1')
vfmt=np.dtype([('pos','<f4',(3,)),('uv','<f4',(2,)),('normal','i1',(4,)),('tangent','i1',(4,)),('color','u1',(4,))])
assert vfmt.itemsize==32
def publier(temp,path):
    import time
    for essai in range(10):
        try:return temp.replace(path)
        except PermissionError:
            if essai==9:raise
            time.sleep(min(.012*2**essai,1.))
def save(path,positions,faces,uv,normals,color=None,tangent=None,flip=None,texture=b'',linear=False,seed=None):
    """Ecrit RIV2 en mètres UE, faces extérieures en horaire dans un repère droit.
    Entrées positions, normales et tangentes déjà dans les axes du jeu.
    """
    assert np.isfinite(positions).all() and np.isfinite(uv).all() and np.isfinite(normals).all()
    if faces.size: assert np.min(faces)>=0 and np.max(faces)<len(positions)
    buf=np.zeros(len(positions),dtype=vfmt)
    buf['pos']=positions;buf['uv']=uv
    buf['normal'][:,:3]=np.rint(unit(normals)*127).astype('i1')
    if tangent is not None:
        buf['tangent'][:,:3]=np.rint(unit(tangent)*127).astype('i1')
    else:
        buf['tangent'][:,0]=127
    if flip is not None:buf['tangent'][:,3]=np.where(flip,-127,127)
    buf['color'][:]=255
    if color is not None:
        buf['color'][:,:3]=color if linear else colors8(color)
    if seed is not None:buf['color'][:,3]=seed
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.partial')
    with temp.open('wb') as f:
        f.write(struct.pack('<4sIII',b'RIV2',len(buf),int(faces.size),len(texture)))
        buf.tofile(f);np.asarray(faces,dtype='<u4',order='C').tofile(f)
        f.write(texture)
    publier(temp,path)
def readmesh(path):
    b=path.read_bytes()
    sig,v,i,t=struct.unpack_from('<4sIII',b)
    assert sig==b'RIV2' and len(b)==16+v*32+i*4+t
    return (np.frombuffer(b,dtype=vfmt,count=v,offset=16),
            np.frombuffer(b,dtype='<u4',count=i,offset=16+v*32).reshape(-1,3),b[-t:] if t else b'')


