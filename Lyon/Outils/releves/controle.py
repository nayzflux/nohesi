"""Vérification indépendante des grilles Lambert‑93, couleurs, niveaux et profils du secteur pilote."""
import argparse, csv
from collections import Counter
import os
import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.windows import Window
from domaine import (ALLER, RETOUR, L93, RACINE, ZONE, grille, dossier, lire,
                     somme, sauvegarder, secteur)
from mesurer import PAS
from ortho import virtuel
from ouvrages import EAU, RACCORDS, polygones

VOIRIE=RACINE/'Donnees'/'voirie'
COTES=VOIRIE/'fpcpointcotesol.geojson'
PONT=RACINE/'Outils'/'pont'/'section_mesuree.json'

def verifier(test,message):
    if not test: raise ValueError(message)

def ecarts(d):
    if len(d)==0: return {"n":0}
    p50,p90,p95,p99=np.percentile(np.abs(d),[50,90,95,99])
    return dict(n=len(d),biais_median_m=round(float(np.median(d)),4),
                p50_abs_m=round(float(p50),4),p90_abs_m=round(float(p90),4),
                p95_abs_m=round(float(p95),4),p99_abs_m=round(float(p99),4),
                ecarts_plus_de_1m=int((np.abs(d)>1.).sum()))

def valider_raster(ds,zone,step,dtype,count):
    e,s,w,n=zone
    tiled=ds.profile['tiled']
    if not tiled and ds.block_shapes[0][1]==ds.width:
        # GDAL peut annoncer un bandeau lorsque la grille a exactement une tuile de large.
        from PIL import Image
        with Image.open(ds.name) as im: tiled=322 in im.tag_v2 and 323 in im.tag_v2
    verifier(ds.crs.to_epsg()==L93 and tiled and ds.count==count and
             ds.dtypes==(dtype,)*count and ds.shape==(round((n-s)/step),round((w-e)/step)) and
             ds.transform.almost_equals(from_origin(e,n,step,step),precision=1.e-7),
             f'Grille ou format invalide {ds.name}')

def photo(zone,out):
    """Test à chaque limite de dalle et à des centres tirés à graine fixe."""
    e,s,w,n=zone
    ds_path=out/'ortho.tif'
    rng=np.random.default_rng(2023)
    with rasterio.Env(GDAL_CACHEMAX=330_000_000),rasterio.open(ds_path) as ds,rasterio.open(virtuel(zone)) as src:
        valider_raster(ds,zone,.05,'uint8',3)
        idx=set()
        for i,j in grille(zone):
            for d in (35,115,225,370,475):
                for x,y in ((100*i,100*j+d),(100*i+d,100*j)):
                    xx,yy=ALLER.transform(x,y)
                    if e<=xx<w and s<yy<=n: idx.add(ds.index(xx,yy))
        seam=len(idx)
        for i,j in zip(rng.integers(ds.height,size=128),rng.integers(ds.width,size=128)):
            idx.add((int(i),int(j)))
        deltas=[]
        for row,col in sorted(idx):
            x,y=ds.xy(row,col)
            u,v=(~src.transform)*RETOUR.transform(x,y)
            j,i=int(np.floor(u-.5)),int(np.floor(v-.5))
            dx,dy=u-.5-j,v-.5-i
            a=src.read(window=Window(j,i,2,2)).astype('float64')
            z=(a[:,0,0]*(1.-dx)+a[:,0,1]*dx)*(1.-dy)+(a[:,1,0]*(1.-dx)+a[:,1,1]*dx)*dy
            b=ds.read(window=Window(col,row,1,1))[:,0,0]
            deltas.append(np.abs(z-b))
        d=np.array(deltas)
        trous=0
        count=0
        for _,window in ds.block_windows(1):
            a=ds.read(window=window)
            noir=int(np.count_nonzero((a[0]|a[1]|a[2])==0))
            verifier(noir!=a.shape[1]*a.shape[2],f"Bloc photo vide {window}")
            trous+=noir
            count+=1
        obs=dict(width=ds.width,height=ds.height,blocs=count,noirs=trous,
                 echantillons=len(idx),echantillons_jointures=seam,
                 delta_rvb_median=round(float(np.median(d)),3),
                 delta_rvb_p95=round(float(np.percentile(d,95)),3),
                 delta_rvb_max=round(float(np.max(d)),3))
        print("Photo",obs,flush=True)
        verifier(np.median(d)<1 and np.percentile(d,95)<4, 'Erreur de reprojection photométrique')
        return obs

def lidar(zone,out):
    a=lire(out/'statistiques-lidar.json')
    total=sum(it['total'] for it in a.values())
    inside=sum(it['inside'] for it in a.values())
    classes=Counter()
    for it in a.values():
        classes.update(it['inside_classes'])
        verifier(sum(it['classes'].values())==it['total'], "Nuage incomplet")
    verifier(len(a)==len(grille(zone)) and sum(classes.values())==inside, "Inventaire LiDAR incomplet")
    with np.load(out/'points.npz') as data:
        verifier(int(data['nsol'].sum())==classes['2'] and int(data['neau'].sum())==classes['9'],
                 "Comptages sol/eau incohérents dans les grilles")
        verifier(tuple(data['zone'])==tuple(zone), "Mauvaise emprise")
    return dict(points_lus=total,points_interieurs=inside,classes=dict(classes),
                densite_m2=round(inside/((zone[2]-zone[0])*(zone[3]-zone[1])),3))

def niveaux(zone,out):
    e,s,w,n=zone
    with rasterio.open(out/'sol.tif') as ds,rasterio.open(out/'sol_naturel.tif') as base,rasterio.open(out/'qualite.tif') as q:
        for d in (ds,base,q):
            valider_raster(d,zone,PAS, 'uint8' if d==q else 'float32',1)
        for d in (ds,base):
            verifier(d.tags()['reference_verticale']=='NGF-IGN69' and d.units==('m',),'Référence verticale absente')
        a=ds.read(1);b=base.read(1);classes=q.read(1)
        tf=ds.transform
    verifier(np.isfinite(a).all() and np.isfinite(b).all(),'Altitude non finie')
    verifier(np.all((classes>0)&(classes<=7)),'Classe inconnue')
    verifier(np.array_equal(a[classes<6],b[classes<6]), 'Écarts de niveaux hors des emprises de tablier')
    stats=lire(out/'surfaces.json')
    counts=np.bincount(classes.ravel(),minlength=8)
    for k in range(1,8):
        verifier(counts[k]==stats['qualite'][str(k)]['pixels'],f'Incohérence de la classe {k}')
    result=dict(min=float(a.min()),max=float(a.max()),
                couverture_pct={str(i):round(float(100*counts[i]/a.size),3) for i in range(1,8)})
    if tuple(zone)==ZONE:
        result['raccords_ouest']={}
        for gid,polygon in polygones(zone).items():
            if gid not in (26,1246):continue
            coords=np.asarray(polygon.minimum_rotated_rectangle.exterior.coords)[:-1,:2]
            pts=coords[np.argsort(coords[:,0])]
            origin=pts[:2].mean(axis=0)
            u=pts[2:].mean(axis=0)-origin
            u/=np.linalg.norm(u)
            v=np.array([-u[1],u[0]])
            width=np.linalg.norm(pts[1]-pts[0])
            dx,dy=np.mgrid[-4:1.75:.125, -width*.49:width*.49:.125]
            x=origin[0]+u[0]*dx+v[0]*dy
            y=origin[1]+u[1]*dx+v[1]*dy
            col,row=(~tf)*(x,y)
            zs=a[row.astype('int32'),col.astype('int32')]
            saut=np.max(np.abs(np.diff(zs,axis=0)))
            verifier(saut<.25,'Trou entre le tablier et le quai')
            result['raccords_ouest'][str(gid)]=dict(min_m=float(zs.min()),max_m=float(zs.max()),
                  ecart_max_entre_cellules_successives_m=float(saut),nb_points=int(zs.size))
        with rasterio.open(out/'tremies.tif') as tmp:
            valider_raster(tmp,zone,PAS,'float32',1)
            lower=tmp.read(1)
            use=(lower!=tmp.nodata)&(classes==7)
            verifier(use.sum()>20000 and (a[use]-lower[use]).min()>4.5,
                     "Surface et niveau inférieur incohérents")
            result['cellules_tremie_sous_tablier']=int(use.sum())
            result['ecart_min_surface_sol_m']=float(np.min(a[use]-lower[use]))
        idx=((~tf)*(842893.,6519129.))
        i,j=int(idx[1]),int(idx[0])
        verifier(classes[i,j]==6 and 171.9<a[i,j]<172.5 and 162.1<b[i,j]<162.5,
                 'Erreur de niveaux au pont de la Guillotière')
        result['axe_guillotiere_m']={'haut':float(a[i,j]),'eau':float(b[i,j])}
        ctrl=lire(out/'tremies.json')
        result['tremies_vs_fpc']={gid:ecarts(np.asarray([p['z_modele_m']-p['z_fpc_m']
                                                       for p in tr['controles_fpc']])) for gid,tr in ctrl.items()}
    if COTES.exists():
        pts=lire(COTES)['features']
        samples=np.array([(*f['geometry']['coordinates'][:2],f['properties'].get('altitude'))for f in pts],dtype=float)
        ok=(samples[:,0]>=e)&(samples[:,0]<w)&(samples[:,1]>s)&(samples[:,1]<=n)&np.isfinite(samples[:,2])
        x,y,z=np.unique(samples[ok],axis=0).T
        j,i=(np.asarray(v).astype('int32') for v in ((~tf)*(x,y)))
        d=a[i,j]-z
        k=classes[i,j]
        src=dict(tous=ecarts(d),par_qualite={str(t):ecarts(d[k==t]) for t in range(1,8)})
        if tuple(zone)==ZONE:
            lo=lower[i,j]
            # Ne retenir que les cotes qui désignent vraisemblablement le niveau inférieur.
            sous=(k==7)&(lo>0)&(z<a[i,j]-3.)
            support=(k>=6)&(lo<0)&(z<a[i,j]-3.)
            src['points_sous_tremie_probables']=int(sous.sum())
            src['points_sous_pont_probables']=int(support.sum())
            src['avec_choix_niveau']=ecarts(np.where(sous,lo-z,np.where(support,b[i,j]-z,d)))
        result['fpc']=src
        tmp=out/f'ecarts-{os.getpid()}.part.csv'
        with tmp.open('w',encoding='utf-8',newline='') as stream:
            csvw=csv.writer(stream)
            csvw.writerow(['E_m','N_m','altitude_FPC_m','surface_m','ecart_signe_m','qualite','support_m'])
            for p in np.argsort(-np.abs(d)):
                if abs(d[p])<.5:break
                csvw.writerow([round(x[p],3),round(y[p],3),z[p],round(float(a[i[p],j[p]]),3),
                               round(d[p],3),k[p],round(float(b[i[p],j[p]]),3)])
        tmp.replace(out/'ecarts.csv')
        if tuple(zone)==ZONE:
            verifier(len(x)>=2000 and np.median(np.abs(d))<.1,'Dérive de la référence FPC')
    print("Surfaces",result,flush=True)
    return result

def controle(zone):
    out=dossier(secteur(zone))
    fichiers=['ortho.tif','sol.tif','sol_naturel.tif','qualite.tif']
    if tuple(zone)==ZONE: fichiers.append('tremies.tif')
    results=dict(zone=zone,photo=photo(zone,out),lidar=lidar(zone,out),surfaces=niveaux(zone,out))
    results['sha256']={name:somme(out/name) for name in fichiers}
    results['entrees_auxiliaires']={p.relative_to(RACINE).as_posix():somme(p)
                                      for p in [RACCORDS,EAU,COTES,PONT] if p.exists()}
    sauvegarder(out/'controle.json',results)
    print("Contrôle terminé",out/'controle.json',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--zone',nargs=4,type=int,default=ZONE,metavar=('EST_MIN','NORD_MIN','EST_MAX','NORD_MAX'))
    controle(p.parse_args().zone)
