"""Affiner les deux dalles des fronts de taille de Couzon et de la limite d'Albigny."""
from pathlib import Path
import json
import cv2
import numpy as np
from relief import CACHE,INDEX,MESHES,Tile,pattern,topology
from sources_sol import Survey

SPECIAL={'T_841000_6529000_1000','T_841000_6530000_1000'}
TARGET=CACHE/'falaises'
BASE=5
SIDE=1000
N=SIDE//BASE

def select(z):
    field=z[:(N+1)**2].reshape(N+1,N+1)
    corners=np.stack([field[:-1,:-1],field[1:,:-1],field[:-1,1:],field[1:,1:]])
    steep=(np.ptp(corners,axis=0)>=8.).astype('uint8')
    # Une cellule de dégagement, puis une couronne de raccord à éventail.
    fine=cv2.dilate(steep,np.ones((3,3),'uint8'))
    around=cv2.dilate(fine,cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3)))
    return fine.astype(bool),around.astype(bool)

def refine(x,y,base,src,median=False,half=False):
    """Les nœuds de 5 m restent dans l'ordre initial. Les sommets supplémentaires sont ajoutés."""
    fine,changed=select(base)
    resolution=1 if half else 2
    divisions=BASE*2//resolution
    if half:
        # Sur la ceinture extérieure, les dalles voisines gardent un pas de 1 m.
        fine[[0,-1]]=False
        fine[:,[0,-1]]=False
        changed=cv2.dilate(fine.astype('uint8'),cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3))).astype(bool)
    coords=pattern(SIDE,BASE)[0]
    lookup=np.full((2*SIDE+1,2*SIDE+1),-1,'int32')
    lookup[2*coords[:,1],2*coords[:,0]]=np.arange(len(coords))
    points=[]
    def gid(x2,y2):
        index=lookup[y2,x2]
        if index==-1:
            index=len(coords)+len(points)
            lookup[y2,x2]=index
            points.append((x2*.5,y2*.5))
        return int(index)
    interior=[]
    border=[]
    owners=[]
    for row,col in np.argwhere(changed):
        i,j=int(col),int(row)
        k=j*N+i
        u,v=i*BASE,j*BASE
        if fine[j,i]:
            patch=np.array([[gid(2*u+resolution*a,2*v+resolution*b) for a in range(divisions+1)]
                            for b in range(divisions+1)],'int32')
            interior.append(np.stack([patch[:-1,:-1],patch[:-1,1:],patch[1:,1:],patch[1:,:-1]],-1).reshape(-1,4))
            owners.extend([k]*(2*divisions*divisions))
        else:
            ring=[]
            # Ordre anti-horaire en EPSG:2154. Chaque côté borde une seule cellule.
            for ax,ay,dx,dy in [(u,v,1,0),(u+BASE,v,0,1),(u+BASE,v+BASE,-1,0),(u,v+BASE,0,-1)]:
                ni,nj=i+dy,j-dx
                outside=ni<0 or nj<0 or ni>=N or nj>=N
                count=BASE if outside else divisions if fine[nj,ni] else 1
                step2=2*BASE//count
                ring.extend(gid(2*ax+s*step2*dx,2*ay+s*step2*dy) for s in range(count))
            center=gid(2*u+BASE,2*v+BASE)
            border.extend((ring[k0-1],ring[k0],center,k) for k0 in range(len(ring)))
    if not interior:
        raise ValueError('Aucune paroi dépassant le seuil retenu')
    coords=np.vstack([coords,points]).astype('float64')
    z=np.empty(len(coords),'float64')
    z[:len(base)]=base
    q=coords[len(base):]
    extra,missing,_=src.heights(q[:,0]+x,q[:,1]+y)
    if missing.any():
        raise ValueError('Le front de taille nécessite le MNT à 50 cm.')
    z[len(base):]=extra
    corrections=0
    if median:
        # Filtrer uniquement les valeurs incohérentes du relief intérieur. Garder les bords intacts.
        ids=np.unique(np.vstack(interior))
        keep=(coords[ids].min(axis=1)>0)&(coords[ids].max(axis=1)<SIDE)
        ids=ids[keep]
        q=coords[ids]
        halo=[]
        for i,j in [(-.5,-.5),(-.5,0),(-.5,.5),(0,-.5),(0,.5),(.5,-.5),(.5,0),(.5,.5)]:
            v,_,_=src.heights(q[:,0]+x+i,q[:,1]+y+j)
            halo.append(v)
        m=np.median([*halo,z[ids]],axis=0)
        change=abs(z[ids]-m)>4.
        corrections=int(change.sum())
        z[ids[change]]=m[change]
    # Les cellules régulières conservent leurs deux triangles. Les éventails extérieurs
    # existants sont également préservés, à l'exception des cellules désormais plus fines.
    regular=topology(SIDE,BASE,z)
    owner=np.repeat(np.arange(N*N,dtype='int32'),np.diff(pattern(SIDE,BASE)[-1]))
    keep=~changed.ravel()[owner]
    sw,se,ne,nw=np.vstack(interior).T
    slash=np.abs(z[sw]-z[ne])<=np.abs(z[se]-z[nw])
    f=np.empty((2*len(sw),3),'int32')
    f[0::2]=np.column_stack([sw,se,np.where(slash,ne,nw)])
    f[1::2]=np.column_stack([ne,nw,np.where(slash,sw,se)])
    transition=np.asarray(border,'int32')
    faces=np.vstack([regular[keep],f,transition[:,:3]])
    owner=np.concatenate([owner[keep],np.asarray(owners,'int32'),transition[:,3]])
    faces=faces[np.argsort(owner,kind='stable')]
    offsets=np.r_[0,np.bincount(owner).cumsum()].astype('int32')
    xyz=np.column_stack([coords[:,0]+x,coords[:,1]+y,z])
    report=dict(step_fine_m=resolution/2,fine_cells=int(fine.sum()),transition_cells=int(changed.sum()-fine.sum()),
                extra_vertices=len(points),corrected=corrections)
    return xyz,faces,offsets,report

def verify(vertices,faces,offsets):
    """Contrôler le disque triangulé par son aire, ses arêtes et sa caractéristique d'Euler."""
    xy=vertices[:,:2]
    a,b,c=xy[faces].transpose(1,0,2)
    twice=(b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(c[:,0]-a[:,0])*(b[:,1]-a[:,1])
    if twice.min()<=0 or twice.sum()!=2*SIDE**2:
        raise ValueError('Orientation ou aire de la paroi incorrecte')
    i=faces.ravel().astype('int64')
    j=np.roll(faces,-1,axis=1).ravel()
    key=np.minimum(i,j)*len(vertices)+np.maximum(i,j)
    unique,inverse,counts=np.unique(key,return_counts=True,return_inverse=True)
    winding=np.bincount(inverse,np.where(i<j,1,-1))
    if (counts.max()>2 or (counts==1).sum()!=4*SIDE or (winding[counts==2]!=0).any()
        or len(vertices)-len(unique)+len(faces)!=1):
        raise ValueError('Discontinuité topologique sur la paroi')
    tile=Tile(vertices,faces,SIDE,BASE,offsets)
    centroids=vertices[faces].mean(1)
    actual=tile.at(centroids[:,0],centroids[:,1])
    if not np.allclose(actual,centroids[:,2],rtol=0,atol=1e-6):
        raise ValueError('Interpolation barycentrique incorrecte sur la paroi')

def benchmark():
    from construire import save
    from controler import stats
    from couzon import samples
    TARGET.mkdir(parents=True,exist_ok=True)
    by_name={r['id']:r for r in json.loads(INDEX.read_bytes())['tiles']}
    cv2.setNumThreads(1)
    results=[]
    with Survey() as ref:
        for (src_name,p),name in zip(samples(),sorted(SPECIAL)):
            t=by_name[name]
            x,y,x1,y1=t['bbox']
            xy=pattern(SIDE,BASE)[0]+[x,y]
            z=ref.heights(xy[:,0].astype(float),xy[:,1].astype(float))[0]
            coarse=Tile(np.column_stack([xy,z]),topology(SIDE,BASE,z),SIDE,BASE)
            fine,_=select(z)
            rows_,cols_=np.nonzero(fine)
            rng=np.random.default_rng(2023)
            chosen=rng.integers(0,len(rows_),size=25_000)
            px=x+(cols_[chosen]+rng.random(len(chosen)))*BASE
            py=y+(rows_[chosen]+rng.random(len(chosen)))*BASE
            target=ref.heights(px,py)[0]
            # Retours physiques de classe 2 sur les deux fenêtres de 100 mètres.
            # Un front presque vertical peut fournir plusieurs Z pour un même XY.
            profile=np.floor(4*(p[:,:2]-p[:,:2].min(axis=0))).astype('int64')
            _,inv,counts=np.unique(profile[:,0]*512+profile[:,1],return_inverse=True,return_counts=True)
            zmin=np.full(len(counts),np.inf)
            zmax=np.full(len(counts),-np.inf)
            np.minimum.at(zmin,inv,p[:,2])
            np.maximum.at(zmax,inv,p[:,2])
            sample=p[rng.choice(len(p),min(len(p),25_000),replace=False)]
            def errors(tile):
                return dict(vs_grid=stats(tile.at(px,py)-target),
                    vs_class_2=stats(tile.at(sample[:,0],sample[:,1])-sample[:,2]))
            record=dict(id=t['id'],lidar=src_name,points=len(p),occupied_cells_25cm=len(counts),
                cells_with_5m_span=int(np.count_nonzero(zmax-zmin>5)),
                max_vertical_span_m=float((zmax-zmin).max()),coarse=errors(coarse))
            for half in [False,True]:
                for mode in [False,True]:
                    v,f,offset,profile=refine(x,y,z,ref,mode,half)
                    ground=Tile(v,f,SIDE,BASE,offset)
                    key=('median' if mode else 'raw')+('_50cm' if half else '_1m')
                    record[key]=dict(**profile,**errors(ground))
                    print(name,key,'P95 LiDAR',round(record[key]['vs_class_2']['abs_p95_m'],3),
                          'P95 grille',round(record[key]['vs_grid']['abs_p95_m'],3),flush=True)
            results.append(record)
            save(TARGET/'comparaison.json',results)

if __name__=='__main__':
    benchmark()
