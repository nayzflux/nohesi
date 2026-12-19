"""Petites primitives métriques, en repère direct (+X avant, +Y gauche, +Z haut)."""
from __future__ import annotations
from collections import defaultdict
from pathlib import Path
from math import sin, cos, pi
import numpy as np

def vec(v):
    return np.asarray(v, dtype=np.float64)

def norm(v):
    return np.linalg.norm(v, axis=-1, keepdims=True)

def unit(v):
    return vec(v)/np.maximum(norm(v), 1.e-14)

def mix(a, b, t):
    return a*(1.-t)+b*t

def lerp(pts, t):
    return np.interp(t, [p[0] for p in pts], [p[1] for p in pts])

def rng(a,b,n):
    return np.linspace(a,b,n+1)

def col(v):
    if isinstance(v,str): return tuple(bytes.fromhex(v.lstrip('#')))
    return v

def rounded(x0,y0,x1,y1,r,k=2):
    """Contour d’un rectangle à rayons tangents, approche polygonale."""
    r=min(abs(x1-x0)*.495,abs(y1-y0)*.495,r)
    a,b=sorted((x0,x1));c,d=sorted((y0,y1))
    return [(x+cos(t)*r,y+sin(t)*r) for i,(x,y) in enumerate(((b-r,d-r),(a+r,d-r),(a+r,c+r),(b-r,c+r))) for t in rng(i*pi/2,(i+1)*pi/2,k)]

class Mesh:
    def __init__(self):
        self.parts=defaultdict(list)
        self.groups=defaultdict(int)
        self.group="A"
        self.wheel_id=0

    def push(self,mat,color,verts,faces,front=None,normals=None):
        p=vec(verts).reshape(-1,3)
        f=np.asarray(faces,dtype=np.int32).reshape(-1,3)
        cs=np.broadcast_to(np.array(col(color),dtype=np.uint8),(len(p),3))
        v=p[f]
        N=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
        ok=(norm(N)[:,0]>1.e-10)
        if not ok.any():return
        f=f[ok]; N=N[ok]
        if front is not None:
            hint=vec(front)
            if hint.ndim>1: hint=hint[ok]
            neg=(hint*N).sum(-1)<0
            f[neg]=f[neg][:,[0,2,1]]
            N[neg]*=-1
        verts_norm=np.zeros_like(p)
        for corner in range(3):
            np.add.at(verts_norm, f[:,corner], unit(N))
        if normals is not None:
            given=vec(normals).reshape(-1,3)
            assert len(given)==len(p)
            verts_norm=np.where(norm(given)>1e-10,given,verts_norm)
        vert_ids,corner_ids=np.unique(f,return_inverse=True)
        self.parts[mat].append((p[vert_ids],corner_ids.reshape(-1,3).astype('<i4'),cs[vert_ids],unit(verts_norm[vert_ids]),
                                np.full(len(vert_ids),self.wheel_id,dtype=np.uint8)))
        self.groups[self.group]+=len(f)

    def grid(self,mat,color,grid,front=None,normals=None,loop=False):
        g=vec(grid);rows,cols=g.shape[:2]
        ix=np.arange(rows*cols).reshape(rows,cols)
        if loop: ix=np.concatenate([ix,ix[:,:1]],1)
        a,b,c,d=ix[:-1,:-1],ix[:-1,1:],ix[1:,1:],ix[1:,:-1]
        f=np.stack([a,b,c,a,c,d],-1).reshape(-1,3)
        if callable(front):
            hints=vec([front(p,q) for p,q in zip(range(rows-1),[cols]*rows)])
            front=np.repeat(hints,2*(ix.shape[1]-1),axis=0)
        self.push(mat,color,g,f,front,normals)

    def sheet(self,mat,color,f,a,b,front):
        self.grid(mat,color,[[f(x,y) for x in a] for y in b],front)

    def poly(self,mat,color,pts,front):
        self.push(mat,color,pts,[(0,i,i+1) for i in range(1,len(pts)-1)],front)

    def panel(self,mat,color,outline,mapper,front):
        q=vec(outline)
        points=[mapper(*p) for p in q]+[mapper(*q.mean(0))]
        self.push(mat,color,points,[(len(q),i,(i+1)%len(q)) for i in range(len(q))],front)

    def line(self,mat,color,pts,width,front,closed=False):
        p=vec(pts)
        if len(p)<2: return
        tang=np.roll(p,-1,0)-np.roll(p,1,0)
        if not closed: tang[0]=p[1]-p[0]; tang[-1]=p[-1]-p[-2]
        off=.5*width*unit(np.cross(front,tang))
        self.grid(mat,color,[p-off,p+off],front,loop=closed)

    def box(self,mat,color,c,size,tilt=0,spin=0):
        """Bloc orienté avec normales séparées sur les arêtes."""
        h=vec(size)*.5
        R=np.array([[cos(tilt),0,sin(tilt)],[0,1,0],[-sin(tilt),0,cos(tilt)]])
        Z=np.array([[cos(spin),-sin(spin),0],[sin(spin),cos(spin),0],[0,0,1]])
        A=Z@R
        faces=[];normals=[];verts=[]
        for i in range(3):
            j,k=(i+1)%3,(i+2)%3
            for sign in (-1,1):
                a=len(verts)
                for sj,sk in ((-1,-1),(1,-1),(1,1),(-1,1)):
                    loc=np.zeros(3); loc[i],loc[j],loc[k]=sign,sj,sk
                    verts.append(c+A@(h*loc))
                faces.extend([[a,a+1,a+2],[a,a+2,a+3]])
                normals.extend([sign*A[:,i]]*2)
        self.push(mat,color,verts,faces,normals)

    def tube(self,mat,color,a,b,r,n=6,caps=True):
        p,q=vec(a),vec(b)
        w=unit(q-p)
        u=unit(np.cross(w,[1,0,0] if abs(w[0])<.8 else [0,1,0]))
        v=np.cross(w,u)
        ring=vec([u*cos(t)+v*sin(t) for t in np.arange(n)*2*pi/n])
        self.grid(mat,color,[p+r*ring,q+r*ring],normals=[ring,ring],loop=True)
        if caps:
            self.poly(mat,color,p+r*ring,-w)
            self.poly(mat,color,q+r*ring,w)

    def assemble(self):
        flat={}
        for m,blocks in sorted(self.parts.items()):
            v,f,c,n,w=zip(*blocks)
            offset=np.cumsum([0]+[len(p) for p in v[:-1]])
            flat[m]=dict(vertices=np.concatenate(v,dtype='<f8'),faces=np.concatenate([ff+ofs for ff,ofs in zip(f,offset)]).astype('<i4'),color=np.concatenate(c).astype('u1'),normals=np.concatenate(n).astype('<f4'),roue=np.concatenate(w))
        return flat

    def export(self,folder):
        folder=Path(folder)
        folder.mkdir(parents=True,exist_ok=True)
        flat=self.assemble()
        verts=np.vstack([q['vertices'] for q in flat.values()])
        lo,hi=verts.min(0),verts.max(0)
        offset=(lo+hi)*.5;offset[2]=lo[2]
        for name,pack in flat.items():
            pack['vertices']-=offset
            path=folder/(name+'.npz')
            tmp=folder/(name+'.npz.building')
            with tmp.open('wb') as stream:
                np.savez_compressed(stream,material=np.array(name),role=np.array('decor'),**pack)
            tmp.replace(path)
        return hi-lo,offset,sorted(flat),sum(len(p['faces']) for p in flat.values())

