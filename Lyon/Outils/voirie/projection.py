"""Projection verticale des décors sur chaque triangle du maillage de collision."""
from maillages import *
class Support:
    def __init__(self,v,f):
        self.vertices=v
        self.faces=f
        tris=v[f].astype(float)
        norm=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
        if np.any(norm[:,2]<=1e-8):raise ValueError('Attendu des faces horizontales orientées vers le haut')
        self.p0=tris[:,0]
        self.grad=-norm[:,:2]/norm[:,2:3]
        self.polys=sh.polygons(tris[:,:,:2])
        self.index=sh.STRtree(self.polys)

    @classmethod
    def lire(cls,name='chaussees',dossier=MESH):
        with np.load(dossier/(name+'.npz'),allow_pickle=False) as d:
            return cls(d['vertices']-[*O,0],d['faces'])

    def altitude(self,p):
        p=np.asarray(p,dtype=float)
        idx=self.index.nearest(sh.points(p))
        return self.p0[idx,2]+np.sum((p-self.p0[idx,:2])*self.grad[idx],axis=1)

    def decouper(self,polygones,dz=.015):
        """Les polygones d'entrée sont supposés sans recouvrement, en XY local."""
        src=np.asarray(polygones,dtype=object)
        if not len(src):return None
        src=sh.set_precision(sh.make_valid(src),0)
        i,j=self.index.query(src,predicate='intersects')
        if not len(i):return None
        cells=sh.intersection(src[i],self.polys[j])
        ok=sh.area(cells)>1e-6
        if not ok.any():return None
        i,j,cells=i[ok],j[ok],cells[ok]
        tris,idx=sh.get_parts(sh.constrained_delaunay_triangles(cells),return_index=True)
        xy=sh.get_coordinates(tris).reshape(-1,4,2)[:,:3]
        keys=j[idx]
        z=self.p0[keys,None,2]+np.sum((xy-self.p0[keys,None,:2])*self.grad[keys,None,:],axis=2)
        return np.concatenate([xy,(z+dz)[:,:,None]],axis=-1),i[idx]

    def draper(self,name,formes,teinte=PAINT,dz=.015,material='paint',role='decal',variation=1.5,dossier=STAGE):
        result=self.decouper(formes,dz)
        if result is None:return
        tris,source=result
        # Préserver des ruptures de teinte franches entre les zones.
        if np.ndim(teinte)==2:
            couleurs=np.repeat(np.asarray(teinte)[source],3,axis=0)
            raw=np.concatenate([tris.reshape(-1,3),couleurs],axis=-1)
            allv,idx=np.unique(np.round(raw,5),axis=0,return_inverse=True)
            v,base=allv[:,:3],allv[:,3:]
            f=idx.reshape(-1,3).astype(np.int32)
        else:
            v,f=indices(tris)
            base=teinte
        f=ccw(v,f)
        color=coloration(v,base,variation)
        enregistrer(name,v,f,color,material,role,dossier=dossier)

