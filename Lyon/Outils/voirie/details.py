"""Finitions sans collision. Localisation des équipements par enveloppes PCRS.

Toutes les couches sont découpées triangle par triangle sur le support réellement
exporté. Les profils de fonte, calepinages et contrastes restent interprétés.
"""
from projection import *
from passages import passages,Repere,rectangle
from collections import Counter

def geo(g,dec=.002,mini=.002):
    if g.is_empty:return sh.Polygon()
    return clean(sh.set_precision(g,0),dec,mini)

def principal(g):
    """Repère du rectangle orienté minimal, origine au centre."""
    rect=sh.get_coordinates(g.minimum_rotated_rectangle)[:4]
    uv=np.roll(rect,-1,axis=0)-rect
    lens=np.linalg.norm(uv,axis=1)
    i=np.argmax(lens)
    c=rect.mean(axis=0)
    return Repere(c,c+uv[i]),lens.max(),lens.min()

def avaloir(g):
    """Fentes parallèles dans l'emprise de la grille, sur le petit axe."""
    rep,l,w=principal(g)
    n=max(3,round((l-.07)/.085))
    pas=(l-.07)/n
    x=np.arange(n)*pas-(l-.07-pas)*.5
    y0=w*.5-.035
    if y0<.018:return []
    if w>.35:
        lo,hi=np.tile([-y0,.014],n),np.tile([-.014,y0],n)
        x=np.repeat(x,2)
    else:
        lo,hi=np.full(len(x),-y0),np.full(len(x),y0)
    formes=sh.transform(sh.box(x-pas*.21,lo,x+pas*.21,hi),rep.xy)
    trou=sh.intersection(formes,g.buffer(-.024,quad_segs=2))
    return list(trou[sh.area(trou)>.0005])

def tampon(g):
    """Joint et rayons de fonte simplifiés, sans marque ou lettrage inventé."""
    rep,l,w=principal(g)
    if w<.17:return []
    joint=g.buffer(-.026,quad_segs=1).difference(g.buffer(-.044,quad_segs=1))
    result=polygones(joint)
    if w>.36:
        for i in range(6):
            a=i*np.pi/3
            r=Repere(rep.p,rep.p+[np.cos(a),np.sin(a)])
            result.append(rectangle(r,.236*w,0.,.209*w,.019))
        result+=polygones(Point(rep.p).buffer(.114*w,quad_segs=3))
    return result

def affleurants(supports,interdit):
    """Conserver les parties de chaque grille sur le ou les supports du relevé."""
    formes=[];fonte=[];decompte=Counter()
    for g,d in load('affleurantenveloppepcrs'):
        if not any(zone.intersects(g) for k,(sup,zone) in supports.items()):continue
        for obj in polygones(sh.make_valid(g),.008):
            objet=geo(obj.simplify(.005),.001)
            grille=d['idnatureaffleurant']=='01'
            for ligne in polygones(objet,.006):
                if not any(zone.intersection(ligne).area>.002 for sup,zone in supports.values()):continue
                if interdit.intersection(ligne).area>.70*ligne.area:
                    decompte['ecartes_conflits']+=1
                    continue
                formes.append(ligne)
                fonte.append(avaloir(ligne) if grille else tampon(ligne))
                decompte['grilles' if grille else 'plaques']+=1
    for role,(sup,zone) in supports.items():
        bases=[];motifs=[]
        for g,creux in zip(formes,fonte):
            if g.intersection(zone).area<.002:continue
            bases.append(g)
            motifs.extend(creux)
        # Refaire le cadre sur chaque niveau quand le PCRS coupe la bordure.
        sup.draper('fonte-'+role,bases,[80,78,73],.010,'metal',variation=3.0)
        sup.draper('fonte-'+role+'-creux',motifs,[32,31,29],.013,'metal',variation=1.5)
    print('Affleurants',dict(decompte))
    return dict(decompte)

def espaces_verts(trottoir):
    """Jardin sur la couverture .1317 et terre-plein planté du quai Gailleton."""
    jardin=Polygon([(-307.12,23.02),(-291.58,17.92),(-281.10,38.79),
                    (-297.16,44.82)]).buffer(-.27,join_style='mitre')
    median=Polygon(FPC[12677]).buffer(-.38,quad_segs=3)
    return geo(sh.union_all([jardin,median]).intersection(trottoir),.002,.08)

def trottoir_rose(trottoir):
    """Revêtement rose des trottoirs de la rive droite, confirmé sur les deux quais."""
    q=LineString(berges()['west'][:,:2])
    masque=q.buffer(15.,quad_segs=3)
    dalle=Polygon([(-309.24,19.90),(-289.24,13.08),(-278.4,39.2),
                   (-277.9,42.2),(-295.71,50.05)])
    # La bordure de la voie de remontée longe la paroi intérieure, restée brute.
    brut=LineString([(-289.24,13.08),(-280.87,45.97),(-272.74,65.58),
                     (-247.49,125.99),(-236.89,150.83)]).buffer(1.05)
    rose=trottoir.intersection(masque.union(dalle)).difference(brut).difference(Polygon(PCRS()[12018397]))
    return geo(rose,.002,.25)

def eveil(route,trottoir,obstacles):
    """Bandes d'éveil estimées à 45 cm de la bordure aux passages abaissés.
    Le format réduit aide à éviter de signaler des passages au milieu des îlots.
    """
    _,zones=passages()
    bande=route.buffer(.87,quad_segs=4).difference(route.buffer(.45,quad_segs=4))
    zone=zones.buffer(.45,quad_segs=3)
    h=bande.intersection(zone).intersection(trottoir).difference(obstacles.buffer(.13,quad_segs=2))
    surfaces=[]
    for g in polygones(h,.49):
        # Omettre les raccords très courbes et les petits bouts de chaussée.
        r,l,w=principal(g)
        if l<1.6 or w>2.82:continue
        shp=g.buffer(-.045,quad_segs=1).buffer(.045,quad_segs=1)
        surfaces.extend(polygones(shp.simplify(.008),.45))
    return surfaces

def plots(formes):
    """Points contrastants simplifiés au plus près des grandes traversées.
    L'orientation suit la bordure du trottoir, la pose n'est pas un levé.
    """
    result=[]
    for g in formes:
        rep,l,w=principal(g)
        if not (-440.<rep.p[0]<270.) or w>.63:continue
        # Quatre lignes en quinconce réduites à l'échelle de la vue conducteur.
        u,v=np.meshgrid(np.arange(-l*.5+.053,l*.5,.087),np.arange(-.148,.15,.098))
        u[1::2]+=.0435
        centres=rep.xy(np.c_[u.ravel(),v.ravel()])
        ok=sh.contains_xy(g.buffer(-.027),centres[:,0],centres[:,1])
        q=centres[ok,None,:]+np.array([[-.017,0],[0,.017],[.017,0],[0,-.017]])[None,:,:]
        if len(q):result.extend(sh.polygons(q))
    return result

def appliquer(chaussees,trottoirs,a,b,blanc,tram):
    vert=espaces_verts(b)
    rouge=trottoir_rose(b)
    # Il y a des arbres sur les pelouses et en retrait du trottoir. Seules les
    # fosses suffisamment visibles sur un sol minéral reçoivent un cadre.
    fosses=geo(arbres().intersection(b).difference(vert),.002,.24)
    cadre=geo(fosses.buffer(.085,join_style='mitre').intersection(b).difference(fosses),.002,.015)
    entourage=sh.union_all([vert,fosses,cadre])
    bandes=eveil(a,b,entourage)
    nplots=plots(bandes)
    bord=geo(a.buffer(.192,quad_segs=2).intersection(b).difference(entourage),.002,.015)
    trottoirs.draper('quais-roses',polygones(rouge),[156,125,118],.0035,'asphalt',variation=2.7)
    trottoirs.draper('platebandes',polygones(vert),[108,112,74],.005,'grass',variation=7.8)
    trottoirs.draper('fosses',polygones(fosses),[84,67,50],.005,'earth',variation=5.1)
    trottoirs.draper('cadres-fosses',polygones(cadre),[141,135,125],.009,'stone',variation=2.9)
    trottoirs.draper('chaperons',polygones(bord),[164,157,144],.007,'stone',variation=3.4)
    trottoirs.draper('bandes-eveil',bandes,[189,182,164],.008,'concrete',variation=1.7)
    trottoirs.draper('plots-eveil',nplots,[126,121,112],.011,'concrete',variation=1.)
    # Revêtements différenciés pour les accès secondaires traversants.
    # Sur la rue Mortier la teinte est une approximation à cause des arbres.
    pavements=[];teintes=[]
    for gid,g in [(24203,marronniers()),*traversants()]:
        teinte={24203:[143,135,119],775:[125,118,107],779:[101,99,94],1869:[151,144,131]}[gid]
        sections=polygones(geo(g.intersection(a).difference(tram),.002,.01))
        pavements+=sections
        teintes+=[teinte]*len(sections)
    chaussees.draper('paves-traversants',pavements,teintes,.0045,'stone',variation=3.5)
    inventaire=affleurants({'route':(chaussees,a),'trottoir':(trottoirs,b)},sh.union_all([blanc,tram,fosses,vert]))
    inventaire.update(dict(fosses=len(polygones(fosses)),cadres=len(polygones(cadre)),
                           bandes_eveil=len(bandes),plots_eveil=len(nplots),
                           rive_rose_m2=round(rouge.area,2),vert_m2=round(vert.area,2),
                           chaperons_m2=round(bord.area,2)))
    print('Détails',inventaire)
    save(CACHE/'details.json',json.dumps(inventaire,ensure_ascii=False,indent=2).encode())
    export('details.geojson',[(fosses,{'type':'terre'}),(vert,{'type':'jardin'}),(rouge,{'type':'quai'}),
                               (sh.union_all(bandes),{'type':'eveil'}),(sh.union_all(pavements),{'type':'traversant'})])
    return inventaire

if __name__=='__main__':
    a,b=wc('chaussees'),wc('trottoirs')
    b=geo(b.difference(wc('parvis')),.002,.01)
    appliquer(Support.lire(),Support.lire('trottoirs'),a,b,wc('marquages'),wc('tram'))

