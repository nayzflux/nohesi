"""Petites primitives en mètres, repère longitudinal du pont.

Axes droits (S,T,Z). Les triplets de sommets sont antihoraires depuis l'extérieur.
La conversion Lambert 93 intervient une seule fois à l'export, en double précision.
"""
from pathlib import Path
import numpy as np
from level import Surface,lift,CACHE

D=Surface()
MESHES=CACHE/'meshes'
PARTS={}

def xyz(s,t,h):
    return np.stack(np.broadcast_arrays(s,t,h),axis=-1)

def deck(s,t,side=0,z=0):
    return xyz(s,t,D.height(s,t,side)+z)

def mesh(mat,role):
    key=(mat,role)
    if key not in PARTS:PARTS[key]=Part(mat,role)
    return PARTS[key]

class Part:
    def __init__(self,material,role):
        self.material=material
        self.role=role
        self.points=[]
        self.faces=[]
        self.colors=[]
        self.n=0

    def add(self,v,f,color,flip=False):
        v=np.asarray(v,dtype='float64').reshape(-1,3)
        f=np.asarray(f,dtype='int32').reshape(-1,3)
        c=np.asarray(color)
        if c.ndim==1:c=np.broadcast_to(c,v.shape)
        if flip:f=f[:,::-1]
        self.points.append(v)
        self.faces.append(f+self.n)
        self.colors.append(c.reshape(-1,3))
        self.n+=len(v)

    def quad(self,a,b,c,d,color,flip=False):
        self.add([a,b,c,d],[[0,1,2],[0,2,3]],color,flip)

    def grid(self,v,color,flip=False):
        v=np.asarray(v)
        ni,nj=v.shape[:2]
        n=np.arange(ni*nj,dtype='i').reshape(ni,nj)[:-1,:-1].ravel()
        f=np.vstack([np.column_stack([n,n+nj,n+nj+1]),np.column_stack([n,n+nj+1,n+1])])
        self.add(v,f,color,flip)

    def box(self,mid,dims,color,axes=None):
        # Indices distincts par face pour les arêtes vives.
        p=BOX_V*np.asarray(dims)
        if axes is not None:p=p@np.asarray(axes)
        self.add(p+np.asarray(mid),BOX_F,color)

    def export(self):
        points=np.vstack(self.points)
        colors=np.rint(np.vstack(self.colors)).clip(0,255).astype('uint8')
        faces=np.vstack(self.faces)
        assert len(points)==len(colors) and np.isfinite(points).all()
        assert faces.min()>=0 and faces.max()<len(points)
        v=points[faces]
        a=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
        area=np.linalg.norm(a,axis=1)*.5
        if area.min()<1.e-9:raise ValueError((self.material,self.role,v[area.argmin()],area.min()))
        if self.role in ('road','ground','decal') and a[:,2].min()<=0:
            raise ValueError(('winding',self.material,self.role,v[np.argmin(a[:,2])]))
        name=f'guillotiere_{self.material}_{self.role}.npz'
        path=MESHES/name
        tmp=path.with_suffix('.tmp')
        with tmp.open('wb') as out:
            np.savez_compressed(out,vertices=lift(*points.T),faces=faces,color=colors,
                                material=np.array(self.material),role=np.array(self.role))
        tmp.replace(path)
        print(name,len(points),len(faces))
        return dict(vertices=len(points),triangles=len(faces),surface=float(area.sum()))

BOX_P=np.array([[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],
                [-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]],float)*.5
BOX_V=BOX_P[np.array([[0,3,2,1],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]])].reshape(-1,3)
BOX_F=np.vstack([np.array([[0,1,2],[0,2,3]])+4*i for i in range(6)])

def norm(p):
    p=np.asarray(p,dtype=float)
    return p/np.linalg.norm(p,axis=-1,keepdims=True)

def lathe(part,points,radii,color,n=12,caps=True):
    """Tube suivant une courbe gauche, sans raccord à rayon nul."""
    p=np.asarray(points,float)
    tangent=norm(np.gradient(p,axis=0))
    initial=np.eye(3)[np.argmin(np.max(np.abs(tangent),axis=0))]
    r=norm(np.cross(tangent,initial))
    v=np.cross(tangent,r)
    phi=np.linspace(0,np.pi*2,n+1)
    circles=np.cos(phi)[None,:,None]*r[:,None,:]+np.sin(phi)[None,:,None]*v[:,None,:]
    scales=np.broadcast_to(np.asarray(radii),(len(p),))
    shell=p[:,None,:]+circles*scales[:,None,None]
    part.grid(shell,color,True)
    if caps:
        fan=np.array([[0,i,i+1] for i in range(1,n-1)])
        for k in (0,-1):part.add(shell[k,:-1],fan,color,k==0)

def pole(part,s,t,z,profile,color,n=16,caps=True):
    profile=np.asarray(profile,float)
    lathe(part,xyz(s,t,z+profile[:,0]),profile[:,1],color,n,caps)

def along(part,s,t,h,w,d,color):
    """Longrine variable en altitude. Largeur w suivant T, hauteur d suivant Z."""
    pp=np.stack([xyz(s,t+dt*w*.5,h+dz*d*.5) for dt,dz in [(-1,-1),(1,-1),(1,1),(-1,1)]],axis=1)
    for k in range(4):part.grid(pp[:,[k,(k+1)%4]],color,True)
    part.quad(*pp[0],color,True)
    part.quad(*pp[-1],color)

def export():
    MESHES.mkdir(parents=True,exist_ok=True)
    return {f'{m}_{r}':p.export() for (m,r),p in PARTS.items()}
