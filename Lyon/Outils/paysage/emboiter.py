"""Recouvrement optionnel entre deux acteurs Landscape aux résolutions différentes."""
from grilles import *
from quais import altitude

COARSE=METROPOLE
FINE=PILOTE
ROI=COARSE.fenetre(FINE.emprise,strict=True)
RATIO=round(COARSE.pas/FINE.pas)
NOM='emboitement'

def bandes(interieur,exterieur,centre=False):
    """Coordonnées en indices de la grille haute, y compris les quatre angles."""
    points=[]
    for k in range(interieur,exterieur+1):
        a=k+.5 if centre else k
        x1=FINE.largeur-1-a
        y1=FINE.hauteur-1-a
        xx=np.arange(a,x1+1)
        yy=np.arange(a+1,y1)
        i=np.r_[xx,xx,np.full(len(yy),a),np.full(len(yy),x1)]
        j=np.r_[np.full(len(xx),a),np.full(len(xx),y1),yy,yy]
        points.append(np.stack([i,j,np.full(len(i),a)],axis=1))
    v=np.concatenate(points,axis=0)
    return (v if centre else v.astype('int32')).T

def comparaison(region,local,positions):
    x,y=FINE.xy(*positions[:2])
    haut=np.maximum(*altitude(COARSE,region,x,y))
    bas=np.minimum(*altitude(FINE,local,x,y))
    return haut,bas

def libérer(reg,fin,points):
    """Créer un passage du support régional sous le bord fin, sans élever les altitudes."""
    a,b=comparaison(reg,fin,points)
    d=np.ceil((a-b)*100+4.0001).astype('int32').clip(0)
    x,y=FINE.xy(*points[:2])
    i,j=COARSE.ij(x,y)
    i=np.floor(i).astype('int32')-ROI[1].start
    j=np.floor(j).astype('int32')-ROI[0].start
    rect=reg[ROI]
    # Les points sont tous intérieurs. Les quatre coins des carrés concernés
    # sont abaissés de la même valeur minimale, pour les deux diagonales.
    modifications=np.zeros_like(rect,dtype='int32')
    for u,v in [(0,0),(1,0),(0,1),(1,1)]:
        np.maximum.at(modifications,(j+v,i+u),d)
    if np.any(rect<=modifications):raise ValueError('Débordement de la plage verticale')
    rect-=modifications.astype('<u2')
    return int(np.count_nonzero(modifications))

def manifeste(g,relief,vis=None,pcg=None):
    original=lire(g.manifeste)
    nom='metropole-avec-pilote' if g==COARSE else 'pilote-avec-metropole'
    original['variant']='paired'
    original['standalone']=g.nom+'.json'
    original['heightmap']=relief.relative_to(OUT).as_posix()
    if vis:original['layers']['Visibility']=vis.relative_to(OUT).as_posix()
    if pcg:original['pcg']=pcg.relative_to(OUT).as_posix()
    del original['tiled']
    del original['observations']
    files=[original['heightmap'],*original['layers'].values(),original['pcg']]
    original['files']=[livrable(OUT/k) for k in files]
    ecrire(OUT/(nom+'.json'),original)

def produire():
    sortie=OUT/NOM
    sortie.mkdir(parents=True,exist_ok=True)
    if COARSE.pas/FINE.pas!=RATIO or not np.array_equal(COARSE.mem('base.r16')[ROI],FINE.mem('base.r16')[::RATIO,::RATIO]):
        raise ValueError('Altitudes de référence désalignées entre les deux grilles')
    terrain=COARSE.mem('relief.r16')
    local=FINE.mem('relief.r16')
    mod=terrain.copy()
    fin=local.copy()
    positions=np.concatenate([bandes(1,RATIO),bandes(1,RATIO-1,True)],axis=1)
    ajustements=[libérer(mod,fin,positions)]
    # La grille fine se raccorde progressivement au-dessus de la grille régionale.
    # L'échantillon de bord est abaissé après le dernier contrôle.
    i,j,d=bandes(1,16)
    x,y=FINE.xy(i,j)
    cible=np.maximum(*altitude(COARSE,mod,x,y))
    source=decode(fin[j,i])
    r=d/16.
    q=r*r*(3.-2.*r)
    min_local=np.minimum(source,cible+.075)
    fin[j,i]=encode(min_local+(source-min_local)*q)
    ajustements.append(libérer(mod,fin,positions))
    i,j,d=bandes(0,0)
    x,y=FINE.xy(i,j)
    z=np.minimum(*altitude(COARSE,mod,x,y))
    fin[j,i]=np.minimum(fin[j,i],encode(z-.035))
    # Contrôles sur chaque sommet et sur les centres des cellules. Avec les grilles
    # alignées et le rapport entier, les diagonales ne peuvent se croiser ailleurs.
    a,b=comparaison(mod,fin,positions)
    marge=float(np.min(b-a))
    peau=float(np.min(z-decode(fin[j,i])))
    if marge<.025 or peau<.025 or np.any(fin>local) or np.any(mod[ROI]>terrain[ROI]):
        raise ValueError('Un bord n’est pas protégé par le terrain adjacent')
    visible=COARSE.mem('Visibility.r8').copy()
    visible[ROI][1:-1,1:-1]=255
    pcg=COARSE.mem('DensitePCG.r8').copy()
    pcg[ROI]=0
    f0=sortie/'metropole.r16'
    f1=sortie/'pilote.r16'
    f2=sortie/'Visibility.r8'
    f3=sortie/'DensitePCG.r8'
    for array,target in [(mod,f0),(fin,f1),(visible,f2),(pcg,f3)]:
        tmp=target.with_suffix('.partial')
        array.tofile(tmp)
        tmp.replace(target)
    manifeste(COARSE,f0,f2,f3)
    manifeste(FINE,f1)
    stats=dict(mode='two_landscapes',coarse_window_vertices_ij=[ROI[1].start,ROI[0].start,ROI[1].stop-1,ROI[0].stop-1],
        samples_shared=int(terrain[ROI].size),ratio=RATIO,blend_width_m=8.,
        shared_base_identical=True,coarse_corrections_by_pass=ajustements,
        coarse_modified_vertices=int(np.count_nonzero(mod[ROI]!=terrain[ROI])),
        coarse_max_lowering_cm=int((terrain[ROI]-mod[ROI]).max()),
        fine_modified_vertices=int(np.count_nonzero(fin!=local)),
        fine_max_lowering_cm=int((local-fin).max()),
        outer_points=int(len(i)),inside_vertex_and_diagonal_samples=int(positions.shape[1]),
        outer_minimum_underlap_m=peau,inside_minimum_above_m=marge,
        region='metropole-avec-pilote.json',pilot='pilote-avec-metropole.json')
    ecrire(sortie/'controle.json',stats)
    print(json.dumps(stats))

if __name__=='__main__':produire()
