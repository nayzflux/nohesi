"""Reprojection des points CC46 et agrégation du sol et de l'eau par cellules de 25 cm."""
import os,argparse,time
import laspy
import numpy as np
from domaine import ALLER,ZONE,secteur,dossier,grille,fichier,CC46,sauvegarder

PAS=.25

def mesurer(zone):
    e,s,w,n=secteur(zone)
    sortie=dossier(zone)
    ny,nx=round((n-s)/PAS),round((w-e)/PAS)
    count=nx*ny
    zsum=np.zeros(count,dtype='float64')
    zsq=np.zeros(count,dtype='float64')
    hits=np.zeros(count,dtype='uint16')
    zmin=np.full(count,np.inf,dtype='float32')
    eau=np.zeros(count,dtype='uint16')
    fond=np.zeros(count,dtype='float64')
    stats={}
    tic=time.monotonic()
    for ij in grille(zone):
        path=fichier('nuage',ij)
        classes=np.zeros(256,'int64')
        rectangle=np.zeros(256,'int64')
        with laspy.open(path,laz_backend=laspy.LazBackend.Lazrs) as f:
            if f.header.parse_crs().to_epsg()!=CC46: raise ValueError(f'{path} hors EPSG:3946')
            if not f.header.are_points_compressed: raise ValueError(f'{path} non compressé')
            for points in f.chunk_iterator(1_000_000):
                c=np.asarray(points.classification)
                classes+=np.bincount(c,minlength=256)
                # Reprojection sans déduction de l'origine du jeu. Tous les points passent par PROJ.
                xx,yy=ALLER.transform(np.asarray(points.x),np.asarray(points.y))
                valid=(xx>=e)&(yy>s)&(xx<w)&(yy<=n)
                if not valid.any(): continue
                x,y,c=xx[valid],yy[valid],c[valid]
                rectangle+=np.bincount(c,minlength=256)
                z=np.asarray(points.z)[valid]
                i=((n-y)/PAS).astype('int32')*nx+((x-e)/PAS).astype('int32')
                if i.max()>=count or i.min()<0: raise ValueError('Débordement de grille')
                k=c==2
                if k.any():
                    idx=i[k];zz=z[k]
                    np.add.at(zsum,idx,zz);np.add.at(zsq,idx,zz*zz)
                    np.add.at(hits,idx,1);np.minimum.at(zmin,idx,zz)
                k=c==9
                if k.any():
                    np.add.at(eau,i[k],1); np.add.at(fond,i[k],z[k])
            if int(classes.sum())!=f.header.point_count: raise ValueError(f'LAZ tronqué {path}')
        stats[path.name]=dict(total=int(classes.sum()),inside=int(rectangle.sum()),
                              classes={str(i):int(v) for i,v in enumerate(classes) if v},
                              inside_classes={str(i):int(v) for i,v in enumerate(rectangle) if v})
        print(path.name,int(classes.sum()),int(rectangle.sum()),"points, t=",round(time.monotonic()-tic,1),flush=True)
    sauvegarder(sortie/'statistiques-lidar.json',stats)
    def mean(a,b):
        return np.divide(a,b,where=b!=0,out=np.full(count,np.nan,'float32')).reshape(ny,nx)
    sol=mean(zsum,hits)
    variance=np.maximum(0,(zsq/np.maximum(hits,1))-(zsum/np.maximum(hits,1))**2)
    sigma=np.sqrt(variance).reshape(ny,nx).astype('float32')
    zmin[~np.isfinite(zmin)]=np.nan
    tmp=sortie/f"points-{os.getpid()}.part.npz"
    np.savez_compressed(tmp,zone=np.array([e,s,w,n]),sol=sol,eau=mean(fond,eau),
                        minimum=zmin.reshape(ny,nx),sigma=sigma,nsol=hits.reshape(ny,nx),
                        neau=eau.reshape(ny,nx))
    tmp.replace(sortie/'points.npz')
    print("Agrégation terminée",round(time.monotonic()-tic,1),"s",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--zone',nargs=4,type=int,default=ZONE,metavar=('EST_MIN','NORD_MIN','EST_MAX','NORD_MAX'))
    mesurer(p.parse_args().zone)
