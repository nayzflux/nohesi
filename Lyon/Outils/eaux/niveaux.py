"""Cotes des biefs d'après le MNT détaillé. Les composantes physiques ne partagent jamais leurs mesures."""
from mesurer import np,sh,PILOT,OUT,read,SEEDS,regions
from complements import SUPPLEMENT,SEEDS_IGN
from scipy.spatial import cKDTree
from functools import lru_cache

FLOW_IDS={85,154,162,163,168,169,170}
PROFILS={85:'Jonage aval et Grand Large',154:'Rhône aval, Vieux-Rhône, canal et affluents',
         162:'Jonage amont',163:'Miribel amont',168:'Rhône urbain, Saône aval et affluents',
         169:'Miribel aval, Feyssine et Cusset aval',170:'Saône amont'}
GRID=1000

def sources():
    for src,records,archive in (('FPC',regions(),SEEDS),
                     ('IGN',[(v,sh.from_wkb(bytes.fromhex(v['wkb']))) for v in read(SUPPLEMENT)],SEEDS_IGN)):
        with np.load(archive) as data:
            ranges,xy,z,rge=(data[k]for k in ('offsets','xy','z','z_rge'))
        if len(ranges)!=len(records)+1:raise ValueError('Composantes désynchronisées')
        for (row,g),start,end in zip(records,ranges[:-1],ranges[1:]):
            yield dict(row,source=src),g,xy[start:end],z[start:end],rge[start:end]

@lru_cache(maxsize=1)
def pilot():
    data=read(PILOT/'eau.json')
    with np.load(PILOT/'meshes'/'water_decor.npz')as a:
        v=a['vertices']
        uv=a['uv']
    if np.max(abs(v[:,2]-data['origin']-(v[:,1]-6519000)*data['slope']))>1e-6:
        raise ValueError("Profil local modifié. Revoir le raccord aux deux limites.")
    coeff=[]
    for y in (6518000.,6520100.):
        k=v[:,1]==y
        coeff.append(np.polyfit(v[k,0]-843000.,uv[k],1))
    return data,cKDTree(v[:,:2]),coeff

def texcoords(xy,gid):
    x,y=xy.T
    x=x-843000.;y=y-6519000.
    if gid==168:
        # Deux repères linéaires perpendiculaires au courant. Reprendre le calage sur les coupes.
        mats=pilot()[2]
        frames=[]
        for north,params in zip((-1000.,1100.),mats):
            (a,b),offset=params
            frames.append(xy_transform(x,y-north,a,b)+offset)
        blend=np.clip((y+1000)/2100.,0.,1.)
        w=(blend*blend*(3.-2.*blend))[:,None]
        return frames[0]*(1.-w)+frames[1]*w
    if gid in (85,162,163,169):return np.c_[-y,x]
    return np.c_[x,y]

def xy_transform(x,y,a,b):
    return np.c_[x*a-y*b,x*b+y*a]

class Modele:
    def __init__(self,row,xy,z,rge):
        self.gid=row['gid']
        self.code=row['id']
        self.tag='water' if row['type']=="cours d'eau" and row['detail']!='zone humide' else 'basin'
        self.step=25 if self.gid in FLOW_IDS or self.tag=='basin' else 5
        use=np.isfinite(z)
        source='MNT 2023 Métropole'
        if self.gid==168:
            # Sous certains tabliers classés sol le MNT monte à l'étage de la route.
            # L'Yzeron, à l'ouest, suit sa pente naturelle bien au-dessus du bief.
            x,y=xy.T
            use&=(z<163.)|((x<840700.)&(y<6517700.))
        if not use.any():
            use=np.isfinite(rge)
            z=rge
            source='IGN RGE ALTI 5 m'
        if not use.any(): raise ValueError(f'Pas de hauteur {self.code}')
        self.xy=xy[use]
        self.z=z[use].astype('float64')
        self.p=np.percentile(self.z,[5,50,95])
        self.tree=cKDTree(self.xy) if self.tag=='water' and self.p[2]-self.p[0]>.007 else None
        self.summary=dict(id=self.code,classification=self.tag,profil=PROFILS.get(self.gid),
                source_z=source,utilises=len(self.z),sondes=len(z),p05_med_p95_m=self.p.round(3).tolist(),
                methode='voisinage robuste par bief' if self.tree else 'médiane par plan d’eau')
        self.corners={}

    def height(self,xy):
        if not len(xy):return np.zeros(0)
        if self.tree is None:return np.full(len(xy),self.p[1],dtype='float64')
        # Plan affine sur chacun des deux demi-carrés. Toutes les dalles partagent la même grille.
        unit=self.step
        indices=np.floor(xy/unit).astype('int32')
        frac=xy/unit-indices
        fx,fy=frac.T
        offset=np.column_stack([fx>=fy,fx<fy]).astype('int32')
        corners=np.stack([indices,indices+offset,indices+1],axis=1).reshape(-1,2)
        uniq,reverse=np.unique(corners,axis=0,return_inverse=True)
        keys=[(int(i),int(j))for i,j in uniq]
        missing=[key for key in keys if key not in self.corners]
        if missing:
            zz=self.measure(np.array(missing,dtype='float64')*unit)
            self.corners.update(zip(missing,zz))
        zz=np.asarray([self.corners[key]for key in keys])[reverse].reshape(-1,3)
        w=np.column_stack([1.-np.maximum(fx,fy),np.abs(fx-fy),np.minimum(fx,fy)])
        return (zz*w).sum(axis=1)

    def measure(self,points):
        # Médiane pondérée et régression locale courte. Les points sur des berges éloignées
        # sont écartés. Les biefs voisins, même très proches, ont chacun leur arbre d'index.
        k=min(61 if self.step==25 else 45,len(self.z))
        d,ix=self.tree.query(points,k=k,workers=1)
        if k==1:return self.z[ix]
        values=self.z[ix]
        cut=d[:,:1]+(32 if self.step==25 else 6)
        weights=np.exp(-((d-d[:,:1])/(15. if self.step==25 else 3.))**2)*(d<=cut)
        order=np.argsort(values,axis=1)
        acc=np.cumsum(np.take_along_axis(weights,order,axis=1),axis=1)
        mid=(acc<.5*acc[:,[-1]]).sum(axis=1)
        med=values[np.arange(len(values)),order[np.arange(len(values)),mid]]
        err=np.abs(values-med[:,None])
        scale=np.clip(2.5*np.median(err,axis=1),.035,.25)
        weights*=np.minimum(1.,scale[:,None]/np.maximum(.0005,err))**2
        h=(values*weights).sum(axis=1)/weights.sum(axis=1)
        if self.gid==168:
            data,index,_=pilot()
            near=index.query(points,workers=1)[0]
            t=np.clip((near-40.)/450.,0.,1.)
            w=t*t*(3.-2.*t)
            local=data['origin']+(points[:,1]-6519000.)*data['slope']
            h=w*h+(1-w)*local
        return h

def dampoints(models):
    # L'IGN dessine parfois l'écluse et le seuil en plusieurs éléments. Chaque couple de
    # polygones est interrogé à l'extrémité qui lui est propre.
    from sources import DATA
    from shapely.ops import nearest_points
    control=[]
    for layer in ('ouvrages','emprises'):
        for feature in read(DATA/(layer+'.geojson.gz'))['features']:
            p=feature['properties']
            if p['nature']!='Barrage':continue
            f=sh.force_2d(sh.geometry.shape(feature['geometry']))
            records=[]
            for key,(g,model) in models.items():
                if key not in FLOW_IDS:continue
                dist=g.distance(f)
                if dist>80:continue
                w=nearest_points(g,f.centroid)[0]
                z=float(model.height(np.asarray([[w.x,w.y]]))[0])
                records.append(dict(bief=key,profil=PROFILS[key],distance_ouvrage_m=round(dist,3),
                                    e=round(w.x,3),n=round(w.y,3),z=round(z,3)))
            if len(records)<2:continue
            records.sort(key=lambda s:s['z'])
            control.append(dict(cleabs=p['cleabs'],toponyme=p.get('toponyme'),
                                difference_m=round(records[-1]['z']-records[0]['z'],3),biefs=records))
    return control
