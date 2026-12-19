"""Reprojection ponctuelle aux sommets, acquisition entièrement hors ligne."""
from __future__ import annotations
from grilles import *
import argparse
import gzip
import time
from rasterio.features import rasterize
import shapely
from shapely.geometry import shape

METRO_FILE=ROOT/'Donnees'/'reseau'/'communes.geojson.gz'
SOURCES=[ROOT/'Donnees'/'reseau'/'MNT2023_Altitude_50cm.tif',CACHE/'terrain'/'rge_5m.tif',
         CACHE/'releves'/'sol_naturel.tif',CACHE/'releves'/'tremies.tif',METRO_FILE]
def communes():
    with gzip.open(METRO_FILE) as f:
        obj=json.load(f)
    features=sorted(obj['features'],key=lambda f:f['properties']['insee'])
    if len(features)!=58:raise ValueError('Définition administrative inattendue')
    return [(f['properties']['insee'],f['properties']['nom'],shape(f['geometry'])) for f in features]
def limites(g):
    regions=communes()
    boite=shapely.box(*g.emprise)
    if g==METROPOLE and not all(boite.covers(obj) for _,_,obj in regions):
        raise ValueError('Commune hors emprise')
    raster=rasterize([(obj,i) for i,(_,_,obj) in enumerate(regions,1) if boite.intersects(obj)],
           out_shape=g.forme,transform=g.affine,dtype='uint8',fill=0)
    parcelles=np.bincount(raster.ravel(),minlength=59)
    if g==METROPOLE and np.any(parcelles[1:]==0):raise ValueError('Commune manquante')
    table={str(i):{'insee':code,'nom':nom,'vertices':int(parcelles[i]),
                   'surface_m2':float(obj.area)} for i,(code,nom,obj) in enumerate(regions,1) if parcelles[i]}
    return raster,table
def mesures(g:Grille):
    g.racine.mkdir(parents=True,exist_ok=True)
    depart=time.perf_counter()
    region,table=limites(g)
    noms=('base.r16','source.r8','communes.r8')
    work=g.racine/'preparation'
    work.mkdir(parents=True,exist_ok=True)
    region.tofile(work/noms[2])
    version={str(p.relative_to(ROOT).as_posix()):dict(size=p.stat().st_size,mtime_ns=p.stat().st_mtime_ns) for p in SOURCES}
    base=g.mem('preparation/base.r16','w+')
    trace=g.mem('preparation/source.r8','w+')
    # 0 : hors des deux livraisons, prolongation masquée. 1 : MNT 2023. 2 : RGE ALTI.
    # 3 : sol pilote LiDAR ou trémie. 4 : raccord progressif sur les 24 m périphériques.
    block=192 if g.pas>=2 else 512
    maxi=0.
    with Survey() as survey:
        if survey.rge is None:raise FileNotFoundError(SOURCES[1])
        for r in range(0,g.hauteur,block):
            b=min(g.hauteur,r+block)
            for c in range(0,g.largeur,block):
                d=min(g.largeur,c+block)
                j,i=np.mgrid[r:b,c:d]
                x,y=g.xy(i.ravel(),j.ravel())
                h,lacunes,_=survey.heights(x,y)
                code=encode(h)
                local=inside(x,y)
                provenance=np.ones(len(x),dtype='uint8')
                provenance[lacunes]=0
                provenance[survey.last_rge]=2
                provenance[local>=24]=3
                provenance[(local>0)&(local<24)]=4
                maxi=max(maxi,float(np.max(np.abs(decode(code)-h))))
                base[r:b,c:d]=code.reshape(j.shape)
                trace[r:b,c:d]=provenance.reshape(j.shape)
            if r==0 or b==g.hauteur or (r//block)%4==0:
                print(g.nom,b,g.hauteur,round(time.perf_counter()-depart,2),'s',flush=True)
    base.flush()
    trace.flush()
    full=np.bincount(trace.ravel(),minlength=5)
    interne=np.bincount(trace[region>0],minlength=5)
    if interne[0]:
        raise ValueError(f'{interne[0]} sommets sans couverture dans les communes')
    if maxi>.00500001: raise ValueError('Défaut de quantification verticale')
    rapport={'grid':g.format(),'sources':version,'encoding':{'0':'extension masquée hors emprise documentée',
        '1':'MNT Grand Lyon','2':'IGN RGE ALTI','3':'sol LiDAR pilote avec trémies','4':'transition LiDAR vers MNT'},
        'sample_counts':full.tolist(),'in_metropole':interne.tolist(),'communes':table,
        'h_min_m':float(decode(base[trace!=0].min())),'h_max_m':float(decode(base[trace!=0].max())),
        'quantization_abs_max_m':maxi}
    del base,trace
    for name in noms:(work/name).replace(g.racine/name)
    rapport['files']=[livrable(g.racine/name) for name in noms]
    ecrire(g.racine/'base.json',rapport)
    print(g.nom,'terminé',full.tolist(),interne.tolist(),rapport['h_min_m'],rapport['h_max_m'],flush=True)
    return rapport
def verifier_sources(g):
    rapport=lire(g.racine/'base.json')
    if rapport['grid']!=g.format():raise ValueError('Le quadrillage a changé')
    for p,s in rapport['sources'].items():
        f=ROOT/p
        if not f.exists() or s['size']!=f.stat().st_size or s['mtime_ns']!=f.stat().st_mtime_ns:
            raise ValueError('Les sources ont changé. Relancer altitudes.py pour '+g.nom)
    for row in rapport['files']:
        p=OUT/row['file']
        if not p.exists() or p.stat().st_size!=row['bytes'] or digest(p)!=row['sha256']:
            raise ValueError('Base altimétrique modifiée. Relancer altitudes.py pour '+g.nom)
    return rapport
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('domaine',choices=[*GRILLES,'tout'])
    opt=ap.parse_args()
    for nom,g in GRILLES.items():
        if opt.domaine in ('tout',nom):mesures(g)
