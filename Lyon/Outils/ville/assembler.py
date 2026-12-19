"""Assemble les couches du monde sans altérer les fichiers de mesures.
Les lots .riv sont lisibles sur disque hors du moteur et par le chargeur natif du jeu.
"""
from pathlib import Path
import re, shapely
from functools import lru_cache
import numpy as np
import argparse,sys,json,time,shutil,hashlib,os,math
from repere import ROOT,ORIGIN,AXES,C,GAME,unit,ue,save,readmesh,publier
CACHE=ROOT/'Cache'
LAYERS=('pont','rhone','voirie','facades','hotel','mobilier','terrain','tolyon','bati','ajouts','axes','eaux','auto','arbres','parc','botanique','courmont','mutualite')
def lire(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))
def ecrire(p,obj):
    data=json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_suffix('.tmp')
    t.write_text(data,encoding='utf-8')
    publier(t,p)
def copier(p,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists() and dest.stat().st_mtime_ns==p.stat().st_mtime_ns and dest.stat().st_size==p.stat().st_size:return
    t=dest.with_suffix('.tmp')
    shutil.copy2(p,t);publier(t,dest)
def dot(a,b):return np.einsum('ij,ij->i',a,b)
def accum(t,d,n):
    return np.stack([sum(np.bincount(ix,weights=dim,minlength=n) for ix in t.T) for dim in d.T],axis=1)
def compacter(p,t,attributs):
    idx,inv=np.unique(t.reshape(-1),return_inverse=True)
    return p[idx],inv.reshape(-1,3).astype('i4'),{k:a[idx] for k,a in attributs.items()}
def normales(p,t,d,automobile=False):
    a,b,c=p[t].transpose(1,0,2)
    nf=np.cross(b-a,c-a)
    ok=dot(nf,nf)>1.e-19
    if not ok.all():t=t[ok];nf=nf[ok]
    if not len(t):raise ValueError('Maillage vide')
    if 'normal' in d:
        return p,t,d,unit(d.pop('normal'))
    # Arêtes vives conservées par séparation des coins. Les cylindres restent lisses.
    u=unit(nf)
    avg=unit(accum(t,u,len(p)))
    crease=np.min(sum(avg[t,j]*u[:,j,None] for j in range(3)),axis=1)<(.86 if automobile else .88)
    if not crease.any():return p,t,d,avg
    sep=t[crease].reshape(-1)
    t=t.copy()
    t[crease]=np.arange(len(p),len(p)+len(sep),dtype='i4').reshape(-1,3)
    d.update({k:np.concatenate([v,v[sep]]) for k,v in d.items()})
    d['normal']=np.vstack([avg,np.repeat(u[crease],3,0)])
    p,t,d=compacter(np.vstack([p,p[sep]]),t,d)
    return p,t,d,d.pop('normal')
def tangent(p,t,n,uv):
    a,b,c=t.T
    e1=p[b]-p[a]; e2=p[c]-p[a]
    uv1=uv[b]-uv[a];uv2=uv[c]-uv[a]
    det=uv1[:,0]*uv2[:,1]-uv1[:,1]*uv2[:,0]
    sign=np.sign(det)[:,None]
    right=accum(t,unit((e1*uv2[:,1,None]-e2*uv1[:,1,None])*sign),len(p))
    down=accum(t,unit((e2*uv1[:,0,None]-e1*uv2[:,0,None])*sign),len(p))
    right=right-n*dot(n,right)[:,None]
    missing=dot(right,right)<1.e-8
    if missing.any():
        vx=np.eye(3)[np.argmin(np.abs(n[missing]),1)]
        right[missing]=np.cross(vx,n[missing])
    # Réflexion de l'axe Y de l'ENU vers Unreal, donc inversion du déterminant.
    return unit(right),dot(np.cross(n,right),down)>0
def uv_automatiques(p,n):
    # La projection métrique des sols ne varie pas d'une dalle à l'autre.
    xy=p[:,:2]*[1,-1]
    wall=np.abs(n[:,2])<.66
    uy=np.where(np.abs(n[wall,0])>np.abs(n[wall,1]),1,0)
    x=p[wall,0];y=p[wall,1];z=p[wall,2]
    xy[wall,0]=np.where(uy>0,np.sign(n[wall,0])*y,-np.sign(n[wall,1])*x)
    xy[wall,1]=-z
    return xy
def vecteur(v):
    return np.round(v,5).tolist()
def bounds(v):
    return [*vecteur(v.min(0)),*vecteur(v.max(0))]
def seed(p,t):
    # Une valeur constante par ouverture. Le premier sommet de l'îlot pilote le tirage.
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    g=coo_matrix((np.ones(t.size,'i1'),(t.reshape(-1),np.roll(t,1,1).reshape(-1))),shape=(len(p),len(p)))
    _,labels=connected_components(g,directed=False)
    _,ix=np.unique(labels,return_index=True)
    return np.floor(255*np.mod(p[ix]@[7.4521,1.4187,13.0168],1.)).astype('u1')[labels]
def sans_doubles(p,t,d):
    """Garder la première face coïncidente, à orientation égale, avant les normales."""
    a=np.rint(p*100000.).astype('i8')
    _,v=np.unique(np.ascontiguousarray(a).view('V24').reshape(-1),return_inverse=True)
    sommets=v[t]
    ordre=(sommets.argmin(axis=1)[:,None]+[0,1,2])%3
    valeurs=np.ascontiguousarray(np.take_along_axis(sommets,ordre,axis=1),dtype='<i4')
    _,garder=np.unique(valeurs.view('V12').reshape(-1),return_index=True)
    if len(garder)==len(t):return p,t,d
    return compacter(p,t[np.sort(garder)],d)

def paquet(layer,src,dest,model='',opt=None,filter_fn=None):
    local=layer in ('arbres','auto','parc','botanique')
    with np.load(src,allow_pickle=False) as raw:
        p=np.asarray(raw['vertices'],dtype='f8')
        t=np.asarray(raw['faces'],dtype='i4')
        mat=str(raw['material']) if 'material' in raw else src.stem.split('_')[-1]
        role=str(raw['role']) if 'role' in raw else 'decor'
        g=str(raw['group']) if 'group' in raw else ''
        texture=str(raw['texture']) if 'texture' in raw else ''
        d={'c':np.asarray(raw['color'],dtype='u1')[:,:3]}
        if 'uv' in raw:d['uv']=np.asarray(raw['uv'],dtype='f8')
        if 'normals' in raw:d['normal']=np.asarray(raw['normals'],dtype='f8')
        if filter_fn is not None:
            p,t,d,mat,role=filter_fn(src,raw,p,t,d,mat,role)
        if not len(t):return
        if layer in ('bati','ajouts','voirie','axes') and distance(src)<1100:
            p,t,d=sans_doubles(p,t,d)
        if layer in ('bati','ajouts') and mat=='facade' and 'id' in d:
            d['seed']=np.uint8(np.mod(d.pop('id')*43,251))
    if len(p)!=len(d['c']) or t.min()<0 or t.max()>=len(p):raise ValueError(src)
    if not local:p=p-ORIGIN
    p,t,d,n=normales(p,t,d,local)
    if 'uv' in d:
        uv=d['uv']
    elif local:uv=np.zeros((len(p),2))
    else:uv=uv_automatiques(p,n)
    tex=b''
    if texture:
        key=Path(texture).stem
        path=CACHE/layer/'textures'/(key+'.jpg')
        tex=path.read_bytes()
        assert tex[:2]==b'\xff\xd8'
    if mat=='glass' and layer in ('facades','hotel','mutualite') and 'uv' in d:
        mat='fenetre'
        d['seed']=seed(p,t)
    if mat=='glass' and layer in ('auto','parc','mobilier','courmont'):mat='vitre'
    if local and mat=='metal':mat='chrome'
    if mat in ['fenetre','facade','water','bark','planebark','foliage'] or (not local and not texture):
        tg,sg=tangent(p,t,n,uv)
    else:
        vx=np.eye(3)[np.argmin(np.abs(n),1)]
        tg=unit(np.cross(vx,n));sg=np.zeros(len(p),bool)
    pos=p*AXES
    save(dest,pos,t,uv,n*AXES,d['c'],tg*AXES,sg,tex,seed=d.get('seed'))
    row=dict(f=dest.relative_to(GAME).as_posix(),m=mat,r=role,b=bounds(pos),v=len(p),t=len(t))
    if g:row['g']=g
    if model:row['id']=model
    if texture:row['atlas']=layer+'_'+key
    return row
@lru_cache(None)
def masque(name):
    path=CACHE/name/('masque-eau.geojson' if name=='rhone' else 'masque.geojson')
    if not path.exists():return shapely.GeometryCollection()
    g=shapely.union_all([shapely.geometry.shape(f['geometry']) for f in lire(path)['features']])
    if not shapely.is_valid(g):g=shapely.make_valid(g)
    shapely.prepare(g)
    return g
@lru_cache(None)
def voirie_detail():
    # Le recouvrement de trois centimètres reste sous le filet de trottoir, jamais dans l'axe.
    g=masque('voirie')
    if not g.is_empty:g=shapely.buffer(g,-.028,join_style='mitre',mitre_limit=1.6)
    return g
@lru_cache(40)
def eau_couche(e,n):
    path=CACHE/'eaux/masques'/('E%d_N%d.geojson'%(e,n))
    if not path.exists():return []
    return [(shapely.geometry.shape(f['geometry']),float(f['properties']['h'])) for f in lire(path)['features']]
def coupes_hydro(p,t,d,limites):
    # Le fond plat sous chaque retenue utilise le bief concerné et non un niveau unique.
    x0,y0,x1,y1=limites
    for e in range(int(x0//1000)*1000,int((x1-1.e-5)//1000)*1000+1,1000):
        for n in range(int(y0//1000)*1000,int((y1-1.e-5)//1000)*1000+1,1000):
            for g,h in eau_couche(e,n):
                a,b,c,f=g.bounds
                if x0>c or x1<a or y0>f or y1<b:continue
                pick=np.flatnonzero((p[:,0]>=a-.02)&(p[:,0]<=c+.02)&(p[:,1]>=b-.02)&(p[:,1]<=f+.02))
                hit=pick[shapely.intersects_xy(g,p[pick,0],p[pick,1])]
                p[hit,2]=np.minimum(p[hit,2],h)
    return p,t,d
def terrain(src,raw,p,t,d,mat,role):
    normal_file=CACHE/'terrain'/'normales'/(src.stem+'.npy')
    if normal_file.is_file():
        d['normal']=np.load(normal_file,allow_pickle=False).astype('f8')/127.
    if str(ROOT/'Outils/axes') not in sys.path:sys.path.insert(0,str(ROOT/'Outils/axes'))
    import terrain_axes
    from berges import decoupe
    limites=(*p[:,:2].min(0),*p[:,:2].max(0))
    p,t,d=coupes_hydro(p,t,d,limites)
    p,t,d=terrain_axes.axes(src,p,t,d)
    if not len(t):return p,t,d,mat,role
    boite=shapely.box(*limites)
    g=voirie_detail()
    if not g.is_empty and shapely.intersects(boite,g):
        p,t,d=terrain_axes.decouper(p,t,d,g)
        # Léger enfouissement de la bande commune pour refuser les superpositions.
        if len(t):
            b=shapely.buffer(masque('voirie'),.018)
            hit=shapely.intersects_xy(b,p[:,0],p[:,1])
            p[hit,2]-=.113
    if len(t) and (CACHE/'rhone/limites-hautes.geojson').exists():
        p,t,d=decoupe(p,t,d)
    if len(t) and (CACHE/'courmont/ouvertures.geojson').exists() and any((CACHE/'courmont/meshes').glob('*.npz')):
        coupes=shapely.union_all([shapely.geometry.shape(f['geometry']) for f in lire(CACHE/'courmont/ouvertures.geojson')['features']])
        if shapely.intersects(boite,coupes):p,t,d=terrain_axes.decouper(p,t,d,coupes)
    return p,t,d,mat,role
@lru_cache(None)
def exclus():
    # Les deux constructions temporaires PUBLIC12 ont disparu des levés et des vues de 2023 et 2026.
    wanted={'69382_PUBLIC12'}
    if any((CACHE/'mobilier/meshes').glob('*.npz')):wanted.add('69383_PUBLIC1')
    if any((CACHE/'mutualite'/'meshes').glob('*.npz')):
        wanted.update(f['properties']['id'] for f in lire(CACHE/'mutualite'/'masque.geojson')['features'])
    if any((CACHE/'hotel'/'meshes').glob('*.npz')):wanted.add('69382AL5')
    if any((CACHE/'facades'/'meshes').glob('*.npz')):
        wanted.update(f['properties']['id'] for f in lire(CACHE/'facades'/'masque.geojson')['features'])
    result=set()
    actif=GAME/'tolyon.json'
    if actif.exists() and len(lire(actif)['lots'])==3:
        result.update(lire(CACHE/'bati/actualisations/to-lyon/remplacement.json')['remove_building_ids'])
    if wanted:
        for path in (CACHE/'bati'/'empreintes').glob('E*_N*.geojson'):
            e,n=[int(s[1:]) for s in path.stem.split('_')]
            if abs(e-843000)>1800 or abs(n-6519000)>1800:continue
            for f in lire(path)['features']:
                if f['properties']['gml_id'] in wanted:
                    result.add(f['properties']['building_id'])
    return result
def batiments(src,raw,p,t,d,mat,role):
    ids=raw['building_id'].astype('i8')
    if mat in ('stone','concrete') and 'uv' in d:
        uid=np.zeros(len(p),'i8')
        uid[t]=ids[:,None]
        if 'wall_size' in raw:
            w,h=raw['wall_size'].T
        else:
            sizes=np.zeros_like(d['uv'])
            np.maximum.at(sizes,t[:,0],d['uv'][t].max(1))
            _,inv=np.unique(ids*100000+raw['surface_id'],return_inverse=True)
            sizes2=np.zeros((np.max(inv)+1,2))
            np.maximum.at(sizes2,inv,sizes[t[:,0]])
            sizes[t]=sizes2[inv][:,None]
            w,h=sizes.T
        levels=raw['levels'] if 'levels' in raw else np.zeros(len(p))
        new=np.where((levels>0)&(levels*2.35<=h)&(levels*4.85>=h),levels,np.rint(h/3.38)).clip(1)
        pitch=w/np.rint(w/2.54).clip(1)
        d['uv'][:,0]/=np.maximum(pitch,.2)
        d['uv'][:,1]*=new/np.maximum(h,.2)
        d['id']=uid
        mat='facade'
    skip=exclus()
    if skip and np.isin(ids,list(skip)).any():
        p,t,d=compacter(p,t[~np.isin(ids,list(skip))],d)
    return p,t,d,mat,'barrier' if mat=='facade' else ('decor' if mat=='roof' else role)
# Teintes des optiques dans les générateurs de mobilier, berge et patrimoine.
# Les isoler des autres surfaces peintes pour ne rendre émissives que les ampoules.
OPTIQUES={('mobilier','mo_decor_light'):(193,191,167),('rhone','paint_decor'):(200,194,163),
          ('hotel','hotel_decor_paint'):(255,215,146)}
def filtre_optique(teinte,source):
    def filtrer(src,raw,p,t,d,mat,role):
        garder=np.all(d['c']==teinte,axis=1)[t]
        if np.any(garder.any(1)!=garder.all(1)):raise ValueError('Faces mixtes dans '+str(src))
        a,b,c=compacter(p,t[garder.all(1)==source],d)
        return a,b,c,('lampadaire' if source else mat),role
    return filtrer
def foyers(layer,src,dest):
    from scipy.spatial import cKDTree
    from scipy.sparse.csgraph import connected_components
    teinte=OPTIQUES[layer,src.stem]
    eclat=paquet(layer,src,dest.with_name(dest.stem+'_optiques.riv'),filter_fn=filtre_optique(teinte,True))
    reste=paquet(layer,src,dest,filter_fn=filtre_optique(teinte,False))
    with np.load(src,allow_pickle=False) as brut:
        assert eclat and reste and eclat['t']+reste['t']==len(brut['faces'])
        pts=brut['vertices'][np.all(brut['color'][:,:3]==teinte,axis=1)]
    arbre=cKDTree(pts)
    # Une source par console ou couronne. Les projecteurs voisins partagent un cône.
    n,ids=connected_components(arbre.sparse_distance_matrix(arbre,1.22,output_type='coo_matrix'),directed=False)
    sources=[]
    for i in range(n):
        bloc=pts[ids==i]
        xy=(bloc.max(0)+bloc.min(0))*.5
        cd,portee=(320,12) if layer=='rhone' else (115,8) if layer=='hotel' else (3000,30) if len(bloc)>90 else (1020,20)
        sources.append(dict(source=xy.round(5).tolist(),cd=cd,portee=portee))
    ecrire(GAME/('eclairage-'+layer+'.json'),sources)
    print(layer,'•',n,'foyers nocturnes')
    return [reste,eclat]

def distance(path):
    nums=re.findall(r'\d+',path.stem)
    if len(nums)<2:return 0
    e,n=map(int,nums[:2])
    s=int(nums[2]) if path.stem.startswith('T_') else (500 if path.parent.parent.name=='axes' else 250)
    return math.hypot(max(0,abs(e+.5*s-843000)-s*.5),max(0,abs(n+.5*s-6519000)-s*.5))
def entries(layer):
    root=CACHE/layer
    if layer=='tolyon':root=CACHE/'bati/actualisations/to-lyon'
    if layer=='ajouts':root=CACHE/'bati/actualisations'
    if layer in ('arbres','parc','botanique'):
        for src in sorted((root/'modeles').glob('*/*.npz')):
            yield src,src.parent.name
    else:
        for src in sorted((root/'meshes').glob('*.npz')):
            yield src,''
def version(src,layer):
    mt=src.stat().st_mtime_ns
    if layer=='terrain':
        if distance(src)<1400:
            for dep in ['voirie/masque.geojson','courmont/ouvertures.geojson','rhone/masque.geojson']:
                if (CACHE/dep).exists():mt=max(mt,(CACHE/dep).stat().st_mtime_ns)
        for name,ext in [('textures','.jpg'),('masques','.png'),('normales','.npy')]:
            path=CACHE/layer/name/(src.stem+ext)
            if path.exists():mt=max(mt,path.stat().st_mtime_ns)
    return mt
def assembler(layer,opt):
    start=time.monotonic()
    index=GAME/(layer+'.json')
    prev={}
    if index.exists() and not opt.force:
        prev={k['f']:k for k in lire(index)['lots']}
    journal=CACHE/'ville'/(layer+'-reprise.json')
    if journal.exists() and not opt.force:prev.update({k['f']:k for k in lire(journal)})
    rows=[];new=0
    # Invalidation explicite, indépendante des changements de la commande d'assemblage.
    # Les mesures d'origine peuvent être inchangées alors qu'un modèle détaillé
    # a été installé ou retiré. La clé tient compte du masque de remplacement.
    masques=hashlib.sha256(json.dumps(sorted(exclus())).encode()).hexdigest()[:16] if layer in ('bati','ajouts') else ''
    def cle(src):
        if layer=='terrain':return 2
        if masques and distance(src)<3100:return 'bati-'+masques+('-dedup' if distance(src)<1100 else '')
        if layer in ('voirie','axes') and distance(src)<1100:return 2
        return 1
    filtre={'bati':batiments,'terrain':terrain,'ajouts':batiments}.get(layer)
    for src,model in sorted(entries(layer),key=lambda pair:distance(pair[0])):
        if opt.rayon and layer in ('terrain','bati','axes','ajouts') and distance(src)>opt.rayon:continue
        dst=GAME/layer/model/(src.stem+'.riv')
        if (layer,src.stem) in OPTIQUES:
            rows.extend(foyers(layer,src,dst))
            new+=2
            continue
        key=dst.relative_to(GAME).as_posix()
        recette=cle(src)
        if key in prev and dst.exists() and prev[key].get('version')==version(src,layer) and prev[key].get('recette',1)==recette:
            row=prev[key]
        else:
            row=paquet(layer,src,dst,model,opt,filtre)
            if row:
                row['version']=version(src,layer)
                row['recette']=recette
                new+=1
        if row:rows.append(row)
        if new and len(rows)%(30 if layer=='terrain' else 600)==0:
            ecrire(journal,rows)
            print(layer,len(rows),'lots',flush=True)
        if opt.limit and len(rows)>=opt.limit:break
    if rows:
        meta={'format':'RIV2','couche':layer,'lots':rows}
        ecrire(index,meta)
        ecrire(journal,[])
        print('%s • %d sections dont %d modifiées, %d triangles (%.2f s)'%(layer,len(rows),new,sum(k['t'] for k in rows),time.monotonic()-start),flush=True)
def annexes():
    for src,name in [('auto/auto.json','berline'),('mobilier/phases.json','phases'),('pont/luminaires.json','lampes'),('mobilier/afficheurs.json','afficheurs'),('direct/instantane.json','instantane'),('pont/route_inverse.json','pont-ouest'),('pont/route.json','pont-est'),('voirie/route.json','parcours'),('arbres/instances.json','plantations'),('parc/parc.json','vehicules')]:
        path=CACHE/src
        if path.exists():copier(path,GAME/(name+'.json'))
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('layers',nargs='*')
    parser.add_argument('--force',action='store_true')
    parser.add_argument('--limit',type=int)
    parser.add_argument('--rayon',type=float)
    args=parser.parse_args()
    GAME.mkdir(exist_ok=True,parents=True)
    annexes()
    for layer in args.layers or LAYERS:assembler(layer,args)
if __name__=='__main__':main()
