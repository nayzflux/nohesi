"""Surface exacte du terrain triangulé, accessible par relief.Terrain()(x,y)."""
from functools import lru_cache
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / 'Cache' / 'terrain'
INDEX = CACHE / 'index.json'
MESHES = CACHE / 'meshes'
TEXTURES = CACHE / 'textures'

@lru_cache(maxsize=12)
def pattern(size, step):
    """Grille SO→NE et points métriques communs à TOUS les raccords de dalles."""
    if step<1 or size%step or size//step<2:
        raise ValueError('Pas de grille invalide')
    n=size//step
    cy,cx=np.mgrid[0:n+1,0:n+1].astype('int32')
    core=np.column_stack([cx.ravel(),cy.ravel()])*step
    ids=np.arange(len(core),dtype='int32').reshape(n+1,n+1)
    sw=ids[:-1,:-1].ravel()
    se=sw+1
    nw=sw+n+1
    ne=nw+1
    bounds=[]
    cells=np.arange(n*n,dtype='int32').reshape(n,n)
    # Sens antihoraire de chaque côté (l'intérieur reste à gauche).
    for edge, starts, ends in [(cells[0,:],sw,se),(cells[:,-1],se,ne),
                               (cells[-1,:],ne,nw),(cells[:,0],nw,sw)]:
        a,b=starts[edge],ends[edge]
        bounds.append((edge,a,b))
    points=[core]
    sides=[]
    owners=[np.arange(2*n*n,dtype='int32')//2]
    base=len(core)
    if step>1:
        for edge,a,b in bounds:
            delta=(core[b]-core[a])//step
            extra=core[a,None,:]+delta[:,None,:]*np.arange(1,step,dtype='int32')[None,:,None]
            points.append(extra.reshape(-1,2))
            last=base+n*(step-1)
            line=np.column_stack((a,np.arange(base,last,dtype='int32').reshape(n,step-1),b))
            sides.append((edge,line))
            owners.append(np.repeat(edge,step-1))
            base=last
    owners=np.concatenate(owners)
    order=owners.argsort(kind='stable')
    offset=np.r_[0,np.bincount(owners).cumsum()].astype('int32')
    return np.vstack(points), (sw,se,ne,nw), sides, order, offset

def topology(size,step,z):
    """Découper chaque carré sur la diagonale la moins pentue, sans jonction en T."""
    _,(sw,se,ne,nw),sides,order,_=pattern(size,step)
    n=size//step
    slash=np.abs(z[sw]-z[ne])<=np.abs(z[se]-z[nw])
    # Une seule arête externe de dalle par triangle, y compris aux quatre coins.
    slash[[0,-1]]=True
    slash[[n-1,-n]]=False
    base=np.empty((2*len(sw),3),'int32')
    base[0::2]=np.column_stack((sw,se,np.where(slash,ne,nw)))
    base[1::2]=np.column_stack((ne,nw,np.where(slash,sw,se)))
    pieces=[base]
    for side,(edge,line) in enumerate(sides):
        high=(False,~slash[edge],True,slash[edge])[side]
        idx=2*edge+high
        opposite=(base[idx].sum(1)-line[:,0]-line[:,-1]).astype('int32')
        fan=np.empty((len(edge),step,3),'int32')
        fan[:,:,0]=line[:,:-1]
        fan[:,:,1]=line[:,1:]
        fan[:,:,2]=opposite[:,None]
        base[idx]=fan[:,0]
        pieces.append(fan[:,1:].reshape(-1,3))
    return np.vstack(pieces)[order]

class Tile:
    """Interpolation barycentrique sur les faces exportées, y compris les bords fins."""
    def __init__(self,vertices,faces,size,step,offset=None):
        self.vertices=vertices
        self.faces=faces
        self.size=int(size)
        self.step=int(step)
        self.n=self.size//self.step
        self.x0,self.y0=vertices[0,:2]
        self.offset=pattern(self.size,self.step)[-1] if offset is None else offset
        if (len(self.offset)!=self.n*self.n+1 or self.offset[0]!=0 or
            self.offset[-1]!=len(faces) or (np.diff(self.offset)<2).any()):
            raise ValueError('Topologie du terrain incompatible')
    def at(self,x,y):
        col=np.floor((x-self.x0)/self.step).astype('int32').clip(0,self.n-1)
        row=np.floor((y-self.y0)/self.step).astype('int32').clip(0,self.n-1)
        cell=row*self.n+col
        out=np.full(x.shape,np.nan)
        pending=np.arange(len(x))
        current=self.offset[cell].copy()
        limit=self.offset[cell+1]
        # Une cellule adaptative contient 5 × 5 ou 10 × 10 sous-cellules carrées
        # ordonnées sud-ouest → nord-est. Seules ses deux faces candidates sont utiles.
        lengths=limit-current
        for divisions in (5,10):
            level=lengths==2*divisions**2
            if level.any():
                u=(x[level]-self.x0-col[level]*self.step)*divisions/self.step
                v=(y[level]-self.y0-row[level]*self.step)*divisions/self.step
                ii=np.floor(u).astype('int32').clip(0,divisions-1)
                jj=np.floor(v).astype('int32').clip(0,divisions-1)
                current[level]+=2*(jj*divisions+ii)
                limit[level]=current[level]+2
        while len(pending):
            ijk=self.faces[current[pending]]
            a,b,c=self.vertices[ijk[:,0]],self.vertices[ijk[:,1]],self.vertices[ijk[:,2]]
            bx,by=b[:,0]-a[:,0],b[:,1]-a[:,1]
            cx,cy=c[:,0]-a[:,0],c[:,1]-a[:,1]
            px,py=x[pending]-a[:,0],y[pending]-a[:,1]
            det=bx*cy-cx*by
            u=(cy*px-cx*py)/det
            v=(bx*py-by*px)/det
            inside=(u>=-1e-10)&(v>=-1e-10)&(u+v<=1+1e-10)
            out[pending[inside]]=(a[:,2]+u*(b[:,2]-a[:,2])+v*(c[:,2]-a[:,2]))[inside]
            pending=pending[~inside]
            current[pending]+=1
            pending=pending[current[pending]<limit[pending]]
        return out

class Terrain:
    """Interroger les NPZ disponibles. Valeur NaN hors couverture, pas d'extrapolation."""
    def __init__(self,maxsize=16,index=INDEX):
        self.index=Path(index)
        self.load=lru_cache(maxsize=maxsize)(self._load)
        self.refresh()
    def refresh(self):
        data=json.loads(self.index.read_bytes())
        self.entries={t['id']:t for t in data['tiles']}
        self.by_square={}
        self.load.cache_clear()
        for key,t in self.entries.items():
            x,y,x1,y1=t['bbox']
            for ix in range(x//250,x1//250):
                for iy in range(y//250,y1//250):
                    self.by_square[(ix,iy)]=key
        self.rev={key:i for i,key in enumerate(self.entries)}
        self.names=list(self.entries)
    def _load(self,key):
        row=self.entries[key]
        x,_,x1,_=row['bbox']
        with np.load(self.index.parent/'meshes'/(key+'.npz'),allow_pickle=False) as ds:
            offset=ds['cell_offsets'] if 'cell_offsets' in ds else None
            return Tile(ds['vertices'],ds['faces'],x1-x,row['step_m'],offset)
    def _id(self,ix,iy):
        key=self.by_square.get((ix,iy))
        return self.rev.get(key,-1)
    def __call__(self,x,y):
        x,y=np.broadcast_arrays(np.asarray(x,'float64'),np.asarray(y,'float64'))
        shape=x.shape
        x,y=x.ravel(),y.ravel()
        z=np.full(x.shape,np.nan)
        good=np.isfinite(x)&np.isfinite(y)
        ix=(np.where(good,x,0)//250).astype('int64')
        iy=(np.where(good,y,0)//250).astype('int64')
        # Les limites hautes et droites sont aussi incluses au bord du domaine.
        for dx,dy in ((0,0),(-1,0),(0,-1),(-1,-1)):
            check=good&~np.isfinite(z)
            if dx:
                check &= (ix*250==x)
            if dy:
                check &= (iy*250==y)
            items=np.flatnonzero(check)
            if not len(items):
                continue
            cell=((ix[items]+dx)<<32)+(iy[items]+dy)
            keys,idx=np.unique(cell,return_inverse=True)
            codes=np.array([self._id(int(k>>32),int(k&0xffffffff)) for k in keys])[idx.ravel()]
            order=np.argsort(codes,kind='stable')
            for group in np.split(order,np.flatnonzero(np.diff(codes[order]))+1):
                code=codes[group[0]]
                if code>=0:
                    i=items[group]
                    z[i]=self.load(self.names[code]).at(x[i],y[i])
        return z.reshape(shape) if shape else float(z[0])
