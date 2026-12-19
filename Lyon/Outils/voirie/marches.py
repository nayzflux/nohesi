"""Volées d'escalier et rampe devant l'Hôtel-Dieu, quai Jules Courmont."""
from maillages import *
from tremies import assembler,faces_paroi
from shapely import affinity

class Parvis:
    def __init__(self):
        # p = origine + u * tangente du mur + d * normale vers le Rhône.
        with np.load(ROOT/'Cache/hotel/marches.npz') as data:
            self.origine=data['A']-O
            self.base=np.stack([data['T'],data['N']])
            u,z,d,c,iv=data['uzd_cls_int'].T
        valide=(u>=1.8)&(u<65.4)&(d>=-.15)&(d<12.30-.024*u)&(c==2.)
        self.points=np.c_[u[valide],d[valide],z[valide]]
        src=json.loads((ROOT/'Donnees/rhone/marcheescalierpcrs.geojson').read_bytes())
        self.levés={}
        for f in src['features']:
            gid=f['properties']['gid']
            if 12018418<=gid<=12018444:
                p=np.asarray(f['geometry']['coordinates']).reshape(-1,3)[:,:2]-O
                self.levés[gid]=self.local(p)
        fronts=[self.levés[i] for i in range(12018433,12018445)]
        fronts.append(fronts[-1][14:][::-1].copy())
        fronts[-2]=fronts[-2][:14]
        self.bas=[]
        for q in fronts:
            # La ligne terminale de chaque marche est la petite contremarche de retour.
            u0=q[0,0]
            q=q[1:] if (q[-1,1]>=q[-2,1]-.12) else q[1:-1]
            q=q[np.r_[True,np.diff(q[:,0])>.1]]
            self.bas.append(np.vstack([[u0,-3.],q,[68.,q[-1,1]]]))
        # Marches bordant la chaussée. Les dernières sont interrompues à la jonction de la rampe.
        self.haut=[]
        for k in range(16):
            x=np.array([0.,8.5,25.4,35.3,46.,51.4,56.6,60.7,66.,68.])
            d=np.array([12.,11.82,11.43,11.20,10.89,10.76,10.61,10.49,10.33,10.28])-.30*k
            self.haut.append(np.c_[x,d])
        # Zone d'ajustement de la jonction avec le trottoir continu, hors chaussée.
        self.limite=Polygon([(1.8,-1.),(65.4,-1.),(65.4,10.54),(45.,11.15),(22.,11.86),(1.8,12.30)])
    def local(self,p):return (p-self.origine)@self.base.T
    def monde(self,q):return self.origine+q@self.base
    def emprise(self,trottoir):
        g=sh.transform(self.limite,self.monde)
        return clean(trottoir.intersection(g),.002)
    def indice(self,p):
        u,d=p.T
        bas=sum(((u<q[0,0])|(d>=np.interp(u,q[1:,0],q[1:,1]))).astype(np.int32) for q in self.bas)
        haut=sum((d<np.interp(u,q[:,0],q[:,1])).astype(np.int32) for q in self.haut)
        return bas,haut
    def hauteur(self,p,bas=None,haut=None):
        u,d=p.T
        if bas is None:bas,haut=self.indice(p)
        sol=167.905-.009*np.minimum(d,3.)
        rampe=np.maximum(sol,169.817-.0436*(u-8.49)+.0125*(d-7.))
        rue=np.interp(u,[1.8,9.,16.,22.,26.,32.,38.,44.,50.,56.,60.,65.4],
                        [170.045,170.00,169.96,169.91,169.84,169.66,169.49,169.34,169.14,168.94,168.81,168.63])
        coin=.014*d*(1.-smooth(5.,11.,u))*bas/13
        cote=np.maximum(np.minimum(sol+.1535*bas+coin,rampe),np.minimum(rue,170.08-.152*haut))
        return cote
    def raccord(self,xy,z,dist_route):
        uv=self.local(xy)
        valide=(uv[:,0]>-2)&(uv[:,0]<72.)&(uv[:,1]>-3.)&(uv[:,1]<14.5)
        if not valide.any():return z
        p=uv[valide]
        d=sh.distance(sh.points(p),self.limite)
        # Rattrapage plus doux au nord de la façade que contre la bordure du quai.
        r=np.where(p[:,0]>65.,4.5,1.35)
        alpha=(1.-smooth(0.,r,d))*smooth(.12,.58,dist_route[valide])
        z[valide]+=alpha*(self.hauteur(p)-z[valide])
        return z

    def construire(self,patch):
        from projection import Support
        limite=sh.transform(patch,self.local)
        # Nœuds des nez de marche et cellules de l'ordre du mètre sur les paliers.
        reseau=[limite.boundary]
        reseau.extend(LineString(q) for q in self.bas+self.haut)
        reseau.extend(LineString([(u,-1.2),(u,13.)]) for u in np.arange(2.51,65.4,.78))
        reseau.extend(LineString([(1.2,d),(66.,d)]) for d in np.arange(-.055,12.3,.81))
        parties=sh.get_parts(sh.polygonize(sh.get_parts(sh.union_all(reseau,grid_size=.0005))))
        ok=sh.contains(limite,sh.point_on_surface(parties))&(sh.area(parties)>.000001)
        pieces=parties[ok]
        pts=sh.get_coordinates(sh.point_on_surface(pieces))
        bas,haut=self.indice(pts)
        tris,i=sh.get_parts(sh.constrained_delaunay_triangles(pieces),return_index=True)
        uv=sh.get_coordinates(tris).reshape(-1,4,2)[:,:3].reshape(-1,2)
        h=self.hauteur(uv,np.repeat(bas[i],3),np.repeat(haut[i],3))
        v,f=indices(np.c_[self.monde(uv),h].reshape(-1,3,3))
        f=ccw(v,f)
        sup=Support(v,f)
        ctr=self.points
        m=sh.contains_xy(limite,ctr[:,0],ctr[:,1])
        resid=sup.altitude(self.monde(ctr[m,:2]))-ctr[m,2]
        print('Escalier, N et écarts absolus p50/p90/p95/p99',len(resid),np.round(np.percentile(abs(resid),[50,90,95,99]),3))
        murs=contremarches(v,f)
        n=len(f)
        f=np.vstack([f,murs])
        color=coloration(v,[167.,162.,151.],3.)
        enregistrer('marches-hotel-dieu',v,f,color,'stone','ground')
        print('Contremarches',len(f)-n,'triangles verticaux')
        return dict(n=int(len(resid)),p50=float(np.median(abs(resid))),p95=float(np.percentile(abs(resid),95)))

    def bilan(self):
        p=self.points[:,:2]
        resid=self.hauteur(p)-self.points[:,2]
        print('LiDAR, N et résidus p50/p90/p95/p99',len(resid),np.round(np.percentile(abs(resid),[50,90,95,99]),3))
        for a,b in [(1.8,4.8),(4.8,8.5),(8.5,14.),(14.,25.),(25.,45.),(45.,60.),(60.,66.)]:
            sel=(p[:,0]>=a)&(p[:,0]<b)
            vals=[]
            for j in np.arange(0.,12.,1.):
                ids=sel&(p[:,1]>=j)&(p[:,1]<j+1.)
                vals.append(int(100*np.median(resid[ids])) if np.any(ids) else -99)
            print(a,vals)
def contremarches(v,f):
    """Combler les ruptures entre deux paliers adjacents sans collision horizontale dupliquée."""
    _,idx=np.unique(v[:,:2],axis=0,return_inverse=True)
    faces=[]
    edges={}
    for tri in f:
        for i,j in [(tri[0],tri[1]),(tri[1],tri[2]),(tri[2],tri[0])]:
            key=(idx[j],idx[i])
            other=edges.pop(key,None)
            if other is None:
                edges[idx[i],idx[j]]=i,j
                continue
            b,a=other
            if (i,j)==(a,b):continue
            if v[i,2]+v[j,2]<v[a,2]+v[b,2]:
                i,j,a,b=b,a,j,i
            if i!=a:faces.append((a,b,i))
            if j!=b:faces.append((i,b,j))
    return np.asarray(faces,dtype=np.int32).reshape(-1,3)

if __name__=='__main__':
    p=Parvis()
    p.bilan()
    p.construire(p.emprise(wc('trottoirs')))

