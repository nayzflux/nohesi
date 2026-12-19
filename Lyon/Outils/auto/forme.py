"""Petites primitives de surfaces paramétriques. Repère direct, unités SI."""
from __future__ import annotations
from pathlib import Path
from collections import defaultdict
import io, json
from math import *
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation

BASE=Path(__file__).resolve().parents[2]
CACHE=BASE/"Cache"/"auto"
BRIDGE="Lyon • Atelier automobile"
X,Y,Z=np.eye(3)
a=np.array
lin=np.linspace
TAU=2*pi
styles={}
styling={}
parts=defaultdict(list)
active="body"
glaces={}

def glace(nom,centre,dimensions,axes):
    # La surface et son repère sont exportés ensemble pour les caméras Unreal.
    glaces[nom]={"centre":centre.tolist(),"u":axes[:,0].tolist(),"haut":axes[:,1].tolist(),"largeur":dimensions[0],"hauteur":dimensions[1]}
    block("mirror",centre,dimensions,.015 if nom=="centre" else .040,.001 if nom=="centre" else .002,axes,6)

def group(g):
    global active
    active=g

def style(name,mat,c):
    if isinstance(c,str): c=tuple(bytes.fromhex(c.removeprefix("#")))
    styles[name]=(mat,c)
    return name

def register():
    # Valeurs sRGB sous éclairage neutre. L'éclairage et les reflets restent dynamiques.
    for name,mat,h in [
        ("ocean","carpaint","0e6071"),("edge","carpaint","1d7481"),("sea","carpaint","124e5e"),
        ("glass","glass","688997"),("privacy","glass","375c68"),
        ("brushed","metal","a7b3b8"),("silver","metal","cdd8dd"),("bright","metal","ebeff1"),
        ("mirror","metal","b0c1cb"),("bronze","metal","ad8260"),("graphite","metal","686e73"),
        ("disc","metal","878784"),("rim","metal","b6bfc4"),("blade","blackmetal","343d43"),
        ("carbon","blackmetal","1d252b"),("piano","blackmetal","111820"),("gunmetal","blackmetal","49525a"),
        ("shadow","plastic","080e12"),("grille","plastic","11141a"),("rubber","rubber","1e2022"),
        ("tread","rubber","282a2d"),("seal","rubber","16181c"),("charcoal","rubber","2a3036"),
        ("brake","carpaint","ba3e2d"),("coral","plastic","bc3024"),("garnet","plastic","691b1c"),
        ("amber","plastic","e3862b"),("optic","blackmetal","213549"),("lens","metal","6593ae"),
        ("rear","redlight","ef2010"),("lamp","light","daf2ff"),("dimled","screen","97d4de"),
        ("cabin","plastic","22272c"),("dash","fabric","222930"),("leather","fabric","343b43"),
        ("saddle","fabric","8f4f33"),("umber","fabric","6d3926"),("sienna","fabric","a7653f"),
        ("wool","fabric","53565a"),("linen","fabric","c19575"),("carpet","fabric","14191d"),
        ("screen","screen","081921"),("screen2","screen","132932"),("display","screen","75dedd"),
        ("digit","screen","dfecf2"),("warn","screen","ff9260"),("glow","screen","2d8993")
    ]: style(name,mat,h)
register()

def norm(q):
    return q/np.maximum(np.linalg.norm(q,axis=-1,keepdims=True),1e-14)
def unit(q):
    q=np.asarray(q,dtype=float)
    return q/max(1e-14,np.linalg.norm(q))
def clip(x,low=0,high=1):return min(high,max(low,x))
def smooth(x):
    t=clip(x)
    return t*t*(3-2*t)
def gauss(x,c,w):return exp(-((x-c)/w)**2)
def knots(*pairs):
    x,y=zip(*pairs)
    f=PchipInterpolator(x,y,extrapolate=True)
    return lambda v: float(f(clip(v,x[0],x[-1])))
def line_curve(path,steps=4,loop=False):
    """Catmull-Rom interpolant for decorative mouldings."""
    p=np.asarray(path,float)
    if loop:p=np.vstack([p[-1:],p,p[:2]])
    else:p=np.vstack([p[:1],p,p[-1:]])
    t=lin(0,1,steps,endpoint=False)[None,:,None]
    aa,bb,cc,dd=[p[j:j+len(p)-3,None,:] for j in range(4)]
    q=.5*((2*bb)+(-aa+cc)*t+(2*aa-5*bb+4*cc-dd)*t*t+(-aa+3*bb-3*cc+dd)*t*t*t)
    return np.vstack([q.reshape(-1,p.shape[1]),p[-2:]])

def emit(style,vert,face,facing=None):
    v=np.ascontiguousarray(vert,dtype=np.float64).reshape(-1,3)
    f=np.array(face,dtype=np.int32,copy=True).reshape(-1,3)
    mat,rgb=styles[style] if isinstance(style,str) else style
    cf=np.asarray(rgb,np.uint8)
    if cf.ndim==1:cf=np.broadcast_to(cf,v.shape)
    else:cf=cf.reshape(-1,3)
    n=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
    if facing is not None:
        if callable(facing): vec=facing(v[f].mean(axis=1))
        else: vec=np.asarray(facing)
        inv=(n*vec).sum(axis=-1)<0
        f[inv]=f[inv,::-1]
    mask=np.linalg.norm(n,axis=1)>1.e-10
    f=f[mask]
    if len(f):
        used,idx=np.unique(f.ravel(),return_inverse=True)
        parts[(active,mat)].append((v[used],idx.reshape(-1,3).astype(np.int32),cf[used].copy()))

def grid(style,pts,facing=None,wrapu=False,wrapv=False,reverse=False):
    p=np.array(pts,float)
    rows,cols,_=p.shape
    ix=np.arange(rows*cols).reshape(rows,cols)
    if wrapu:ix=np.vstack([ix,ix[0]])
    if wrapv:ix=np.hstack([ix,ix[:,:1]])
    aa,bb,cc,dd=[q.ravel() for q in (ix[:-1,:-1],ix[1:,:-1],ix[1:,1:],ix[:-1,1:])]
    f=np.vstack([np.column_stack([aa,bb,cc]),np.column_stack([aa,cc,dd])])
    if reverse:f=f[:,::-1]
    emit(style,p,f,facing)

def surface(style,fn,us,vs,facing=None,**kw):
    grid(style,[[fn(u,v) for v in vs] for u in us],facing,**kw)

def panel(style,pts,facing=None):
    p=np.array(pts,float)
    emit(style,p,[(0,i,i+1) for i in range(1,len(p)-1)],facing)

def axes(axis):
    n=unit(axis)
    ref=Z if abs(n[2])<.9 else Y
    u=unit(np.cross(ref,n))
    v=np.cross(n,u)
    return u,v,n

def ring(path,style,face=None):
    p=np.asarray(path)
    panel(style,p,face)

def tube(style,path,r,n=7,caps=True,closed=False):
    p=np.asarray(path,dtype=float)
    mask=np.r_[True,np.linalg.norm(np.diff(p,axis=0),axis=1)>1.e-8]
    rr=np.broadcast_to(np.array(r,float).reshape(-1),(len(p),))[mask]
    p=p[mask]
    if len(p)<2:return
    if np.linalg.norm(p[0]-p[-1])<1e-8:
        p=p[:-1]
        rr=rr[:-1]
        closed=True
    seg=norm(np.roll(p,-1,axis=0)-p)
    ts=norm(seg+np.roll(seg,1,axis=0))
    if not closed:ts[0]=seg[0];ts[-1]=seg[-2]
    u,v,_=axes(ts[0])
    uu=[]
    for t in ts:
        u=unit(u-t*np.dot(t,u))
        if np.linalg.norm(u)<.1:u=axes(t)[0]
        uu.append(u)
    uu=np.array(uu)
    vv=np.cross(ts,uu)
    angles=lin(0,TAU,n,endpoint=False)[None,:,None]
    q=p[:,None]+(uu[:,None]*np.cos(angles)+vv[:,None]*np.sin(angles))*rr[:,None,None]
    grid(style,q,wrapu=closed,wrapv=True,reverse=True)
    if caps and not closed:
        panel(style,q[0],-ts[0])
        panel(style,q[-1], ts[-1])

def lathe(style,center,axis,profile,n=36,angle=(0,TAU),basis=None,reverse=False):
    """axial position, radius; increasing axial position at constant radius gives external shell."""
    c=np.array(center,float); d=unit(axis)
    u,v,_=axes(d)
    if basis is not None:
        u=unit(basis);v=np.cross(d,u)
    full=abs(angle[1]-angle[0]-TAU)<1e-7
    t=lin(*angle,n,endpoint=not full)
    e=np.cos(t)[:,None]*u+np.sin(t)[:,None]*v
    grid(style,[c+a*d+r*e for a,r in profile],wrapv=full,reverse=not reverse)

def cyl(style,c,axis,r,h,n=24,bev=0,caps=True):
    c=np.array(c,float)
    u,v,d=axes(axis)
    b=min(h*.49,r*.48,bev)
    profile=[(-h/2,r),(h/2,r)] if b<=0 else [(-h/2,r-b),(-h/2+b,r),(h/2-b,r),(h/2,r-b)]
    lathe(style,c,d,profile,n)
    if caps:
        t=lin(0,TAU,n,endpoint=False)
        q=(np.cos(t)[:,None]*u+np.sin(t)[:,None]*v)*(r-b)
        for s in (-1,1):panel(style,c+s*d*(h*.5)+q,s*d)

def ellipsoid(style,c,r,n=18,m=9,R=None):
    c=np.asarray(c,float)
    t=lin(0,TAU,n,endpoint=False)
    v=lin(-pi/2,pi/2,m+1)
    p=np.stack([np.cos(v)[:,None]*np.cos(t),np.cos(v)[:,None]*np.sin(t),np.sin(v)[:,None]*np.ones_like(t)],-1)*r
    if R is not None:p=p@np.asarray(R).T
    grid(style,p+c,lambda q:q-c,wrapv=True)

def rounded_path(w,h,r,k=4):
    x=w/2;y=h/2
    r=min(x*.996,y*.996,r)
    if r<1.e-7:return np.array([(x,y),(-x,y),(-x,-y),(x,-y)])
    return np.array([(xx+r*cos(t),yy+r*sin(t)) for j,(xx,yy) in enumerate([(x-r,y-r),(-x+r,y-r),(-x+r,-y+r),(x-r,-y+r)]) for t in lin(j*pi/2,(j+1)*pi/2,k)])

def extrusion(style,contour,axis,depth,bevel=0,front=True,back=True):
    p=np.array(contour,float)
    c=np.mean(p,axis=0)
    d=unit(axis)
    b=min(depth*.49,bevel)
    offset=c-p
    if b>0:
        q=p+norm(offset)*b
        loops=[q-d*depth*.5,p-d*(depth*.5-b),p+d*(depth*.5-b),q+d*depth*.5]
    else:loops=[p-d*depth*.5,p+d*depth*.5]
    grid(style,loops,lambda xyz:xyz-c,wrapv=True)
    if front:panel(style,loops[-1],d)
    if back:panel(style,loops[0],-d)

def block(style,c,size,r=0,b=0,R=None,k=3):
    """Rounded XY, thickness Z in the supplied orthonormal frame."""
    m=np.eye(3) if R is None else np.asarray(R)
    w,h,t=size
    p=rounded_path(w,h,r,k)
    edge=np.asarray(c)+p@m[:,:2].T
    extrusion(style,edge,m[:,2],t,b)

def box(style,c,size,R=None):
    block(style,c,size,0,0,R)
def rot(rx=0,ry=0,rz=0):
    return Rotation.from_euler("xyz",(rx,ry,rz)).as_matrix()
def frame(u,v):
    u=unit(u)
    n=unit(np.cross(u,v))
    return np.column_stack([u,np.cross(n,u),n])

def export(folder=CACHE):
    dest=folder/"meshes"
    dest.mkdir(parents=True,exist_ok=True)
    info={}
    for (g,m),items in sorted(parts.items()):
        vv,ff,cc=zip(*items)
        offsets=np.r_[0,np.cumsum([len(x) for x in vv])[:-1]]
        verts=np.vstack(vv)
        cols=np.vstack(cc)
        faces=np.vstack([q+np.int32(i) for q,i in zip(ff,offsets)])
        assert np.all(np.isfinite(verts)) and len(verts)==len(cols)
        assert np.max(faces)<len(verts)
        name=g+"_"+m
        target=dest/(name+".npz")
        stream=io.BytesIO()
        np.savez_compressed(stream,vertices=verts,faces=faces.astype(np.int32),color=cols,
            material=np.array(m),role=np.array("decor"),group=np.array(g))
        result=stream.getvalue()
        if not target.exists() or target.read_bytes()!=result:
            tmp=dest/(name+".tmp")
            tmp.write_bytes(result)
            tmp.replace(target)
        info[name]={"vertices":len(verts),"faces":len(faces),"bounds":[verts.min(axis=0).tolist(),verts.max(axis=0).tolist()]}
    return info

