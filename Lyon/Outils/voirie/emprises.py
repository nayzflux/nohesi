"""Lyon, voirie détaillée. Découpage des bordures du FPC et du PCRS.

Toutes les coordonnées de travail sont des mètres Lambert-93 décalés de O.
Les seuls points de raccord saisis ici ont été relus sur l'orthophoto 2023
et le PCRS de la Métropole. Les emprises exportées retrouvent le repère absolu.
"""
from carto import O,ROOT,CACHE,DATA,Map,LineString,box,components,shift,load,in_box,sh,np,json,functools
from acquisition import save
from shapely.geometry import Polygon, Point
from shapely.ops import substring

AXE=LineString([(-660,328),(-438,247),(-237,177),(-12,91),(45,67),(255,-30),(660,-217)])
LIMITE=box(-648,-348,648,548)
EAU=sh.union_all([g for g,_ in load('fpcplandeau')])
OUV={p['gid']:g for g,p in load('fpcpont')}
FPC={p['gid']:next(components(g)) for g,p in load('fpcbordchaussee')}
PCRS=functools.lru_cache(maxsize=1)(lambda:{p['gid']:next(components(g)) for g,p in load('limitevoiriepcrs') if g.length<5000})
PONT=json.loads((ROOT/'Cache/pont/raccords.json').read_bytes())
PROFILS={k:np.asarray(p)-[*O,0.] for k,p in PONT.items()}
OUEST,EST=PROFILS['ouest'],PROFILS['est']
U=(EST[17,:2]-OUEST[17,:2]);U/=np.linalg.norm(U)
V=np.array([-U[1],U[0]])
PONT_POLY=Polygon([OUEST[0,:2],OUEST[-1,:2],EST[-1,:2],EST[0,:2]])

def cote(profil,dist=0):
    """Demi-plan des culées ouest/est, décalé vers la terre."""
    sign=-1. if profil is OUEST else 1.
    origine=profil[17,:2]
    return Polygon([origine+U*sign*s+V*t for s,t in [(dist,-1000),(1100,-1000),(1100,1000),(dist,1000)]])

def polygones(geo,min_area=1e-4):
    return [g for g in components(geo) if g.geom_type=='Polygon' and g.area>=min_area]

def clean(geo,precision=.002,min_area=.0001):
    geo=sh.set_precision(sh.make_valid(geo),grid_size=precision)
    return sh.union_all(polygones(geo,min_area))

def wc(layer):
    x=sh.union_all([g for g,p in load(layer)])
    return sh.buffer(x,0)

def export(path, items):
    collection={'type':'FeatureCollection','crs':{'type':'name','properties':{'name':'urn:ogc:def:crs:EPSG::2154'}},'features':[]}
    for geo,metadata in items:
        for obj in polygones(geo):
            geom=json.loads(sh.to_geojson(sh.set_precision(shift(obj,O),.001)))
            collection['features'].append({'type':'Feature','properties':metadata,'geometry':geom})
    save(CACHE/path,json.dumps(collection,ensure_ascii=False,separators=(',',':')).encode())

def coord(gid,idx):
    return FPC[gid].coords[idx]

def pcrs_ligne(*gids):
    """Concaténer les chaînages PCRS avec signe pour le sens du levé."""
    return LineString([p for gid in gids for p in list(PCRS()[abs(gid)].coords)[::1 if gid>0 else -1]])

def ajuster(g,*gids):
    l=pcrs_ligne(*gids)
    a=g.project(Point(l.coords[0]))
    b=g.project(Point(l.coords[-1]))
    assert a<b
    return LineString([*substring(g,0,a).coords,*l.coords,*substring(g,b,g.length).coords])

def contour_trame():
    # Empreintes FPC conservées à 2 cm de la géométrie d'origine au plus.
    select={-1:(OUEST,{17916:26,17362:6}),1:(EST,{14523:26,15955:6})}
    result=[]
    for gid,g in FPC.items():
        if gid in {19045,17564,17565}:continue   # terre-pleins et voies inférieures traités à part
        if gid==16406:
            # Dernier contour du terre-plein, y compris les deux passages abaissés.
            est=PCRS()[12024182]
            sommet=est.project(Point(-182.44,335.07))
            g=LineString([*substring(est,sommet,est.length).coords,
                          *pcrs_ligne(12024087,12024086,12024152,12024151).coords])
        # Reprise des avancées de trottoir, encoches de stationnement et fosses.
        if gid==16443:
            a=g.project(Point(-247.18,195.89))
            g=LineString([*substring(g,0,a).coords,*pcrs_ligne(12024147,12024146).coords])
        elif gid==17916:
            g=ajuster(g,12024085)
        elif gid==15165:
            g=ajuster(g,13624734,13624843,13624875,-14268176,-12164554,-14361266,-13631810)
        elif gid==14772:
            g=ajuster(g,-13625811)
        elif gid==14637:
            g=substring(g,g.project(Point(PCRS()[13625585].coords[-1])),g.length)
        # Le relevé du tablier LiDAR a priorité à la couture. Raccorder en 4 m.
        for sign,(profil,gids) in select.items():
            if gid in gids:
                seuil=cote(profil,4.)
                g=g.intersection(seuil)
                joint=profil[gids[gid],:2]
                pt=sh.shortest_line(Point(joint),g).coords[-1]
                result.append(LineString([pt,joint,joint-sign*U*2]))
        result.append(g.simplify(.018))
    def lien(*points):
        result.append(LineString(points))
    # Lacunes du FPC. Mesures complémentaires PCRS ou orthophoto.
    lien(coord(17883,0),(-561.0,352))                     # Émile Zola
    lien((-561.3,351),(-567.43,318.31),(-569.63,306.53),(-567.95,305.92),(-568.44,302.87),
         (-569.96,301.17),(-572.28,301.08),(-660,333.36))
    lien(coord(17486,0),(-390.5,175))                    # rue sous la Barre
    lien(coord(17486,-1),(-385.1,175))
    b=pcrs_ligne(12164555,14268145,13625585)           # sud du cours Gambetta
    debut=b.project(Point(coord(14665,0)))
    fin=FPC[14637].interpolate(FPC[14637].project(Point(b.coords[-1]))).coords[0]
    lien(coord(14665,0),*substring(b,debut,b.length).coords,fin)
    lien(coord(14637,-1),(392,-159.4))
    lien(coord(16077,-1),(279,-102.1))
    lien(coord(15166,0),(425,-59.6))
    lien(coord(19589,-1),coord(15008,-1))                # nord du cours Gambetta
    lien(coord(19589,0),(512,-83.3))
    lien(coord(15827,-1),(460.26,-131.61),(457.62,-130.39),(450.41,-127.11),(449.11,-127.26),
         (446.82,-128.73),(444.34,-130.36),(442.29,-131.86),(443.3,-133.5),(429.88,-143.29),(403,-162.9))
    lien(coord(12920,0),coord(19592,-1))
    lien(coord(12920,-1),coord(19592,0))
    lien(coord(14772,-1),(478,-215.2))
    lien(coord(15827,0),(480,-200.5))
    lien(coord(16159,-1),(622,-282.7))
    # Courmont et Gailleton, limite de l'encaissement entre voies hautes.
    lien(coord(17485,-1),coord(17362,0))
    lien(coord(17563,-1),coord(19219,-1))
    lien(coord(19219,0),coord(19219,-1))
    # La plateforme du tram est traitée séparément pour les traversées de voies.
    return result

def contour_domaine():
    bande=AXE.buffer(34,cap_style='flat',join_style='mitre')
    # Allonger les deux carrefours structurants dans le sens des quais.
    ouest=Polygon([(-367,0),(-271,0),(-215,110),(-178,199),(-145,300),(-247,300),(-332,68),(-367,50)])
    est=LineString([(-6,-45),(45,67),(67,124),(79,210)]).buffer(31,cap_style='flat')
    peri=LineString([(220,-74),(243,-24),(255,55)]).buffer(23,cap_style='flat')
    domaine=sh.union_all([bande,ouest,est,peri]).intersection(LIMITE)
    return domaine.intersection(cote(OUEST)),domaine.intersection(cote(EST))

def cellules(domaine,lines,point):
    network=sh.union_all([domaine.boundary]+[l for l in lines if l.intersects(domaine)],grid_size=.003)
    polys=sh.polygonize(sh.get_parts(network))
    road=next(g for g in polys.geoms if g.covers(Point(point)))
    return road

def directions():
    """Terre-pleins du cours Gambetta saisis sur les lignes PCRS.

    Interruptions de niveau à construire séparément aux traversées.
    """
    # Lignes principales des îlots PCRS 13635033, 13635047, 13635078, 13635446,
    # 13635466, 13635513, 13664906-9, 12163768, 12163778, 12164535, 13630715...
    a=Polygon([(7.84,81.48),(22.33,75.31),(22.62,75.14),(30.17,71.92),(36.48,69.23),
               (37.25,69.33),(37.77,69.91),(37.76,70.76),(37.24,71.31),(30.97,73.72),
               (23.29,76.71),(8.27,82.59)])
    b=Polygon([(53.74,62.09),(53.87,63.),(54.7,63.59),(55.29,63.33),(59.31,61.66),
               (86.4,49.17),(91.74,46.66),(96.,44.71),(160.26,14.61),(159.94,13.92),
               (157.95,12.84),(157.26,12.62),(151.29,15.34),(95.03,42.48),(90.8,44.45),
               (85.61,46.85),(58.3,59.47),(54.23,61.38)])
    c=Polygon([(161.69,11.07),(162.32,11.36),(164.95,12.79),(173.38,8.95),(178,6.84),
               (191.15,.70),(211.69,-8.78),(229.26,-17.16),(232.84,-18.57),(233.49,-19.69),
               (232.92,-20.74),(231.99,-20.96),(226.27,-18.29),(222.63,-16.63),
               (201.43,-6.84),(190.20,-1.60),(177.94,4.05),(171.02,6.27),(161.91,10.48)])
    d=Polygon(list(PCRS()[12018397].coords))
    return clean(sh.union_all([a,b,c,sh.make_valid(d)]))

def voie_tram():
    """Axe du T1 à Gabriel-Péri. Complétion du trou entre deux levés PCRS.

    Au sud, milieu des deux rails centraux 16015858/16015868.
    Au nord, milieu des deux rails centraux 14358040/14358041.
    Dans le carrefour, arc relevé sur l'orthophoto 2023 et bords de plateforme.
    """
    from scipy.interpolate import CubicHermiteSpline
    xy=np.array([(210.37,-89.12),(226.815,-53.19),(234.68,-35.87),
                 (244.06,-12.56),(247.0,6.34),(246.37,21.48),(241.41,62.76)])
    direction=[.456,.456,.456,.285,.019,-.120,-.120]
    y=np.linspace(xy[0,1],xy[-1,1],305)
    x=CubicHermiteSpline(xy[:,1],xy[:,0],direction)(y)
    return LineString(np.c_[x,y]).simplify(.004)

def chaussee_brute():
    lines=contour_trame()
    west,east=contour_domaine()
    g=sh.union_all([cellules(west,lines,(-297,200)),cellules(east,lines,(46,67))])
    rails=voie_tram().buffer(3.2,cap_style="flat").intersection(east)
    return clean(g.difference(directions()).union(rails),min_area=.1)

def berges():
    """Terminer les trottoirs sur les lignes de crête des murs du Rhône."""
    items=json.loads((ROOT/'Cache/rhone/limites-hautes.geojson').read_bytes())['features']
    banks={}
    for f in items:
        bank=f['properties']['bank']
        p=np.array(f['geometry']['coordinates'])-[*O,0]
        profil=OUEST if bank=='west' else EST
        for q in profil[[0,-1]]:
            i=np.argmin(np.linalg.norm(p[:,:2]-q[:2],axis=1))
            if np.linalg.norm(p[i,:2]-q[:2])>.25:raise ValueError('Culée incohérente')
            p[i,:3]=q
        banks[bank]=p
    return banks

def terre():
    a,b=berges().values()
    if a[0,0]>b[0,0]:a,b=b,a
    west=Polygon([(-1000,-1000),(-780,-1000),*a[:,:2],(-50,1000),(-1000,1000)])
    east=Polygon([(1000,-1000),(-510,-1000),*b[:,:2],(140,1000),(1000,1000)])
    return west.union(east).difference(PONT_POLY)

def ouvertures():
    """Portails et murs des trémies relevés sur les ruptures 154415/154443.

    Limites par les façades internes. Les têtes des murs restent sur le niveau haut.
    """
    nord=Polygon([(-235.86,204.76),(-220.12,198.81),(-216.31,210.44),(-211.3,227.42),
                  (-192.98,295.16),(-192.59,300.),(-208.42,300.),(-209.14,298.81),
                  (-214.1,275.28),(-226.43,231.54)])
    sud=Polygon([(-236.89,150.83),(-250.92,156.51),(-295.71,50.05),(-280.87,45.97),
                 (-272.74,65.58),(-247.49,125.99)])
    aval=Polygon([(-318.29,0.),(-295.58,0.),(-289.24,13.08),(-309.24,19.90)])
    return sh.union_all([nord,sud,aval])

TUNNEL_OUEST=[(-318.29,0.),(-309.24,19.9),(-295.71,50.05),(-250.92,156.51),
              (-235.86,204.76),(-226.43,231.54),(-214.1,275.28),(-209.14,298.81),(-208.42,300.)]
TUNNEL_EST=[(-295.58,0.),(-289.24,13.08),coord(17362,0),coord(17485,-1),(-280.87,45.97),
            (-272.74,65.58),(-247.49,125.99),(-236.89,150.83),(-220.12,198.81),
            (-216.31,210.44),(-211.3,227.42),(-192.98,295.16),(-192.59,300.)]

def basse():
    return Polygon([*TUNNEL_OUEST,*reversed(TUNNEL_EST)])

def arbres():
    """Emprises des fosses. L'implantation est fournie par l'inventaire des arbres."""
    fichier=ROOT/'Cache/arbres/emprises.geojson'
    if not fichier.exists():
        return sh.Polygon()
    result=[]
    domaine=sh.union_all(contour_domaine()).buffer(1)
    sh.prepare(domaine)
    for f in json.loads(fichier.read_bytes())['features']:
        xy=np.asarray(f['geometry']['coordinates'][:2])-O
        props=f['properties']
        r=props.get('rayon',.7)
        g=Point(xy)
        if not domaine.covers(g):continue
        s=AXE.project(g)
        u=np.asarray(AXE.interpolate(s+1).coords[0])-np.asarray(AXE.interpolate(s-1).coords[0])
        u/=np.linalg.norm(u)
        v=np.array([-u[1],u[0]])
        result.append(Polygon([xy+r*(u*a+v*b) for a,b in [(-1,-1),(-1,1),(1,1),(1,-1)]]))
    return sh.union_all(result)

def parking():
    """Emprise des deux accès au parking sous le quai, fournis par Courmont."""
    from shapely.geometry import shape
    src=json.loads((ROOT/'Cache/courmont/ouvertures.geojson').read_bytes())
    return sh.union_all([shift(shape(f['geometry'])) for f in src['features']])

def marronniers():
    # Secteur piéton de plain-pied au débouché sur la rue de la Barre.
    return Polygon([(-395,179),(-385.5,179),(-375.2,218.15),(-382.3,219.8)])

def traversants():
    """Accès de rues secondaires à travers les trottoirs, identifiés dans le PVO.
    Profil traversant continu conservé sur les trois débouchés."""
    return [
        (775,Polygon([(162.55,20.44),(166.69,29.56),(169.,34.5),(172.61,32.85),
                      (170.21,27.87),(166.,18.86)])),
        (1869,Polygon([(200.5,-54.78),(203.17,-55.82),(211.,-59.54),(213.22,-62.2),
                       (217.02,-55.65),(214.56,-54.39),(205.84,-50.45),(202.8,-49.1)])),
        (779,Polygon([(228.,29.98),(239.3,24.07),(242.95,24.47),(246.,22.84),
                      (246.,28.38),(242.93,29.),(233.61,31.25),(229.13,33.91)]))
    ]

def annexes():
    """Petits accès couverts par la canopée au croisement Vendôme / Victor-Basch.
    Rive intérieure suivant PCRS 14268198, 14265045, 14268136 et 14265026."""
    basch=Polygon([(619.25,-204.4),(621.57,-212.43),(622.53,-216.39),
                    (624.18,-220.11),(626.47,-223.48),(629.33,-226.38),
                    (631.49,-227.90),(634.68,-229.56),(638.10,-230.65),
                    (639.87,-230.97),(645.9,-230.68),(645.,-225.03),
                    (640.89,-225.28),(637.85,-224.72),(636.38,-224.25),
                    (633.26,-222.39),(631.85,-221.25),(630.56,-219.97),
                    (629.31,-217.84),(628.27,-215.60),(627.46,-213.26),(626.31,-208.24)])
    vendome=Polygon([(618.5,-188.51),(623.39,-190.78),(625.99,-191.46),
                      (627.82,-191.50),(629.35,-191.11),(631.43,-190.27),
                      (633.09,-189.07),(633.74,-188.27),(634.44,-186.9),
                      (634.84,-185.41),(634.97,-183.86),(639.01,-183.3),
                      (641.4,-199.81),(629.,-196.66)]).difference(Polygon(PCRS()[14268198]))
    est=Polygon([(640.,-188.),(646.31,-189.02),(650.,-190.59),
                 (650.,-194.66),(645.42,-193.22),(640.,-194.44)])
    return sh.union_all([basch,vendome,est]+[g for gid,g in traversants()])

def emprises():
    secteur=clean(sh.union_all(contour_domaine()).intersection(terre()).difference(ouvertures()),.003)
    bati=clean(wc('fpcilot'),.003)
    brute=chaussee_brute().intersection(secteur).difference(ouvertures().buffer(.4)).difference(bati)
    places=sh.union_all([OUV[1317],
        box(-322,145,-174,275),box(-43,44,109,128),box(208,-66,287,8),
        Polygon([(-450,231),(-427,273),(-396,265),(-417,221)])])
    # Emprises supérieures des parvis proches et des trottoirs d'accompagnement.
    parvis=places.intersection(brute.buffer(20,quad_segs=5))
    sol=clean(brute.buffer(10.3,quad_segs=5).union(parvis).intersection(secteur).difference(bati),.003,.25)
    # Les voies secondaires s'arrêtent à la limite du masque partagé avec la voirie
    # régionale. Ni expansion du périmètre ni écrasement des arbres existants.
    brute=clean(brute.union(annexes().intersection(sol)),.003)
    sol=clean(sol.difference(parking()),.003,.25)
    fosses=clean(arbres().intersection(sol),.003)
    route=clean(brute.difference(fosses.buffer(.13,join_style="mitre")).intersection(sol),.003,.1)
    trottoir=clean(sol.difference(route),.003,.05)
    return route,trottoir

def publier(route,trottoir):
    export('chaussees.geojson',[(route,{'role':'road','rev':2})])
    export('trottoirs.geojson',[(trottoir,{'role':'ground','rev':2})])
    # Réserver aussi les descentes LPA à l'intérieur de la découpe photographique.
    lpa=parking().intersection(trottoir.buffer(.01).convex_hull)
    export('masque.geojson',[(clean(route.union(trottoir).union(basse()).union(lpa),.003),{'role':'voirie'})])
    export('ouvrages.geojson',[(basse(),{'role':'road','niveau':'tremie'})])
    export('ouvertures.geojson',[(ouvertures(),{'type':'portails'})])

def controle(geos):
    for name,bounds,r in [('presquile',(-650,79,-166,361),2.6),('guillotiere',(-35,-114,300,188),3),('gambetta',(230,-260,651,26),2.6)]:
        m=Map(bounds,r)
        m.ortho(.83)
        for g,c in geos:
            m.draw(g,c,1,.65,True)
        m.layer('fpcbordchaussee',(80,232,245),1)
        m.layer('fpcilot',(100,80,74),1)
        m.grid(50)
        m.save('test-'+name+'.jpg')

if __name__=='__main__':
    a,b=emprises()
    print('Surface roulable et piétonne (m²)',round(a.area),round(b.area))
    print('Recouvrement',round(a.intersection(b).area,6))
    print('Contour mitoyen (m)',round(a.boundary.intersection(b.boundary).length,2),round(a.length,2))
    publier(a,b)
    import sys
    if '--diagnostic' in sys.argv:controle([(a,(136,110,56)),(b,(98,154,119))])

