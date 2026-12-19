"""Retour brut des hauteurs non classées sur les ouvrages du premier lot."""
import argparse,os
import numpy as np
from shapely.geometry import shape,box
import shapely
import laspy
from domaine import RACINE,ZONE,RETOUR,ALLER,dossier,grille,lire,fichier

RACCORDS=RACINE/'Donnees'/'voirie'/'fpcpont.geojson'
EAU=RACINE/'Donnees'/'voirie'/'fpcplandeau.geojson'

def polygones(zone):
    frame=box(*zone)
    return {f['properties']['gid']:shape(f['geometry']) for f in lire(RACCORDS)['features'] if frame.intersects(shape(f['geometry']))}

def mesures(zone):
    out=dossier(zone)
    regions=polygones(zone)
    data={gid:[] for gid in regions}
    for key in grille(zone):
        xx,yy=key[0]*100,key[1]*100
        bbox=box(*ALLER.transform_bounds(xx,yy,xx+500,yy+500))
        use={gid:g.buffer(2.) for gid,g in regions.items() if bbox.intersects(g.buffer(2.))}
        if not use: continue
        limits={gid:RETOUR.transform_bounds(*g.bounds) for gid,g in use.items()}
        for g in use.values(): shapely.prepare(g)
        path=fichier('nuage',key)
        print(path.name,list(use),flush=True)
        with laspy.open(path,laz_backend=laspy.LazBackend.Lazrs) as f:
            for a in f.chunk_iterator(1_000_000):
                c=np.asarray(a.classification)
                selected=(c==1)|(c==2)
                if not selected.any():continue
                x,y=np.asarray(a.x),np.asarray(a.y)
                for gid,g in use.items():
                    m,b,M,B=limits[gid]
                    k=(x>=m)&(y>=b)&(x<=M)&(y<=B)&selected
                    if not k.any():continue
                    e,n=ALLER.transform(x[k],y[k])
                    ok=shapely.contains_xy(g,e,n)
                    pts=np.stack([e[ok]-zone[0],n[ok]-zone[1],np.asarray(a.z)[k][ok],c[k][ok]],axis=-1).astype('float32')
                    data[gid].append(pts)
    outpts={str(gid):np.concatenate(parts) for gid,parts in data.items() if parts}
    for gid,pt in outpts.items():
        print('ouvrage',gid,len(pt),'p5/25/50/75/95',np.round(np.percentile(pt[:,2],[5,25,50,75,95]),2),flush=True)
    tmp=out/f'ouvrages-{os.getpid()}.part.npz'
    np.savez_compressed(tmp,zone=np.array(zone),**outpts)
    tmp.replace(out/'ouvrages.npz')

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--zone',nargs=4,type=int,default=ZONE,metavar=('EST_MIN','NORD_MIN','EST_MAX','NORD_MAX'))
    mesures(p.parse_args().zone)
