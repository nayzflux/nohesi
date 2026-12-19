"""Hauteurs basses de Gailleton et Courmont. Profil interpolé sous l'ouvrage entre deux portails visibles."""
import os
import numpy as np
from scipy.optimize import least_squares
from rasterio import open as raster
from rasterio.transform import from_origin
from domaine import RACINE, CACHE, ZONE, AUTEUR, lire, sauvegarder, source
from mesurer import PAS
from ouvrages import polygones

# Ordre des coins FPC au sud-ouest, sud-est, nord-ouest puis nord-est.
# Séparateurs transversaux relevés sur les îlots et devers du LiDAR aux portails.
# Valeurs en mètres en direction du fleuve depuis l'axe de l'emprise de chaque tablier.
PARAMS = {
    1317: ((2, 3, 1, 0), (160.5, 164.), [(-3., -3.), (4.4, 4.3)], ["T34698", "T45257", "T45260"]),
    1318: ((0, 1, 5, 4), (163.5, 166.), [(-.6, .9)], ["T34698-T4674", "T45257-T4673"]),
}
NODATA = -9999.
MARGE = 3.5

def fit(s, t, z, s0, t0):
    """Plan robuste aux bords d'une chaussée dégagée, en excluant îlots, murs et couverts."""
    d = np.column_stack((np.ones(len(s)), s-s0, t-t0))
    if len(d) < 70:
        raise ValueError(f"Trop peu de points au portail {s0}")
    m = np.median(z)
    p = least_squares(lambda p: d@p-z, [m,0.,0.], loss='soft_l1', f_scale=.035,
                      bounds=([m-1.,-.08,-.06],[m+1.,.08,.06])).x
    dz = np.abs(d@p-z)
    return p, dict(z_axe_m=p[0], pente=p[1], devers=p[2], n=len(d),
                   t_axe_m=t0, ecart_absolu_median_m=np.median(dz), p95_m=np.percentile(dz,95))

def trame(gid, polygon, grid, check):
    corners, level, dividers, routes = PARAMS[gid]
    pts = np.asarray(polygon.geoms[0].exterior.coords)[list(corners),:2]
    lo,ro,ln,rn = pts
    a = (lo+ro)/2
    b = (ln+rn)/2
    length = np.linalg.norm(b-a)
    u = (b-a)/length
    v = np.array([u[1],-u[0]])
    def local(x, y):
        return (x-a[0])*u[0]+(y-a[1])*u[1], (x-a[0])*v[0]+(y-a[1])*v[1]
    def world(s, t):
        return (a+u*s+v*t).tolist()
    s0, t0 = local(*lo)
    s1, t1 = local(*ln)
    if not (t0 < 0 and t1 < 0 and 30 < length < 55 and b[1] > a[1]):
        raise ValueError("Géométrie FPC des portails à requalifier")
    borders = [(t0,t1),*dividers,(-t0,-t1)]
    def edge(ab,s):
        return ab[0]+(ab[1]-ab[0])*s/length
    def portals(t):
        return t*s0/t0, length+t*(s1-length)/t1
    e,s,w,n = ZONE
    xlo,ylo,xhi,yhi = polygon.bounds
    rows,cols = np.mgrid[int((n-yhi-14)/PAS):int((n-ylo+14)/PAS),
                         int((xlo-e-14)/PAS):int((xhi-e+14)/PAS)]
    x = e+(cols+.5)*PAS
    y = n-(rows+.5)*PAS
    s,t = local(x,y)
    p0,p1 = portals(t)
    z = grid[rows,cols]
    valid = np.isfinite(z)&(z>level[0])&(z<level[1])
    plans = []
    stats = {}
    axes = []
    for name,left,right in zip(routes,borders,borders[1:]):
        lane = valid & (t>edge(left,s)+.85) & (t<edge(right,s)-.85)
        anchors = []
        stats[name] = {}
        for label,sign,h,mid in (('sud',-1,p0,(left[0]+right[0])/2),
                                 ('nord',1,p1,(left[1]+right[1])/2)):
            ix = lane & ((s-h)*sign>1.) & ((s-h)*sign<7.)
            anchor = 0. if sign<0 else length
            coeff,info = fit(s[ix],t[ix],z[ix],anchor,mid)
            stats[name][label] = info
            anchors.append((coeff,mid))
        plans.append(anchors)

    def estimate(s,t):
        """Hermite cubique en long et raccords de 0,7 m en travers entre les voies."""
        r = np.clip(s/length,0.,1.)
        result = np.zeros_like(r,dtype='float64')
        for i,((pa,ta),(pb,tb)) in enumerate(plans):
            h0 = pa[0]+pa[2]*(t-ta)
            h1 = pb[0]+pb[2]*(t-tb)
            val = h0+(h1-h0)*(3.-2.*r)*r*r
            val += length*r*(1.-r)*((1.-r)*pa[1]-r*pb[1])
            val += np.minimum(0.,s)*pa[1]+np.maximum(0.,s-length)*pb[1]
            if i==0:
                result=val
            else:
                weight=np.clip(.5+(t-edge(borders[i],s))/.7,0.,1.)
                result += (val-result)*weight
        return result

    mask = ((s>=p0-MARGE)&(s<=p1+MARGE)&
            (t>=edge(borders[0],s)-.4)&(t<=edge(borders[-1],s)+.4))
    zinf = estimate(s[mask],t[mask])
    if not np.all((zinf>level[0])&(zinf<level[1])):
        raise ValueError("Étage inattendu")
    control=[]
    for ex,ny,alt in check:
        if not level[0]<alt<level[1]: continue
        sx,tx=local(ex,ny)
        if -7<sx<length+7 and edge(borders[0],sx)<tx<edge(borders[-1],sx):
            control.append(dict(x=ex,y=ny,z_fpc_m=alt,s=sx,t=tx,z_modele_m=float(estimate(sx,tx))))
    # Profils échantillonnés tous les 0,50 m, en coordonnées projetées absolues.
    for i,name in enumerate(routes):
        coords=[]
        for d in np.arange(-3,length+3,.5):
            mid=(edge(borders[i],d)+edge(borders[i+1],d))/2
            coords.append([*world(d,mid),float(estimate(d,mid))])
        axes.append(dict(type='Feature',properties=dict(gid=gid,couloir=name),
                         geometry=dict(type='LineString',coordinates=coords)))
    info = dict(portail_sud=a.tolist(),portail_nord=b.tolist(),direction_nord=u.tolist(),
                direction_fleuve=v.tolist(),longueur_m=length,separations_m=borders,
                hauteurs_m=[float(zinf.min()),float(zinf.max())],ajustement=stats,
                controles_fpc=control)
    return rows[mask],cols[mask],zinf,axes,info

def generer():
    pts=lire(RACINE/'Donnees'/'voirie'/'fpcpointcotesol.geojson')['features']
    check=sorted({(*f['geometry']['coordinates'][:2],f['properties']['altitude'])
                  for f in pts if f['properties'].get('altitude') is not None})
    ouvrages=polygones(ZONE)
    with np.load(CACHE/'points.npz') as data:
        if tuple(data['zone'])!=ZONE: raise ValueError("Hors pilote")
        sol=data['sol']
    bas=np.full_like(sol,NODATA)
    features=[]
    info={}
    for gid in PARAMS:
        r,c,z,axes,metadata=trame(gid,ouvrages[gid],sol,check)
        bas[r,c]=z
        features.extend(axes)
        info[str(gid)]=metadata
        print(gid,metadata['hauteurs_m'],len(r),'cellules',
              'contrôles FPC',np.round([p['z_modele_m']-p['z_fpc_m'] for p in metadata['controles_fpc']],3))
    tmp=CACHE/f'tremies-{os.getpid()}.part.tif'
    with raster(tmp,'w',driver='GTiff',crs='EPSG:2154',transform=from_origin(ZONE[0],ZONE[3],PAS,PAS),
                width=bas.shape[1],height=bas.shape[0],count=1,dtype='float32',nodata=NODATA,
                tiled=True,blockxsize=256,blockysize=256,compress='ZSTD',predictor=3,sparse_ok=True) as ds:
        ds.write(bas,1)
        ds.set_band_unit(1,'m')
        ds.update_tags(copyright=AUTEUR,reference_verticale='NGF-IGN69',source=source('nuage'),
                       methode='Interpolation Hermite entre les chaussées mesurées aux portails FPC 1317 et 1318',
                       precautions='Approximatif sous couvert. Ce produit ne donne pas le gabarit libre.')
    tmp.replace(CACHE/'tremies.tif')
    sauvegarder(CACHE/'tremies.json',info)
    sauvegarder(CACHE/'tremies.geojson',dict(type='FeatureCollection',features=features,
                crs=dict(type='name',properties=dict(name='urn:ogc:def:crs:EPSG::2154'))))

if __name__=='__main__': generer()
