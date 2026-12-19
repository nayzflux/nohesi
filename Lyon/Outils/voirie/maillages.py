"""Maillages triangulés en mètres Lambert-93 absolus, hauteur IGN69."""
from altitudes import *
from pathlib import Path
import cv2 as cv
import time,os
MESH=CACHE/'meshes'
STAGE=CACHE/'staging'
ASPHALT=np.array([86.,84.,82.])
CONCRETE=np.array([158.,150.,141.])
PAINT=np.array([207.,201.,187.])
STONE=np.array([156.,149.,135.])

def indices(tris):
    q,f=np.unique(np.round(tris.reshape(-1,tris.shape[-1]),5),axis=0,return_inverse=True)
    return q,f.reshape(-1,3).astype(np.int32)

def ccw(v,f):
    ab=v[f[:,1],:2]-v[f[:,0],:2]
    ac=v[f[:,2],:2]-v[f[:,0],:2]
    area=ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0]
    f=np.where((area<0)[:,None],f[:,[0,2,1]],f)
    return f[np.abs(area)>1.e-6]

def decouper(geom,pas=2.0):
    """Découpage hiérarchique des polygones. Les dalles partagent une grille en mètres."""
    geo=sh.set_precision(geom,0)
    x0,y0,x1,y1=geo.bounds
    def grid(delta):
        x,y=np.meshgrid(np.arange(np.floor(x0/delta)*delta,x1,delta),np.arange(np.floor(y0/delta)*delta,y1,delta))
        return sh.box(x,y,x+delta,y+delta).ravel()
    large=grid(pas*20)
    sh.prepare(geo)
    large=large[sh.intersects(geo,large)]
    morceaux=sh.intersection(large,geo)
    # La grille fine se limite aux grandes mailles effectivement traversées.
    tile=np.floor((sh.get_coordinates(sh.centroid(large)))/(pas*20)).astype(int)
    a=np.arange(20)*pas
    x,y=np.meshgrid(a,a)
    xy=tile[:,None,:]*(pas*20)+np.c_[x.ravel(),y.ravel()][None,:,:]
    x,y=xy.reshape(-1,2).T
    boxes=sh.box(x,y,x+pas,y+pas)
    sh.prepare(morceaux)
    seq=np.repeat(morceaux,400)
    valid=sh.intersects(seq,boxes)
    parts=sh.get_parts(sh.get_parts(sh.intersection(seq[valid],boxes[valid])))
    return parts[sh.area(parts)>1e-7]

def trianguler(geom,pas=2.):
    if geom.is_empty:return np.array([]),np.array([])
    parts=decouper(geom,pas) if pas else sh.get_parts(geom)
    q=sh.get_parts(sh.constrained_delaunay_triangles(parts))
    ts=sh.get_coordinates(q).reshape(-1,4,2)[:,:3]
    v,f=indices(ts)
    for profil in (OUEST,EST):
        d=v-profil[17,:2]
        s=d@U
        t=d@V
        ok=(np.abs(s)<.007)&(np.abs(t)<15.28)
        v[ok]-=s[ok,None]*U
    return v,ccw(v,f)

def coloration(vertices,base,contraste=1.):
    """Modulation à l'échelle de plusieurs mètres, stable aux joints de dalles."""
    x,y=vertices[:,:2].T
    delta=contraste*(np.sin(.41*x-.23*y)+1.2*np.sin(.65*y-.1*x)+.7*np.sin(.92*x+1.6*y))
    return np.clip(np.round(np.broadcast_to(base,(len(x),3))+delta[:,None]),0,255).astype(np.uint8)

def enregistrer(name,v,f,color,material,role,uv=None,dossier=STAGE):
    dossier.mkdir(exist_ok=True,parents=True)
    if not len(f):raise ValueError(name)
    v=np.array(v,dtype=np.float64,order="C",copy=True)
    f=np.ascontiguousarray(f,np.int32)
    assert np.isfinite(v).all() and f.min()>=0 and f.max()<len(v)
    e=v[f[:,1]]-v[f[:,0]]
    d=v[f[:,2]]-v[f[:,0]]
    norm=np.cross(e,d)
    f=f[np.linalg.norm(norm,axis=1)>1.e-6]
    v[:, :2]+=O
    if np.ndim(color)==1:color=np.broadcast_to(color,(len(v),3))
    params=dict(vertices=v,faces=f,color=np.ascontiguousarray(color,np.uint8),material=np.array(material),role=np.array(role))
    if uv is not None:params['uv']=np.ascontiguousarray(uv,np.float32)
    np.savez_compressed(dossier/(name+'.npz'),**params)
    print(f'{name} : {len(v)} sommets, {len(f)} triangles, Z {v[:,2].min():.2f} à {v[:,2].max():.2f}',flush=True)

def surface(name,geom,alt,couleur,mat,role,pas=2.,dossier=STAGE):
    p,f=trianguler(geom,pas)
    z=alt(p)
    v=np.c_[p,z]
    if name=='trottoirs':
        from palette import teintes
        couleur=teintes(p)
    color=coloration(v,couleur,1.3 if mat=='asphalt' else 1.8)
    if role=='ground':
        for profil in [OUEST,EST]:
            d=v[:,:2]-profil[17,:2]
            s=d@U
            t=d@V
            ok=(np.abs(s)<8.)&(np.abs(t)<16)
            a=smooth(0.,8.,np.abs(s[ok]))
            color[ok]=color[ok]*a[:,None]+np.array([158,132,126])*(1.-a[:,None])
    enregistrer(name,v,f,color,mat,role,dossier=dossier)
    return v,f

def bordures(terrain,nom='bordures'):
    segments=[g for g in components(terrain.edge) if g.geom_type=='LineString' and g.length>.01]
    lines=sh.segmentize(segments,1.)
    coords,idx=sh.get_coordinates(lines,return_index=True)
    i=np.where(np.diff(idx)==0)[0]
    zs=terrain.road(coords)
    zt=terrain.ground(coords)
    v=np.c_[np.vstack([coords,coords]),np.r_[zs,zt]]
    h=len(coords)
    f=np.vstack([np.c_[i,i+1,i+1+h],np.c_[i,i+1+h,i+h]])
    enregistrer(nom,v,f,[150,144,131],'stone','barrier')

def publier_maillages():
    MESH.mkdir(parents=True,exist_ok=True)
    for f in STAGE.glob('*.npz'):
        os.replace(f,MESH/f.name)

def diagnostic(v,f):
    x=v[f[:,1]]-v[f[:,0]]
    y=v[f[:,2]]-v[f[:,0]]
    n=np.cross(x,y)
    slope=np.linalg.norm(n[:,:2],axis=1)/np.maximum(n[:,2],1.e-9)
    centres=v[f].mean(axis=1)
    print('Pente p50/90/95/99/99.9/max', np.percentile(slope,[50,90,95,99,99.9,100]).round(4),
          'surface >12%',round(n[slope>.12,2].sum()*.5,2), 'max',centres[np.argmax(slope)].round(3),flush=True)
    return np.c_[centres,slope,n[:,2]*.5]

if __name__=='__main__':
    t=time.perf_counter()
    a,b=wc('chaussees'),wc('trottoirs')
    terrain=Altitudes(a,b)
    print('préparation',round(time.perf_counter()-t,1),flush=True)
    v,f=surface('chaussees',a,terrain.road,ASPHALT,'asphalt','road',1.5)
    np.save(CACHE/'diagnostic-route.npy',diagnostic(v,f))
    print('chaussée',round(time.perf_counter()-t,1),flush=True)
    v,f=surface('trottoirs',b,terrain.ground,CONCRETE,'concrete','ground',2.)
    np.save(CACHE/'diagnostic-trottoir.npy',diagnostic(v,f))
    bordures(terrain)
    print('total',round(time.perf_counter()-t,1),flush=True)

