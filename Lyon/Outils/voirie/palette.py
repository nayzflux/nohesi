"""Couleurs de trottoir guidées par les revêtements du PVO de la Métropole."""
from emprises import *

PALETTE={
    'Asphalte':(119,117,112),'Béton Bitumineux':(111,108,102),
    'Béton Bitumineux spécial':(116,109,102),'Béton Désactivé':(157,146,130),
    'Sable ou stabilisé':(166,151,126),'Dalles Pavés Granit':(153,148,140),
    'Dallage':(157,149,137),'Pavés':(145,137,123),'Dalles Pavés':(153,144,131),
}
def teintes(p):
    """Classer le côté droit/gauche par rapport au sens de numérisation.
    L'axe PVO renseigne un type par tronçon, pas le contour exact des matériaux.
    """
    lines=[];palette=[]
    for g,d in load('pvochausseetrottoir'):
        if not g.intersects(LIMITE) or d['gid'] in {34698,45257,4673,4674}:continue
        noms=[d['revetementtrottoirdroit'],d['revetementtrottoirgauche']]
        if not any(n in PALETTE for n in noms):continue
        for line in components(g):
            if line.geom_type!='LineString':continue
            u=sh.get_coordinates(line)
            for a,b in zip(u[:-1],u[1:]):
                if np.linalg.norm(b-a)<.05:continue
                lines.append([a,b])
                palette.append([PALETTE.get(n,(135,130,120)) for n in noms])
    lines=np.asarray(lines)
    index=sh.STRtree(sh.linestrings(lines))
    j=index.nearest(sh.points(p))
    a=lines[j,0]
    u=lines[j,1]-a
    v=p-a
    gauche=(u[:,0]*v[:,1]>u[:,1]*v[:,0])
    c=np.asarray(palette,dtype=float)[j,gauche.astype(int)]
    # Sur les parvis et les îlots, repli sur une teinte minérale si le tronçon
    # renseigné le plus proche est à plus d'une vingtaine de mètres.
    loin=sh.distance(index.geometries[j],sh.points(p))>22.
    c[loin]=[144,136,127]
    return c

