"""Contrôle du résultat sérialisé, sans utilisation du code de construction."""
import math,json
from collections import Counter,defaultdict
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import shapely as sh
from sources import R,T,C,D,sha,dump
def insist(condition,msg):
    if not condition:raise ValueError(msg)
def read(name):return json.loads((C/name).read_bytes())
def orientation(v,f,name):
    """Sur les volumes fermés par indices, le signe du volume doit être positif.
    Test des arêtes à deux faces aussi appliqué aux nappes et tubes ouverts.
    """
    a,b=f[:,[0,1,1,2,2,0]].reshape(-1,2).astype('int64').T
    edges,i,c=np.unique(np.minimum(a,b)*len(v)+np.maximum(a,b),return_inverse=True,return_counts=True)
    insist(c.max()<=2,'Arête non-manifold dans '+name)
    balance=np.bincount(i,weights=(a<b)*2.-1.)
    insist((balance[c==2]==0).all(),'Faces voisines de sens incompatibles dans '+name)
    graph=coo_matrix((np.ones(len(a),bool),(a,b)),shape=(len(v),len(v)))
    count,labels=connected_components(graph,directed=False)
    closed=np.full(count,True)
    closed[labels[edges[c==1]//len(v)]]=False
    cls=labels[f[:,0]]
    first=np.unique(labels,return_index=True)[1]
    t=v[f]-v[first[cls],None,:]
    signed=np.bincount(cls,weights=np.einsum('ij,ij->i',t[:,0],np.cross(t[:,1],t[:,2]))/6.,minlength=count)
    insist((signed[closed]>0).all(),'Volume fermé négatif ou nul dans '+name)
    return int(np.count_nonzero(closed)),int(np.count_nonzero(~closed))
def checkfiles(geo):
    manifest=read('controle-maillages.json')
    paths=sorted((C/'meshes').glob('*.npz'))
    insist(set(p.stem for p in paths)==set(manifest['batches']),'Nombre ou nom de fichiers NPZ')
    atlas=read('atlas.json')
    n=atlas['size'];regions=atlas['positions']
    with Image.open(C/'textures'/'mobilier_guillotiere.jpg')as image:
        insist(image.mode=='RGB' and image.size==(n,n),'Taille ou encodage de l’atlas')
    used=set()
    stats=Counter()
    groups=defaultdict(set)
    projected=[]
    records={}
    for path in paths:
        name=path.stem
        with np.load(path,allow_pickle=False)as data:q={k:data[k]for k in data.files}
        v,f,c=q['vertices'],q['faces'],q['color']
        role=str(q['role']);mat=str(q['material'])
        insist(role in ('barrier','decor') and mat in ('metal','glass','concrete','wood','paint','stone','screen',
              'light','greenlight','amberlight','redlight'),name)
        insist(v.dtype==np.float64 and v.shape[1:]==(3,) and np.isfinite(v).all(),name)
        insist(((v>=[842350,6518650,155])&(v<=[843650,6519550,198])).all(),name)
        insist(f.dtype==np.int32 and f.shape[1:]==(3,) and int(f.min())==0 and int(f.max())==len(v)-1,name)
        insist(c.dtype==np.uint8 and c.shape==v.shape,name)
        t=v[f]
        area=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)*.5
        insist(area.min()>1e-10,name+' contient une face de surface nulle')
        insist(len(f)==manifest['batches'][name]['faces'],name)
        closed,openparts=orientation(v,f,name)
        stats.update(fermes=closed,ouverts=openparts,triangles=len(f),sommets=len(v),lots=1)
        if 'texture'in q:
            uv=q['uv']
            insist(str(q['texture'])=='mobilier_guillotiere' and np.all(c==255),name)
            insist(uv.dtype==np.float32 and uv.shape==(len(v),2) and np.isfinite(uv).all() and uv.min()>=0 and uv.max()<=1,name)
            uvmap=uv[f];inside=np.zeros(len(f),bool)
            for k,(x,y,w,h)in regions.items():
                mask=((uvmap>=[x-1e-6,y-1e-6])&(uvmap<=[x+w+1e-6,y+h+1e-6])).all(axis=(1,2))
                insist(not (inside&mask).any(),name+' contient des îlots UV ambigus')
                if mask.any():used.add(k)
                inside|=mask
            insist(inside.all(),name+' empiète hors des marges de texture')
        if 'group' in q:
            grp=str(q['group'])
            insist(role=='decor' and mat.endswith('light'),name)
            groups[grp].add(mat)
        elif mat in ['redlight','amberlight','greenlight']:raise ValueError(name+' sans groupe')
        if role=='barrier':
            projected.append(t[:,:,:2].copy())
            stats.update(triangles_barrier=len(f))
        records[path.name]=sha(path.read_bytes())
    insist(used==set(regions),'Vignettes sans emploi '+str(set(regions)-used))
    stats.update(vignettes=len(used))
    insist(stats['lots']==geo['total']['lots'] and stats['triangles']==geo['total']['triangles'],'Totaux des maillages')
    return dict(stats),groups,np.concatenate(projected),records
def checklights(groupfiles,items):
    info=read('phases.json')
    groups=info['groups']
    insist(set(groups)==set(groupfiles),'Mauvais groupes de feux dans les NPZ')
    # Les intervalles sont continus et semi-ouverts. Un point à chaque changement
    # et au milieu de chaque intervalle contrôle toutes les combinaisons.
    dates=set()
    duration={g['duration']for g in groups.values()}
    insist(len(duration)==1,'Périodes non comparables')
    duration=duration.pop()
    for name,g in groups.items():
        required={'redlight','greenlight'}
        if g['type']=='vehicules':required.add('amberlight')
        insist(groupfiles[name]==required,'Couleur absente de '+name)
        for k in ('green','amber'):
            if not g[k]:continue
            a,b=g[k];insist(0<=a<b<=duration,'Intervalle de phase '+name)
            dates.update(((a-g['offset'])%duration,(b-g['offset'])%duration))
    dates=sorted(dates|{0.,duration})
    def state(g,sec):
        t=(sec+g['offset'])%g['duration']
        active=[k for k in ('green','amber')if g[k] and g[k][0]<=t<g[k][1]]
        insist(len(active)<=1,'Deux lentilles actives')
        return active[0] if active else 'red'
    for k,j in zip(dates,dates[1:]):
        for t in (k,(k+j)/2):
            for entry in ['est_','ouest_']:
                a=state(groups[entry+'axe'],t);b=state(groups[entry+'quai'],t)
                insist(a=='red' or b=='red','Conflit de flux à '+str(t))
                for phase,col in [('axe',a),('quai',b)]:
                    ped=state(groups[entry+phase+'_pieton'],t)
                    insist(ped=='red' or col=='green','Conflit piéton à '+str(t))
    refs=set()
    for s in info['supports']:
        key=s['id']
        insist(key in items and key not in refs and items[key]['ancrage']=='trottoirs','Ancrage de feu '+key)
        refs.add(key)
        for k in ('vehicules','pietons'):
            if s.get(k):insist(s[k]in groups,'Groupe inconnu sur '+key)
    return dict(groupes=len(groups),supports=len(refs),duree_s=duration,intervalles=len(dates)-1)
def checkpositions(items,barrier):
    xy=np.array([[p['E'],p['N']]for p in items.values()])
    ids=list(items)
    for i,j in cKDTree(xy).query_pairs(.24):
        keys={items[ids[k]]['type'] for k in (i,j)}
        insist(keys=={'borne vélo','vélo partagé'},'Deux pieds confondus '+ids[i]+' et '+ids[j])
    zones=Counter(p['ancrage']for p in items.values())
    support=Counter(p['type'] for p in items.values()if p['ancrage']=='chaussees')
    insist(set(support)<={'arceau','vélo privé','vélo partagé','totem de station','borne vélo'},'Objet inattendu sur chaussée')
    bridge=R/'Cache'/'pont'/'masque.geojson'
    if bridge.is_file():
        shape=sh.geometry.shape(json.loads(bridge.read_bytes())['features'][0]['geometry'])
        conflicts=np.array(ids)[sh.contains_xy(shape,xy[:,0],xy[:,1])]
        insist(not len(conflicts),'Mobilier sur le pont '+str(conflicts))
    route=R/'Cache'/'voirie'/'route.json'
    clearance=None
    if route.exists():
        r=np.array(json.loads(route.read_bytes()),float)[:,:2]
        segments=sh.linestrings(np.stack([r[:-1],r[1:]],axis=1))
        # Une facette verticale peut avoir une projection en segment.
        # L'enveloppe convexe conserve correctement les points et les segments.
        proj=sh.convex_hull(sh.polygons(barrier))
        tree=sh.STRtree(proj)
        pairs,distances=tree.query_nearest(segments,all_matches=False,return_distance=True)
        j=distances.argmin()
        clearance=dict(distance_horizontale_m=round(float(distances[j]),4),
                       segment_route=int(pairs[0,j]),fichier_sha256=sha(route.read_bytes()))
        insist(distances[j]>=1.12,'Passage de la route nominale trop proche d’une barrière '+str(clearance))
    return dict(ancrages=dict(zones),sur_aires_de_stationnement=dict(support),route=clearance)
def check():
    source=read('generation.json')
    items=read('implantation.json')['items']
    stats,groups,barrier,records=checkfiles(source)
    lights=checklights(groups,items)
    positions=checkpositions(items,barrier)
    stations=read('stations.json')['stations']
    for station in stations:
        capacity=station['capacity']
        insist(capacity==len(station['docks']),'Bornes manquantes')
        ranks=station['illustration']
        insist(len(set(ranks))==len(ranks) and max(ranks)<capacity,'Rang de vélo')
    panels=read('afficheurs.json')
    insist(records[panels['mesh']]==panels['mesh_sha256'],'Panneau de parking déplacé')
    insist(len(panels['displays'])==2,'Écrans parking manquants')
    modified=[key for key,digest in source['entrees_sha256'].items()if not (R/key).exists()or sha((R/key).read_bytes())!=digest]
    stats.update(textures=1)
    report=dict(maillages=stats,feux=lights,positions=positions,sources_modifiees=modified,sha256=records)
    dump(C/'verification.json',report)
    for k,v in report.items():
        if k!='sha256':print(k,v)
    insist(not modified,'Entrées modifiées. Recalculer le mobilier après stabilisation de la voirie.')
if __name__=='__main__':check()
