"""Vérification des rasters publiés avant lecture par ALandscape::Import."""
from grilles import *
import argparse
from altitudes import verifier_sources
from quais import altitude,conducteur,index_xy
from appuis import nues

def exiger(valeur,contexte):
    if not valeur:raise ValueError(contexte)

def fichier(row):
    path=(OUT/row['file']).resolve()
    if not path.is_relative_to(OUT.resolve()):raise ValueError('Chemin hors projet')
    if not path.is_file() or path.stat().st_size!=row['bytes'] or digest(path)!=row['sha256']:
        raise ValueError(f'Intégrité incorrecte du fichier {path}')
    return path

def grille(g):
    m=lire(g.manifeste)
    for k,v in g.format().items():
        exiger(m[k]==v,'Géoréférencement '+k)
    exiger(m['visibility_hole_value']==255 and set(m['layers'])==set(LAYER_NAMES),'Couches manquantes')
    for row in m['files']:fichier(row)
    tiles=lire(fichier(m['tiled']))
    x0,y0,z0=m['location_cm']
    sx,sy,sz=m['scale']
    exiger(m['width']-1==m['quads_per_section']*m['sections_per_component']*m['components_x'],'Largeur')
    exiger(m['height']-1==m['quads_per_section']*m['sections_per_component']*m['components_y'],'Hauteur')
    exiger(tiles['overlap_vertices']==1 and tiles['tile_size']==g.dim_tuile,'Pas des joints')
    nx,ny=tiles['width_tiles'],tiles['height_tiles']
    exiger(len(tiles['tiles'])==nx*ny,'Dalles manquantes')
    index={(i['x'],i['y']):i for i in tiles['tiles']}
    noms=['relief.r16']+[k+'.r8' for k in LAYER_NAMES]
    commun={Path(k).stem:g.mem(k) for k in noms}
    joints=0
    derniere={k:{} for k in commun}
    for x,y,win in g.tuiles():
        t=index[(x,y)]
        pos=[x0+win[1].start*sx,y0+win[0].start*sy,z0]
        exiger(pos==t['location_cm'],'Localisation de la tuile')
        for k,raster in commun.items():
            f=fichier(t['files'][k])
            a=np.fromfile(f,dtype=raster.dtype).reshape(g.dim_tuile,g.dim_tuile)
            exiger(np.array_equal(a,raster[win]),str(f)+' != raster intégral')
            if x:
                exiger(np.array_equal(a[:,0],droite[k]),'Joint X '+str(f))
                joints+=1
            if y:
                exiger(np.array_equal(a[0],derniere[k][x]),'Joint Y '+str(f))
                joints+=1
            derniere[k][x]=a[-1].copy()
            if not x and k=='relief':droite={}
            droite[k]=a[:,-1].copy()
    total=(2*nx*ny-nx-ny)
    exiger(joints==total*len(commun),'Nombre inattendu de joints contrôlés')
    return {'tile_count':nx*ny,'dimensions':[g.largeur,g.hauteur],
            'spatial_seams':total,'seams_across_layers':joints,
            'component_count':g.cx*g.cy,'heightmap_sha256':digest(g.racine/'relief.r16')}

def poids(g):
    vis=g.mem('Visibility.r8')
    fond,herbe,mineral,talus=[g.mem(k+'.r8') for k in LAYER_NAMES[:-1]]
    pcg=g.mem('DensitePCG.r8')
    com=g.mem('communes.r8')
    trace=g.mem('traitements.r8')
    orig=g.mem('source.r8')
    brut=g.mem('base.r16')
    sol=g.mem('relief.r16')
    secteurs=np.zeros(59,'int64')
    relevant=np.zeros(6,'int64')
    for a in range(0,g.hauteur,200):
        b=a+200
        w=fond[a:b].astype('uint16')+herbe[a:b]+mineral[a:b]+talus[a:b]
        exiger(np.all(w==255),'Poids de matériau incohérents')
        exiger(np.all((vis[a:b]==0)|(vis[a:b]==255)),'Visibilité non binaire')
        exiger(np.all((vis[a:b]>0)==((orig[a:b]==0)|((trace[a:b]&4)>0))),'Visibilité incomplète')
        exiger(np.all((orig[a:b]!=0)|(com[a:b]==0)),'Vide de terrain dans la Métropole')
        exiger(np.all((pcg[a:b]==0)|((vis[a:b]==0)&(herbe[a:b]==255)&(trace[a:b]==0))),'Végétation au mauvais endroit')
        exiger(np.all(sol[a:b]<=brut[a:b]),'Le support altère une surface vers le haut')
        exiger(np.all((trace[a:b]!=0)|(sol[a:b]==brut[a:b])),'Modification de relief non déclarée')
        secteurs+=np.bincount(com[a:b].ravel(),minlength=59)
        relevant+=np.bincount(orig[a:b].ravel(),minlength=6)
    if g==METROPOLE:exiger(np.all(secteurs[1:]>0),'Commune sans couverture')
    return {'communes_in_grid':int(np.count_nonzero(secteurs[1:])),
            'inside_metropole_vertices':int(secteurs[1:].sum()),
            'total_vertices':int(secteurs.sum()),'source_counts':relevant[:5].tolist(),
            'pcg_eligible_vertices':int(np.count_nonzero(pcg))}

def mesures(g):
    base=g.mem('base.r16')
    rng=np.random.default_rng(6921523)
    err=[]
    xyz=[]
    origin=g.origine
    scale=g.echelle
    with Survey() as terrain:
        for x,y,win in g.tuiles():
            x0=win[1].start
            y0=win[0].start
            for u,v in [(0,0),(.5,.5),(1,1)]:
                a=x0+round(u*(g.dim_tuile-1))
                b=y0+round(v*(g.dim_tuile-1))
                i=rng.integers(max(0,a-18),min(g.largeur,a+19),256);i[0]=a
                j=rng.integers(max(0,b-18),min(g.hauteur,b+19),256);j[0]=b
                e,n=g.xy(i,j)
                h,_,_=terrain.heights(e,n)
                orig=(e-843000.)*100,(6519000.-n)*100,(h-160.)*100
                # Le décodage reproduit LandscapeDataAccess::GetLocalHeight du moteur.
                z=((base[j,i].astype('float32')-32768.)/128.)*scale[2]+origin[2]
                reconstruits=origin[0]+scale[0]*i,origin[1]+scale[1]*j,z
                delta=np.abs(np.stack(orig,axis=1)-np.stack(reconstruits,axis=1))*.01
                xyz.append(delta)
                err.append(np.abs(decode(base[j,i])-h))
    values=np.concatenate(err)
    xyz=np.concatenate(xyz)
    exiger(values.max()<=.0050001 and xyz[:,2].max()<=.0050001,'Cote décodée inexacte')
    exiger(xyz[:,:2].max()<=.000001,'Convention XY incorrecte')
    return {'samples':len(values),'coordinate_error_m_max':np.max(xyz,axis=0).tolist(),
            'height_abs_m_median':float(np.median(values)),
            'height_abs_m_p95':float(np.percentile(values,95)),
            'height_abs_m_max':float(np.max(values))}

def chaussées(g):
    """Sondages barycentriques par triangle, indépendants du rasteriseur de support."""
    im=g.mem('relief.r16')
    tiers=0
    maximum=-1.e6
    count=0
    for fichier,tris in nues(g):
        # Les grands ensembles sont contrôlés par échantillons répartis uniformément.
        pts=tris[::max(1,len(tris)//160),:,:]
        if not len(pts):continue
        pos=np.vstack([pts.reshape(-1,3),pts.mean(axis=1)])
        pos=pos[index_xy(g,*pos[:,:2].T)]
        if not len(pos):continue
        z1,z2=altitude(g,im,*pos[:,:2].T)
        ecart=np.maximum(z1,z2)-pos[:,2]
        tiers+=int((ecart>-.03999).sum());count+=len(ecart)
        maximum=max(maximum,ecart.max())
        if np.max(ecart)>-.03999:
            raise ValueError(f'Pénétration de {fichier}, {np.max(ecart)} m en {pos[np.argmax(ecart)]}')
    return {'probe_count':count,'above_support_clearance':tiers,'minimum_clearance_m':float(-maximum)}

def validation(g):
    print(g.nom,'vérification des rasters',flush=True)
    b=verifier_sources(g)
    rapport=grille(g)
    rapport['weights']=poids(g)
    rapport['geography']=mesures(g)
    print(g.nom,'vérification géométrique',flush=True)
    rapport['quays']=conducteur(g)['exhaustive']
    rapport['roads']=chaussées(g)
    ecrire(g.racine/'controle.json',rapport)
    print(json.dumps(rapport,ensure_ascii=False),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('domaine',choices=[*GRILLES,'tout'])
    opt=parser.parse_args()
    for nom,g in GRILLES.items():
        if opt.domaine in ('tout',nom):validation(g)
