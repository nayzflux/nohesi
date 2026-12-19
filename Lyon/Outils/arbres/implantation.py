"""Reconcile municipal street-tree and PCRS axes with the 2023 survey."""
from collections import Counter
import math
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
import shapely
from shapely import geometry as geom
import rasterio
from sources import ROOT,DATA,CACHE,BBOX,load,save_json
from specimens import choose,seed

def raster(file):
    with rasterio.open(file) as s:
        if s.crs.to_epsg()!=2154: raise ValueError(f'Projection {file}')
        return s.read(1),~s.transform

def disk(r,x,y,radius):
    a,t=r
    u,v=t*(x,y)
    s=round(radius*t.a)+1
    yy,xx=np.mgrid[max(0,int(v)-s):min(a.shape[0],int(v)+s+1),max(0,int(u)-s):min(a.shape[1],int(u)+s+1)]
    f=(yy+.5-v)**2+(xx+.5-u)**2<=(radius*t.a)**2
    return a[yy[f],xx[f]]

def sample(r,x,y):
    a,t=r
    u,v=t*(x,y)
    return a[np.clip(np.floor(v).astype(int),0,a.shape[0]-1),np.clip(np.floor(u).astype(int),0,a.shape[1]-1)]

def point(f):
    g=f['geometry']
    c=g['coordinates']
    if g['type']=='MultiPoint':
        assert len(c)==1
        c=c[0]
    return (c+[0.])[:3]

def layers(path):
    if not path.exists(): return []
    return [shapely.force_2d(geom.shape(f['geometry'])) for f in load(path)['features']]

def match(a,b,props):
    # Shared 1:1 assignment includes vacancies. Filter only after matching so that
    # a stump in the current inventory cannot reappear via an older PCRS axis.
    da=cKDTree(a)
    db=cKDTree(b[:,:2])
    pairs=da.sparse_distance_matrix(db,max_distance=3.85,output_type='coo_matrix')
    todo=sorted(zip(pairs.data,pairs.row,pairs.col))
    matches={}
    taken=set()
    for d,i,j in todo:
        if i in matches or j in taken: continue
        if d>1.8 and (props[i].get('anneeplantation') or 0)>=2024: continue
        matches[int(i)]=(int(j),float(d))
        taken.add(int(j))
    return matches,taken,da.query(b[:,:2])

def trunk_height(raster_z,quality,x,y):
    h=disk(raster_z,x,y,.39)
    h=h[(h>148)&(h<200)]
    if h.size==0: return None,None
    q=int(sample(quality,x,y))
    return float(np.median(h)),q

def crown(r,xy,z,initial_d):
    x,y=xy
    rad=float(np.clip(initial_d*.25,1.35,3.8))
    central=disk(r,x,y,rad)
    h=central[central>z+1.6]-z
    support=float(len(h)/len(central)) if len(central) else 0
    if len(h)<6: return 0,support,0,None
    top=float(np.percentile(h,98.5))
    # A shoulder along each of 36 radial transects. Stop after a gap of
    # ~1 m. The median of opposite rays resists continuous avenue canopies.
    theta=np.arange(36)*2*math.pi/36
    reach=np.arange(.15,np.clip(max(.84*initial_d,.48*top),2.5,13),.25)
    xx=x+np.cos(theta[:,None])*reach
    yy=y+np.sin(theta[:,None])*reach
    observed=(sample(r,xx,yy)-z)>max(1.7,.32*top)
    ends=~(observed[:,:-3]|observed[:,1:-2]|observed[:,2:-1]|observed[:,3:])
    extent=np.where(ends.any(axis=1),ends.argmax(axis=1),len(reach)-1)
    widths=reach[extent[:18]]+reach[extent[18:]]
    d=float(np.percentile(widths,36))
    # A smooth 2nd angular harmonic gives a major axis modulo 180 degrees.
    harmonic=(widths*np.exp(2j*theta[:18])).sum()/widths.sum()
    return top,support,d,(float(np.angle(harmonic)*.5),float(abs(harmonic)))

def estimate(prop,measurement,year,new):
    top,support,dl,ellipse=measurement
    h0,d0,stem,dbh=(float(prop.get(k) or 0) for k in ('hauteurtotale_m','diametrecouronne_m','hauteurfut_m','circonference_cm'))
    dbh/=100*math.pi
    has_height=h0>1.5
    use_top=top>2. and support>.18 and not new
    if not has_height: h=top if use_top else 3.8
    elif use_top:
        # Inventory dates differ by up to 14 years. Do not copy a tall
        # neighbour over a recent planting, prune or low understory tree.
        valid=(top<=1.56*h0+1.5 and top>=.48*h0)
        mix=(.72 if year<=2021 else .49 if year<=2023 else .25) if valid else 0
        h=h0+mix*(top-h0)
    else: h=h0
    if d0<1:
        d0=float(np.clip(dl if use_top else .54*h,max(1.2,.22*h),min(20,1.25*h)))
    d=d0
    if use_top and .54*d0<dl<1.6*d0:
        d=d0+((.42 if year<2023 else .22)*(dl-d0))
    if use_top and year<2022 and dbh and d0<.255*h and d0<14*dbh and dl>1.7*d0:
        # A previous pruning survey can predate visible regrowth by years.
        # Limit the adjustment by measured girth and avoid a neighbour's crown.
        d=max(d,min(dl*.82,h*.38,19*dbh))
    if not dbh: dbh=.036*d
    if stem==0 and prop.get('genre') not in ('Cercis','Cornus','Amelanchier','Magnolia'): stem=min(h*.31,4.)
    return max(2.15,h),max(1.15,d),stem,dbh,ellipse if use_top else None

def build():
    al=load(DATA/'alignements.geojson')['features']
    pc=load(DATA/'pcrs.geojson')['features']
    props=[p['properties'] for p in al]
    a=np.asarray([point(p) for p in al])[:,:2]
    b=np.asarray([point(p) for p in pc])
    matched,occupied,(da,idx)=match(a,b,props)
    atlas=raster(CACHE/'cime.tif')
    relief=ROOT/'Cache'/'releves'
    soil=raster(relief/'sol.tif')
    quality=raster(relief/'qualite.tif')
    voirie=ROOT/'Donnees'/'voirie'
    water=shapely.union_all(layers(voirie/'fpcplandeau.geojson'))
    road=shapely.union_all(layers(ROOT/'Cache'/'voirie'/'chaussees.geojson'))
    facade=shapely.STRtree(layers(voirie/'facadepcrs.geojson'))
    probes=[]
    reasons=Counter()
    for i,p in enumerate(props):
        if p.get('genre') in ('Emplacement libre','Souche',None) or p.get('architecture') in (None,'Sans arbre'):
            reasons['emplacements_non_plantes']+=1
            continue
        j,delta=matched.get(i,(None,None))
        probes.append((i,j,delta))
    for j in range(len(pc)):
        if j in occupied: continue
        if da[j]<4.25 or (da[j]<5.5 and props[idx[j]].get('architecture')=='Sans arbre'):
            reasons['pcrs_proche_alignement']+=1
            continue
        probes.append((None,j,None))
    proposals=[]
    for i,j,delta in probes:
        x,y=b[j,:2] if j is not None else a[i]
        if not (BBOX[0]<=x<BBOX[2] and BBOX[1]<=y<BBOX[3]):
            reasons['hors_emprise']+=1
            continue
        p=props[i] if i is not None else {}
        axis=pc[j]['properties'] if j is not None else {}
        uid=al[i]['id'] if i is not None else pc[j]['id']
        rng=np.random.default_rng(seed(uid))
        pos=geom.Point(x,y)
        z,q=trunk_height(soil,quality,x,y)
        if z is None or q in (5,6,7) or water.contains(pos):
            reasons['hors_sol']+=1
            continue
        dist=100.
        if len(facade.geometries):
            dist=pos.distance(facade.geometries[facade.nearest(pos)])
            if dist<.48:
                reasons['facade']+=1
                continue
        date=int((p.get('datereleve') or '0000')[:4])
        new=(p.get('anneeplantation') or 0)>=2023
        m=crown(atlas,(x,y),z,float(p.get('diametrecouronne_m') or 6))
        top,support,diam,_=m
        if i is None and (top<2.6 or support<.32 or diam<1.2):
            reasons['pcrs_sans_cime']+=1
            continue
        if i is not None and date<2023 and not new and j is None and (top<1.7 or support<.05):
            reasons['inventaire_ancien_sans_cime']+=1
            continue
        h,d,stem,dbh,ell=estimate(p,m,date,new)
        s=choose(rng,p.get('genre'),h,d,stem,dbh)
        if ell is not None and ell[1]>.038:
            yaw=math.degrees(ell[0])+rng.uniform(-13,13)+180*int(rng.integers(2))
            aspect=min(1.24,1+1.14*ell[1])
        else:
            yaw=rng.uniform(0,360)
            aspect=rng.uniform(.95,1.06)
        rx,ry=.5*d*aspect,.5*d/aspect
        if dist<.51*d:
            # Approximate facade pruning with an ellipse parallel to the wall.
            front=facade.geometries[facade.nearest(pos)]
            from shapely.ops import nearest_points
            nearest=nearest_points(pos,front)[1]
            yaw=math.degrees(math.atan2(nearest.y-y,nearest.x-x))+90+180*int(rng.integers(2))
            rx=max(rx,.5*d)
            ry=max(.61*.5*d,min(ry,dist+.12))
        # Radius is the envelope for the photogrammetry removal pass.
        src='alignement+pcrs' if j is not None and i is not None else 'alignement' if i is not None else 'pcrs+lidar'
        inst=dict(id=s.id,e=round(float(x),3),n=round(float(y),3),h=round(z,3),
            scale=[round(float(v),6) for v in (2*rx/s.d,2*ry/s.d,h/s.h)],
            yaw=round(float(yaw%360),3),rayon=round(max(rx,ry),3),hauteur=round(h,3),
            rayon_x=round(rx,3),rayon_y=round(ry,3),origine=src,source_id=uid,
            alignement=p.get('identifiant'),pcrs=axis.get('gid'),genre=p.get('genre'),
            essence=p.get('essence'),voie=p.get('nomvoie'),localisation=p.get('localisation'),
            releve=p.get('datereleve'),plantation=p.get('anneeplantation'),
            ecart_axes_m=None if delta is None else round(delta,3),
            diametre_tronc_m=round(dbh,3),hauteur_fut_m=round(stem,3),
            lidar_haut_m=round(top,3) if top else None,occupation=round(support,3),
            qualite_sol=q,sol_lidar=round(z,3),distance_facade_m=round(dist,2),
            sur_chaussee=bool(road.contains(pos)))
        # Retain exact PCRS axes first. Resolve rare duplicates deterministically.
        proposals.append(((0 if i is not None and j is not None else 1 if i is not None else 2, -support, uid),inst))
    instances=[]
    accepted=[]
    for _,item in sorted(proposals):
        x,y=item['e'],item['n']
        if any((u-x)**2+(v-y)**2<2.25**2 for u,v in accepted):
            reasons['doublon_proche']+=1
            continue
        accepted.append((x,y))
        instances.append(item)
    instances.sort(key=lambda k:k['source_id'])
    centers=np.asarray([(t['e'],t['n']) for t in instances])
    d=cKDTree(centers).query(centers,k=2)[0][:,1]
    assert d.min()>=2.25
    def stats(key):
        return dict(Counter(str(t[key]) for t in instances).most_common())
    summary=dict(inventaires=len(al),pcrs=len(pc),matches=len(matched),exclusions=dict(reasons),
            instances=len(instances),distance_min_m=round(float(d.min()),3),
            origine=stats('origine'),genres=stats('genre'),modeles=stats('id'),sol=stats('qualite_sol'),
            sur_chaussee=sum(int(t['sur_chaussee']) for t in instances),
            sans_cime=sum(int(t['lidar_haut_m'] is None) for t in instances))
    features=[dict(type='Feature',geometry=dict(type='Point',coordinates=[t['e'],t['n']]),
                   properties=dict(source_id=t['source_id'],rayon=round(float(np.clip(.4+.60*t['diametre_tronc_m'],.55,.9)),2),
                    tronc_m=t['diametre_tronc_m'],h=t['h'],voie=t['voie'],localisation=t['localisation'],sur_chaussee=t['sur_chaussee']))
              for t in instances]
    save_json(CACHE/'emprises.geojson',dict(type='FeatureCollection',crs=dict(type='name',properties=dict(name='EPSG:2154')),features=features))
    save_json(CACHE/'implantation.json',summary,2)
    save_json(CACHE/'instances.json',instances)
    print(summary)
if __name__=='__main__': build()

