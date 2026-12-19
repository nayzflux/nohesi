"""Surfaces routières locales en mètres à partir du MNT du LiDAR 2023."""
from emprises import *
import rasterio, rasterio.features
from scipy.spatial import cKDTree

def smooth(a,b,t):
    f=np.clip((t-a)/(b-a),0,1)
    return f*f*(3-2*f)

def samples(poly,name='sol.tif',step=2):
    """Échantillons au centre des cellules du MNT. Le masque et le CRS doivent coïncider."""
    with rasterio.open(ROOT/'Cache/releves'/name) as ds:
        if ds.crs.to_epsg()!=2154:raise ValueError('MNT attendu en 2154')
        x0,y0,x1,y1=np.array(poly.bounds)+np.tile(O,2)
        w=rasterio.windows.from_bounds(x0-1,y0-1,x1+1,y1+1,ds.transform).round_offsets().round_lengths()
        h=ds.read(1,window=w,boundless=True)
        a=ds.window_transform(w)
        mask=rasterio.features.rasterize([(shift(poly,O),1)],out_shape=h.shape,transform=a,dtype=np.uint8)
        row,col=np.where(mask[::step,::step])
        row*=step;col*=step
        xyz=np.c_[a.c-O[0]+(col+.5)*a.a,a.f-O[1]+(row+.5)*a.e,h[row,col]]
        return xyz[(xyz[:,2]>155)&(xyz[:,2]<178)]

class Surface:
    """Régression plane locale robuste. La cote cible est centrée au point interpolé."""
    def __init__(self,xyz,k=64,radius=1.2):
        self.xyz=xyz
        self.tree=cKDTree(xyz[:,:2])
        self.k=k
        self.radius=radius

    def query(self,p):
        p=np.asarray(p,dtype=float)
        if not len(p):return np.array([])
        out=np.empty(len(p))
        for i in range(0,len(p),4096):
            q=p[i:i+4096]
            d,j=self.tree.query(q,k=self.k)
            xyz=self.xyz[j]
            xy=xyz[:,:,:2]-q[:,None,:2]
            z=xyz[:,:,2]
            z0=np.median(z,axis=1)
            w=np.exp(-.5*(d**2-d[:,[0]]**2)/self.radius**2)
            base=np.concatenate([np.ones((*z.shape,1)),xy],axis=-1)
            # Stabilise aux bords et quand une chaussée est très étroite.
            basew=base.transpose(0,2,1)
            coef=np.zeros((len(q),3))
            weights=w/(1+((z-z0[:,None])/.22)**4)
            for _ in range(3):
                bt=basew*weights[:,None,:]
                mat=bt@base+np.diag([1e-8,.18,.18])
                rhs=bt@(z-z0[:,None])[:,:,None]
                coef=np.linalg.solve(mat,rhs)[:,:,0]
                coef[:,1:]=np.clip(coef[:,1:],-.14,.14)
                residual=z-z0[:,None]-np.sum(base*coef[:,None,:],axis=2)
                weights=w/(1+(residual/.055)**2)
            out[i:i+len(q)]=z0+np.clip(coef[:,0],-.15,.15)
        return out

def raccord(xy,z,trottoir=False):
    for sign,profil in [(-1.,OUEST),(1.,EST)]:
        rel=xy-profil[17,:2]
        s=sign*(rel@U)
        t=rel@V
        ok=(np.abs(t)<22.)&(s<8)&(s>-.02)
        if not np.any(ok):continue
        if trottoir:
            ligne=np.vstack([profil[:6],profil[27:]])
        else:ligne=profil[6:27]
        tv=(ligne[:,:2]-profil[17,:2])@V
        exact=np.interp(t[ok],tv,ligne[:,2])
        a=(1-smooth(0.,8.,s[ok]))*(1-smooth(15.27,22.,np.abs(t[ok])))
        z[ok]+=a*(exact-z[ok])
    return z

class Altitudes:
    def __init__(self,route,trottoir):
        self.route=route
        self.trottoir=trottoir
        a=samples(route.buffer(-.21,quad_segs=2))
        b=samples(trottoir.buffer(-.12,quad_segs=2))
        # La voie de remontée du quai Gailleton émerge de la trémie à 163 m.
        def filtre(xyz,ramp):
            x,y,z=xyz.T
            voie=(x>-300+.415*y)&(x<-287+.46*y)&(y<128)&(y>40)
            return xyz[(z>165.4)|(voie&ramp)]
        self.roulant=Surface(filtre(a,True),k=64,radius=1.15)
        self.pieton=Surface(filtre(b,False),k=38,radius=.78)
        # L'issue de la bretelle de bus est un passage inférieur, jamais une marche.
        self.bouche=LineString([coord(17362,0),coord(17485,-1)])
        self.edge=route.boundary.intersection(trottoir.boundary).difference(self.bouche.buffer(.015))
        self.berge=np.vstack([np.stack([b[:-1],b[1:]],axis=1) for b in berges().values()])
        self.murs=sh.STRtree(sh.linestrings(self.berge[:,:,:2]))
        edges=[g for g in components(self.edge) if g.geom_type=='LineString' and g.length>.002]
        self.edges=sh.STRtree(edges)
        from passages import passages
        self.zebras=sh.union_all([passages()[1],marronniers()])
        self.parvis=None

    def road(self,p):
        return raccord(p,self.roulant.query(p))

    def hauteur(self,p):
        h=np.full(len(p),.122)
        if self.zebras is not None:
            d=sh.distance(sh.points(p),self.zebras)
            h=.018+.104*smooth(.25,1.35,d)
        return h

    def nearest(self,p):
        pts=sh.points(p)
        idx=self.edges.nearest(pts)
        seg=self.edges.geometries[idx]
        return sh.get_coordinates(sh.get_point(sh.shortest_line(seg,pts),0))

    def ground(self,p):
        z=self.pieton.query(p)
        foot=self.nearest(p)
        d=np.linalg.norm(foot-p,axis=1)
        high=self.road(foot)+self.hauteur(foot)
        limite=.07+.065*d
        z=high+smooth(.19,1.75,d)*np.clip(z-high,-limite,limite)

        # Parement oriental de la bretelle du quai Gailleton. Le terrain au-delà
        # du mur est 3 m plus haut que la chaussée remontant de la trémie.
        rel=p-[-278.25,43.41]
        s=rel@np.array([.395,.919])
        t=rel@np.array([.919,-.395])
        rive=(s>=-.35)&(s<90.)&(t>2.65)&(t<16.)
        if rive.any():
            u,v=s[rive],t[rive]
            seuil=np.interp(u,[-1.,2.,26.,40.,55.,62.,75.,90.],
                              [167.9,166.32,166.28,166.5,167.03,167.6,168.83,169.91])
            haut=np.interp(u,[0.,20.,42.,60.,90.],[168.13,168.23,168.76,169.37,170.21])
            mur=seuil+(haut-seuil)*smooth(3.55,8.7,v)
            w=(1-smooth(62.,89.,u))
            z[rive]+=w*(mur-z[rive])
        # Jardin sur la dalle de couverture .1317, arrêt net au droit du linteau.
        portail=sh.get_coordinates(self.bouche)
        u=portail[0]-portail[1]
        delta=p-portail[1]
        nord=(-delta[:,0]*u[1]+delta[:,1]*u[0])/np.linalg.norm(u)
        dalle=Polygon([TUNNEL_OUEST[1],TUNNEL_OUEST[2],TUNNEL_EST[4],
                       TUNNEL_EST[3],TUNNEL_EST[2],TUNNEL_EST[1]])
        jardin=((s>-32.)&(nord<.009)&(t>=-18.)&(t<=12.0))|sh.contains_xy(dalle.buffer(.02),p[:,0],p[:,1])
        if jardin.any():
            roof=168.1+.012*t[jardin]
            z[jardin]=np.maximum(z[jardin],roof-.04*np.minimum(-nord[jardin],9.))
        # Calage sur le sommet des soutènements du fleuve.
        j=self.murs.nearest(sh.points(p))
        a=self.berge[j,0]
        u=self.berge[j,1]-a
        f=np.clip(np.sum((p-a[:,:2])*u[:,:2],axis=1)/np.maximum(np.sum(u[:,:2]**2,axis=1),1e-8),0.,1.)
        projection=a+f[:,None]*u
        distance=np.linalg.norm(p-projection[:,:2],axis=1)
        w=(1.-smooth(.03,1.8,distance))*smooth(.2,1.0,d)
        z+=w*(projection[:,2]-z)
        if self.parvis is not None:z=self.parvis.raccord(p,z,d)
        return raccord(p,z,trottoir=True)

