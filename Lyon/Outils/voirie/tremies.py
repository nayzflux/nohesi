"""Niveau inférieur Courmont / Gailleton et ouvrages d'art .1317 et .1318."""
from projection import *
from passages import *

CADRE=LineString([coord(17362,0),coord(17485,-1)])
M1=LineString([(-309.25,0.),(-301.65,17.4),(-289.,47.4),(-246.58,148.66),
               (-244.57,154.3),(-227.28,201.65),(-212.74,252.37),(-200.98,300.)])
M2=LineString([(-300.79,0.),(-294.35,14.61),(-281.95,44.88)])

def terre_pleins():
    return M1.buffer(.54,join_style='mitre').union(M2.buffer(.53,join_style='mitre')).intersection(basse())

class NiveauBas:
    def __init__(self,crête):
        self.crête=crête
        domaine=basse()
        a=samples(domaine.buffer(-.44),'sol_naturel.tif')
        b=samples(domaine,'tremies.tif',step=1)
        # Rejeter les interpolations de la dalle haute et du pied des parois
        # à partir des cotes observées hors masque de tablier.
        z_ref=np.interp(a[:,1],[0.,16.,45.,75.,103.,150.,177.,201.,232.,260.,300.],
                [162.68,162.33,162.55,162.92,163.36,164.44,164.72,164.94,165.92,166.91,167.88])
        zone=ouvertures()
        sh.prepare(zone)
        garde=sh.contains_xy(zone,a[:,0],a[:,1])&(abs(a[:,2]-z_ref)<.79)
        a=a[garde]
        self.bas=Surface(np.vstack([a,b]),k=71,radius=1.2)
        self.controle=b
    def road(self,p):
        z=self.bas.query(p)
        distance=sh.distance(sh.points(p),CADRE)
        m=distance<3.
        if m.any():
            c=sh.get_coordinates(sh.get_point(sh.shortest_line(CADRE,sh.points(p[m])),0))
            ecart=self.crête.altitude(c)-self.bas.query(c)
            z[m]+=ecart*(1-smooth(.03,3.,distance[m]))
        return z

def faces_paroi(xy,bas,haut,reverse=False):
    """Le sens positif donne la face visible à droite du profil parcouru."""
    n=len(xy)
    i=np.arange(n-1)
    v=np.c_[np.vstack([xy,xy]),np.r_[bas,haut]]
    f=np.vstack([np.c_[i,i+1,i+1+n],np.c_[i,i+1+n,i+n]]).astype(np.int32)
    return v, f[:,::-1] if reverse else f

def assembler(liste):
    n=0;vertices=[];faces=[]
    for v,f in liste:
        vertices.append(v);faces.append(f+n)
        n+=len(v)
    return np.vstack(vertices),np.vstack(faces)

def parements(niveau,haut_road,haut_ground):
    route=wc('chaussees')
    def dessus(p):
        a=sh.covers(route,sh.points(p))
        z=haut_ground.altitude(p)
        if a.any():z[a]=haut_road.altitude(p[a])
        return z
    # Façades verticales latérales, les trois bouchettes de niveau bas restent ouvertes.
    walls=[]
    for trace,reverse in [(TUNNEL_OUEST,False),(TUNNEL_EST[:3],True),(TUNNEL_EST[3:],True)]:
        q=sh.get_coordinates(LineString(trace).segmentize(.65))
        z0=niveau.road(q)
        z1=dessus(q)
        # Sur les parois du portail sud, la chaussée de bus s'élève à l'est.
        if reverse:
            z1=np.maximum(z1,z0+.1)
        walls.append(faces_paroi(q,z0-.18,z1+.015,reverse))
    # Sous-faces. Les deux extrémités suivent exactement les lignes des ouvertures.
    segments=[
        [TUNNEL_OUEST[1],TUNNEL_OUEST[2],TUNNEL_EST[4],TUNNEL_EST[3],TUNNEL_EST[2],TUNNEL_EST[1]],
        [TUNNEL_OUEST[3],TUNNEL_OUEST[4],TUNNEL_EST[8],TUNNEL_EST[7]]
    ]
    for idx,points in enumerate(segments):
        dalle=Polygon(points)
        def dessus_ouvrage(q):
            h=dessus(q)
            if idx==0:
                # Le plan horizontal du jardin assure la couverture de la voie montante.
                h=np.maximum(h,167.68+.008*(q[:,1]-14.))
            return h
        def plafond(q):
            return dessus_ouvrage(q)-(.49 if idx==0 else .60)
        q,f=trianguler(dalle,1.5)
        v=np.c_[q,plafond(q)]
        walls.append((v,f[:,::-1]))
        bord=[(points[-1],points[0]),(points[1],points[2])]
        if idx==0:bord+= [(points[2],points[3]),(points[3],points[4])]
        for a,b in bord:
            q=sh.get_coordinates(LineString([a,b]).segmentize(.65))
            walls.append(faces_paroi(q,plafond(q)-.01,dessus_ouvrage(q)+.02,True))
        clearance=plafond(q)-niveau.road(q)
        print('Hauteur libre dernier linteau',idx,round(float(clearance.min()),2))
    v,f=assembler(walls)
    color=coloration(v,[133,128,118],4.)
    enregistrer('murs-tremies',v,f,color,'concrete','barrier')

def ouvrages(repertoire=MESH):
    haut_road=Support.lire(dossier=repertoire)
    haut_ground=Support.lire('trottoirs',dossier=repertoire)
    niveau=NiveauBas(haut_road)
    med=terre_pleins()
    a=clean(basse().difference(med),.002)
    v,f=surface('tremies',a,niveau.road,ASPHALT,'asphalt','road',1.25)
    diag=diagnostic(v,f)
    support=Support(v,f)
    # Largeurs de séparation relevées au PCRS, relief de la bordure estimé.
    q,f=trianguler(med,.75)
    data=[(np.c_[q,niveau.road(q)+.115],f)]
    for g in components(sh.orient_polygons(med)):
        q=sh.get_coordinates(g.boundary.segmentize(.65))
        z=niveau.road(q)
        data.append(faces_paroi(q,z-.06,z+.115))
    v,f=assembler(data)
    enregistrer('separateurs',v,f,coloration(v,[153,145,131],3.),'concrete','barrier')
    parements(niveau,haut_road,haut_ground)
    # Les voies principales portent deux files de chaque côté de la séparation.
    motifs=[]
    for sgn in [-1,1]:
        centre=M1.offset_curve(sgn*3.90,join_style='mitre')
        for s in np.arange(2.,centre.length,13.):
            motifs.append(bande_sous_voie(substring(centre,s,min(s+3.,centre.length)),.11))
        rive=M1.offset_curve(sgn*.78,join_style='mitre')
        motifs.append(bande_sous_voie(rive,.125))
    support.draper('tremies-peinture',motifs,variation=4.)
    # Contrôles dans l'axe des cinq couloirs levés.
    rails=json.loads((ROOT/'Cache/releves/tremies.geojson').read_bytes())['features']
    for ft in rails:
        p=np.array(ft['geometry']['coordinates'])-[*O,0]
        dz=support.altitude(p[:,:2])-p[:,2]
        print(ft['properties']['couloir'],'écart médian et max aux profils',np.round(np.percentile(abs(dz),[50,100]),3))
    return support

def bande_sous_voie(l,w):
    return l.buffer(.5*w,cap_style='flat')

if __name__=='__main__':ouvrages()

