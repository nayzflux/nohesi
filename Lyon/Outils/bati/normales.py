"""Vérifier le sens des murs contre l'emprise et supprimer les inversions numériques de toit."""
from collections import Counter
import os,json
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
import shapely as sh
from citydata import CACHE

def wall_test(d,owners,footprints,base):
    # Un mur au droit d'une limite d'emprise doit avoir le dehors devant lui.
    # Les retraits, acrotères et murs suspendus n'ont pas cette propriété.
    f=d['faces'];p=d['vertices'];uv=d['uv']
    keys=(d['building_id'].astype(np.int64)<<32)+d['surface_id'].astype(np.int64)
    unique,first,group=np.unique(keys,return_index=True,return_inverse=True)
    byvertex=np.empty(len(p),dtype=np.int32)
    byvertex[f]=group[:,None]
    n=len(unique)
    left=np.full(n,len(p),np.int32)
    right=left.copy()
    at_left=uv[:,0]<.0001
    at_right=uv[:,0]>=d['wall_size'][:,0]-.0001
    np.minimum.at(left,byvertex[at_left],np.flatnonzero(at_left).astype(np.int32))
    np.minimum.at(right,byvertex[at_right],np.flatnonzero(at_right).astype(np.int32))
    pair=owners[first]
    zlow=np.full(n,np.inf)
    np.minimum.at(zlow,byvertex,p[:,2])
    lengths=d['wall_size'][f[first,0],0]
    active=(left<len(p))&(right<len(p))&(lengths>.15)
    active&=(zlow<=base[pair]+.10)&(zlow>=base[pair]-.20)
    j=np.flatnonzero(active)
    if not len(j):return np.zeros(len(f),bool),np.zeros(len(p),bool),0,0
    a,b=p[left[j],:2],p[right[j],:2]
    segment=b-a
    normal=np.column_stack((segment[:,1],-segment[:,0]))/np.maximum(np.linalg.norm(segment,axis=1),.01)[:,None]
    shape=footprints[pair[j]]
    vote=np.zeros(len(j),np.int32)
    for t in (.25,.5,.75):
        c=a+t*segment
        m=c-normal*.035
        r=c+normal*.035
        interior=sh.contains_xy(shape,m[:,0],m[:,1])
        exterior=sh.contains_xy(shape,r[:,0],r[:,1])
        vote+=interior.astype(np.int32)-exterior.astype(np.int32)
    reversed_=np.zeros(n,bool)
    reversed_[j]=vote<=-2
    return reversed_[group],reversed_[byvertex],int(reversed_.sum()),int((vote>=2).sum())

def correct(d,mat,owners,footprints,base):
    stats=Counter()
    f=d['faces']
    p=d['vertices']
    if mat=='roof':
        xyz=p[f]
        area2=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
        neg=area2[:,2]<-1e-8
        if neg.any():
            stats['reoriented_roof_triangles']=int(neg.sum())
            stats['reoriented_roof_m2']=float(np.linalg.norm(area2[neg],axis=1).sum()*.5)
            d['faces'][neg]=d['faces'][neg,::-1]
            # Restaurer des UV cohérentes sur les facettes non planes. La direction
            # de pente conserve la distance oblique sur leur plan moyen.
            keys=(d['building_id'].astype(np.int64)<<32)+d['surface_id'].astype(np.int64)
            for key in np.unique(keys[neg]):
                faces=f[keys==key]
                v=np.unique(faces)
                x=p[v]
                uv=x[:,:2]-x[0,:2]
                gradient=np.linalg.lstsq(np.column_stack((uv,np.ones(len(x)))),x[:,2],rcond=None)[0][:2]
                slope=np.linalg.norm(gradient)
                if slope>.001 and slope<20:
                    along=gradient/slope
                    uv+=(np.sqrt(1+slope**2)-1)*np.outer(uv@along,along)
                d['uv'][v]=uv-uv.min(axis=0)
    else:
        rev,back,count,agree=wall_test(d,owners,footprints,base)
        if count:
            d['faces'][rev]=d['faces'][rev,::-1]
            d['uv'][back,0]=d['wall_size'][back,0]-d['uv'][back,0]
            stats['reoriented_foot_walls']=count
    return stats

if __name__=='__main__':
    import pyogrio
    from export import load
    data=json.loads((CACHE/'ecarts-geometrie.json').read_bytes())
    for item in data:
        if item['inward']<=item['outward']:continue
        tile=item['tile']
        df=pyogrio.read_dataframe(CACHE/'empreintes.gpkg',layer='batiments',where=f"building_id={item['building_id']}")
        for mat in ('stone','concrete'):
            path=CACHE/'meshes'/(tile+'_'+mat+'.npz')
            if not path.exists():continue
            d=load(path)
            mask=d['building_id']==item['building_id']
            if not mask.any():continue
            v,remap=np.unique(d['faces'][mask].ravel(),return_inverse=True)
            data={'faces':remap.reshape(-1,3),'building_id':d['building_id'][mask],'surface_id':d['surface_id'][mask]}
            for k in ('vertices','uv','wall_size'):data[k]=d[k][v]
            _,_,negative,positive=wall_test(data,np.zeros(mask.sum(),int),df.geometry.to_numpy(),df.z_min.to_numpy())
            print(item['gml_id'],'height',item['height_m'],'walls -/+',negative,positive,'faces',mask.sum(),flush=True)

