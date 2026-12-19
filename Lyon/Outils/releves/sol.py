"""Surfaces 2,5D. Les chaussées masquées sous les trémies restent dans un fichier distinct."""
import os,sys,argparse
from contextlib import nullcontext
import cv2
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.stats import binned_statistic_2d
from scipy.ndimage import map_coordinates
from shapely.geometry import shape, box, Polygon
from domaine import RACINE,ZONE,dossier,sauvegarder,AUTEUR,source,lire,somme
from mesurer import PAS
from ouvrages import EAU,RACCORDS,polygones

cv2.setNumThreads(2)
NOTES={1:"Sol classe 2 mesuré",2:"Interpolation à un mètre ou moins",3:"Interpolation entre 1 et 6 m",
       4:"Lacune de plus de 6 m, simple estimation",5:"Eau (plan horizontal estimé par médiane de classe 9)",
       6:"Tablier Guillotière d'après profil LiDAR modélisé",7:"Ouvrage secondaire ajusté sur classes 1 et 2"}

def completer(a):
    """Propagation discrète des voisins puis lissage progressif avec la distance."""
    absent=~np.isfinite(a)
    if not absent.any(): return a,np.zeros_like(a)
    if absent.all(): raise ValueError("Aucune mesure")
    distance,indices=cv2.distanceTransformWithLabels(absent.astype(np.uint8),
        cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    table=np.empty(int(indices.max())+1,'float32')
    table[indices[~absent]]=a[~absent]
    b=table[indices]
    del table,indices
    for sigma in (1,3,7):
        masque=distance>=sigma*.6
        if not masque.any(): continue
        lisse=cv2.GaussianBlur(b,(0,0),sigma)
        b[masque]=lisse[masque]
    return b,distance*PAS

def ecrire(path,matrice,zone,attributs):
    e,s,w,n=zone
    ny,nx=matrice.shape
    if not np.isfinite(matrice).all(): raise ValueError("Altitude absente")
    if nx!=round((w-e)/PAS) or ny!=round((n-s)/PAS): raise ValueError("Forme incorrecte")
    tmp=path.with_name(f"{path.stem}-{os.getpid()}.part.tif")
    options=dict(driver='GTiff',width=nx,height=ny,count=1,crs='EPSG:2154',
                 transform=from_origin(e,n,PAS,PAS),dtype=matrice.dtype,tiled=True,
                 blockxsize=256,blockysize=256,compress='ZSTD',zstd_level=3,
                 predictor=3 if matrice.dtype.kind=="f" else 2,num_threads=2)
    with rasterio.open(tmp,'w',**options) as ds:
        ds.write(matrice,1)
        ds.update_tags(copyright=AUTEUR,source=source('nuage'),source_crs='EPSG:3946',
                       campagne="LiDAR Métropole de Lyon 2023",**attributs)
        if matrice.dtype.kind=="f": ds.set_band_unit(1,'m')
    if path.exists() and somme(tmp)==somme(path):
        tmp.unlink()
    else:
        tmp.replace(path)
    print(path.name,path.stat().st_size,"octets",flush=True)

def general(gid,pts,x,y,zone,emprise):
    # Contrôle des étages mesurés sur les ouvrages du secteur pilote, en m NGF-IGN69.
    plages={6:(166.5,171.05),1246:(169.1,172.5),1317:(167.65,168.6),1318:(169.8,170.98),1319:(170.45,171.4)}
    if gid not in plages: raise ValueError(f"Ouvrage non qualifié {gid}")
    p=pts[(pts[:,2]>=plages[gid][0])&(pts[:,2]<=plages[gid][1])]
    minx,miny,maxx,maxy=emprise.bounds
    # Utiliser des fenêtres à pas entier de cellule par rapport à la grille de destination.
    a,b=np.floor((np.array([minx,miny])-zone[:2]-2)/PAS)*PAS
    c,d=np.ceil((np.array([maxx,maxy])-zone[:2]+2)/PAS)*PAS
    def indice(x,y): return np.floor((x-a)/PAS).astype('int32'),np.floor((y-b)/PAS).astype('int32')
    z=binned_statistic_2d(p[:,0],p[:,1],p[:,2],statistic='median',
                          bins=(np.arange(a,c+PAS*.5,PAS),np.arange(b,d+PAS*.5,PAS))).statistic.astype('float32')
    # Rejet des obstacles par écart local à la chaussée, à une échelle d'environ 1,25 m.
    for _ in range(2):
        b1,_=completer(z)
        q=cv2.medianBlur(b1,5)
        z[np.abs(b1-q)>.18]=np.nan
        # Véhicules plus larges détectés par ouverture morphologique.
        sol=cv2.morphologyEx(q,cv2.MORPH_OPEN,np.ones((13,13),'uint8'))
        z[q-sol>.26]=np.nan
    approx,_=completer(z)
    i,j=indice(x-zone[0],y-zone[1])
    return cv2.GaussianBlur(approx,(0,0),1.1)[i,j]

def guillotiere(x,y):
    sys.path.insert(0,str(RACINE/'Outils'/'pont'))
    from level import Surface,curb,local
    surface=Surface()
    s,t=local(x,y)
    side=np.where(t<curb(s,-1),-1,np.where(t>curb(s,1),1,0))
    return np.select([side==-1,side==0,side==1],[surface.height(s,t,k) for k in (-1,0,1)])

def raccord_ouest(alt,q,poly,gid,zone):
    """Rétablir seulement les trous au bord des deux culées ouest sans modifier le fond.

    L'emprise FPC s'arrête environ 2 m avant les premiers points de classe 2 du quai haut.
    Ce vide concerne des points LiDAR non classés du même étage que le tablier.
    """
    rect=np.asarray(poly.minimum_rotated_rectangle.exterior.coords)[:-1,:2]
    rect=rect[np.argsort(rect[:,0])]
    origin=rect[:2].mean(axis=0)
    u=rect[2:].mean(axis=0)-origin
    u/=np.linalg.norm(u)
    v=np.array([-u[1],u[0]])
    half=np.linalg.norm(rect[1]-rect[0])/2
    # Deux profils témoins à l'intérieur du tablier et à la reprise du sol mesuré.
    start,end=-3.25,.5
    band=Polygon([origin+a*u+b*v for a,b in [(start,-half),(end,-half),(end,half),(start,half)]])
    if not box(*zone).covers(band.buffer(PAS)):return 0
    cols=(band.bounds[0]-zone[0])/PAS,(band.bounds[2]-zone[0])/PAS
    rows=(zone[3]-band.bounds[3])/PAS,(zone[3]-band.bounds[1])/PAS
    r,c=np.mgrid[int(rows[0]):int(rows[1])+1,int(cols[0]):int(cols[1])+1]
    dx=zone[0]+(c+.5)*PAS-origin[0]
    dy=zone[3]-(r+.5)*PAS-origin[1]
    s,t=dx*u[0]+dy*u[1],dx*v[0]+dy*v[1]
    keep=(s>=start)&(s<=end)&(np.abs(t)<=half)&(q[r,c]<6)
    r,c,s,t=r[keep],c[keep],s[keep],t[keep]
    def trace(along):
        x,y=(origin+u*along+np.outer(np.clip(t,-half+.5,half-.5),v)).T
        return map_coordinates(alt,[(zone[3]-y)/PAS-.5,(x-zone[0])/PAS-.5],order=1)
    a,b=trace(start),trace(end)
    if np.max(np.abs(b-a))>.6:raise ValueError(f'Altitudes de culée {gid} à vérifier')
    expected=a+(b-a)*((s-start)/(end-start))
    k=(q[r,c]!=1)|((expected-alt[r,c])>.11)
    alt[r[k],c[k]]=expected[k]
    q[r[k],c[k]]=6 if gid==26 else 7
    return int(k.sum())

def composer(zone,terrain_seul=False):
    out=dossier(zone)
    e,s,w,n=zone
    if terrain_seul and tuple(zone)==ZONE:
        raise ValueError("Le lot pilote complet doit conserver ses niveaux. Choisir une autre zone.")
    if not terrain_seul:
        for src in (RACCORDS,EAU):
            meta=src.with_suffix('.meta.json')
            if not meta.exists() or not box(*lire(meta)['bbox']).covers(box(*zone)):
                raise ValueError(f"{src.name} hors couverture. Compléter le FPC ou utiliser --terrain-seul.")
    geom={} if terrain_seul else polygones(zone)
    unknown=set(geom)-{6,26,1246,1317,1318,1319}
    if unknown: raise ValueError(f"Ouvrages {unknown} à qualifier, ou lancer --terrain-seul")
    with np.load(out/'points.npz') as data:
        if tuple(data['zone'])!=tuple(zone): raise ValueError("Zone inattendue")
        sol=data['sol'].copy()
        eau=data["eau"]
        sigma=data["sigma"]
        minimum=data["minimum"]
    # Classes 2 verticalement dispersées, par exemple au droit d'un mur.
    trouble=sigma>.17
    sol[trouble]=minimum[trouble]
    del sigma,minimum,trouble
    plan=from_origin(e,n,PAS,PAS)
    zone_poly=box(e,s,w,n)
    # Contrôle du plan d'eau uniquement là où le FPC place effectivement de l'eau.
    eaux=[] if terrain_seul else [shape(f['geometry']).intersection(zone_poly) for f in lire(EAU)['features']]
    eaux=[g for g in eaux if not g.is_empty]
    wet=rasterize([(g,1) for g in eaux],out_shape=sol.shape,transform=plan,dtype='uint8').astype(bool) if eaux else np.zeros(sol.shape,bool)
    niveaux=eau[wet&np.isfinite(eau)]
    notes=NOTES.copy()
    if terrain_seul:
        wet=np.isfinite(eau)
        sol[wet]=eau[wet]
        h=None
        notes[5]="Eau classe 9 mesurée, emprise hydrographique non renseignée"
    elif len(niveaux):
        h=float(np.median(niveaux))
        print("Eau",len(niveaux),"cellules, médiane",round(h,3),flush=True)
        sol[wet]=h
    else:
        wet[:]=False
        h=None
    del eau,niveaux
    sol,dist=completer(sol)
    lisse=cv2.medianBlur(sol,3)
    # Correction d'une mesure isolée uniquement, pas de lissage uniforme des bordures.
    incoherent=np.abs(sol-lisse)>.14
    sol[incoherent]=lisse[incoherent]
    q=np.select([wet,dist==0,dist<=1,dist<=6],[5,1,2,3],default=4).astype('uint8')
    q[incoherent&~wet&(q==1)]=2
    del lisse,incoherent,wet,dist
    meta={'reference_verticale':'NGF-IGN69','precision_z_source_m':'0.10','resolution_m':PAS}
    ecrire(out/'sol_naturel.tif',sol,zone,dict(meta,ouvrages='sans tabliers ajoutés'))
    stats={}
    with (nullcontext(None) if terrain_seul else np.load(out/'ouvrages.npz')) as p:
        if p is not None and tuple(p['zone'])!=tuple(zone): raise ValueError('Emprise des ouvrages invalide')
        for gid,pp in geom.items():
            k=rasterize([(pp,1)],out_shape=sol.shape,transform=plan,dtype='uint8')
            r,c=np.nonzero(k)
            if not len(c):continue
            x=e+(c+.5)*PAS;y=n-(r+.5)*PAS
            surface=guillotiere(x,y) if gid==26 else general(gid,p[str(gid)],x,y,zone,pp)
            sol[r,c]=surface
            q[r,c]=6 if gid==26 else 7
            stats[str(gid)]=dict(pixels=int(len(r)),zmin=float(surface.min()),zmax=float(surface.max()))
            if gid in (26,1246):
                stats[str(gid)]['raccord_ouest_pixels']=raccord_ouest(sol,q,pp,gid,zone)
            print("FPC pont",gid,stats[str(gid)],flush=True)
    ecrire(out/'qualite.tif',q,zone,{f"classe_{i}":nom for i,nom in notes.items()})
    mode='aucun tablier ajouté' if terrain_seul else 'tabliers 6, 26, 1246, 1317, 1318, 1319 lorsque présents'
    ecrire(out/'sol.tif',sol,zone,dict(meta,ouvrages=mode))
    quality={str(i):dict(libelle=nom,pixels=int((q==i).sum())) for i,nom in notes.items()}
    sauvegarder(out/'surfaces.json',dict(zone=zone,eau_m=h,qualite=quality,ponts=stats))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--zone',nargs=4,type=int,default=ZONE,metavar=('EST_MIN','NORD_MIN','EST_MAX','NORD_MAX'))
    p.add_argument('--terrain-seul',action='store_true',help="Hors pilote, produire le fond sans FPC ni tabliers")
    a=p.parse_args()
    composer(a.zone,a.terrain_seul)
