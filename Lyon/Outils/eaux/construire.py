"""Maillages d'eau régionaux par carrés Lambert-93. Exécution locale, séquentielle."""
import os
from collections import defaultdict
import math
from pathlib import Path
import json
from niveaux import (sh,np,Modele,texcoords,sources,GRID,OUT,FLOW_IDS,dampoints)
from complements import bounds, only_polygon, protected
from sources import save,write,read,sha,PILOT,DATA

MESH=OUT/'meshes'
MASK=OUT/'masques'
MIN_AREA=1.e-7

def bboxes(g,step):
    a,b,c,d=g.bounds
    x=np.arange(math.floor(a/step)*step,math.ceil(c/step)*step,step,dtype='int32')
    y=np.arange(math.floor(b/step)*step,math.ceil(d/step)*step,step,dtype='int32')
    return np.stack(np.meshgrid(x,y),axis=-1).reshape(-1,2)

def quadrants(g,step):
    xy=bboxes(g,step)
    boxes=sh.box(*xy.T,*(xy+step).T)
    sh.prepare(g)
    use=sh.intersects(g,boxes)
    clipped=sh.intersection(boxes[use],g)
    return ((tuple(k),piece) for k,raw in zip(xy[use],clipped) for piece in only_polygon(raw) if piece.area>MIN_AREA)

def decouper(g,step):
    # L'orientation des diagonales correspond exactement à Modele.height.
    xy=bboxes(g,step)
    box=sh.box(*xy.T,*(xy+step).T)
    sh.prepare(g)
    xy=xy[sh.intersects(g,box)]
    offsets=np.array([[[0,0],[1,0],[1,1]],[[0,0],[1,1],[0,1]]],dtype='float64')*step
    grid=(xy[:,None,None,:]+offsets).reshape(-1,3,2)
    cells=sh.polygons(grid)
    full=sh.covers(g,cells)
    pieces=sh.intersection(g,cells[~full])
    clipped=sh.get_parts(sh.constrained_delaunay_triangles(pieces))
    xy=sh.get_coordinates(clipped).reshape(-1,4,2)[:,:3]
    return np.concatenate([grid[full],xy])

def water(g,model):
    tri=np.round(decouper(g,model.step),8)
    d=tri[:,1:]-tri[:,0:1]
    area=d[:,0,0]*d[:,1,1]-d[:,0,1]*d[:,1,0]
    skip=np.abs(area)<2*MIN_AREA
    tri[area<0]=tri[area<0,::-1]
    tri=tri[~skip]
    if not len(tri):return None
    measured=float(np.sum(np.abs(area[~skip]))*.5)
    if abs(measured-g.area)>.001:raise ValueError(f'Triangulation incomplète {model.code} {measured} contre {g.area}')
    xy,index=np.unique(tri.reshape(-1,2),axis=0,return_inverse=True)
    fac=index.reshape(-1,3).astype('int32')
    z=model.height(xy)
    uv=texcoords(xy,model.gid)
    color=np.array((66,103,103) if model.tag=='water' else (58,106,108),dtype='uint8')
    v=np.c_[xy,z].astype('float64')
    return (v,fac,np.broadcast_to(color,v.shape),uv.astype('float32'))

def terrain(g,model,top):
    # h est une consigne de baisse maximale pour le terrain, en altitude IGN69.
    # Au niveau du Rhône pilote, les anciennes dalles et le masque local gardent la priorité.
    todo=[(g,top,0)]
    while todo:
        shape,z,depth=todo.pop()
        if np.ptp(z)>(.16 if depth<2 else .5) and depth<3 and model.tree is not None:
            size=(100,25,5)[depth]
            for _,p in quadrants(shape,size):
                xy=sh.get_coordinates(p)
                todo.append((p,model.height(xy),depth+1))
            continue
        low=float(z.min());high=float(z.max())
        h=math.floor((low-.28)*100)/100
        props={'h':h,'min_eau':round(low,4),'max_eau':round(high,4),'id':model.code,'matiere':model.tag}
        yield dict(type='Feature',properties=props,geometry=sh.geometry.mapping(shape))

def save_mesh(dest,parts):
    offset=0
    f=[]
    for v,t,c,uv in parts:
        f.append(t+np.int32(offset))
        offset+=len(v)
    faces=np.concatenate(f)
    vertices=np.concatenate([p[0]for p in parts])
    color=np.concatenate([p[2]for p in parts])
    uv=np.concatenate([p[3]for p in parts])
    material='water' if dest.name.endswith('_water_decor.npz') else 'basin'
    if not np.isfinite(vertices).all() or not np.isfinite(uv).all():raise ValueError('Coordonnées non finies')
    tmp=dest.with_name(f'{dest.stem}.{os.getpid()}.part.npz')
    np.savez_compressed(tmp,vertices=vertices,faces=faces,color=color,uv=uv,material=np.array(material),role=np.array('decor'))
    tmp.replace(dest)
    return dict(nom=dest.name,sommets=len(vertices),faces=len(faces),octets=dest.stat().st_size,
                z_min=float(vertices[:,2].min()),z_max=float(vertices[:,2].max()))

def build():
    MESH.mkdir(parents=True,exist_ok=True)
    MASK.mkdir(parents=True,exist_ok=True)
    domain=bounds()
    coverage=protected()
    central_hash=sha(PILOT/'meshes'/'water_decor.npz')
    sh.prepare(domain);sh.prepare(coverage)
    assembled=defaultdict(list)
    masks=defaultdict(list)
    report=[]
    ignored=[]
    gauges={}
    n=0
    for meta,g,xy,z,rge in sources():
        if meta['type']=='piscine' or meta['aire']<1.:
            ignored.append(dict(id=meta['id'],motif='piscine ou résidu < 1 m²'))
            continue
        if not sh.covers(domain,g):
            g=g.intersection(domain)
        if g.is_empty or g.area<.01:
            ignored.append(dict(id=meta['id'],motif='hors des dalles de terrain'))
            continue
        area=g.area
        if sh.intersects(coverage,g):
            g=g.difference(coverage)
        model=Modele(meta,xy,z,rge)
        if meta['gid'] in FLOW_IDS and meta['piece']==0:
            gauges[meta['gid']]=(g,model)
        chunks=0
        area_added=0.
        tiles=set()
        for region in only_polygon(g):
            for (east,north),part in quadrants(region,GRID):
                key=f'E{east}_N{north}'
                result=water(part,model)
                if result is None:continue
                area_added+=part.area
                tiles.add(key)
                chunks+=1
                assembled[(key,model.tag)].append(result)
                masks[key].extend(terrain(part,model,result[0][:,2]))
        info=dict(id=meta['id'],aire_brute_m2=meta['aire'],aire_sur_terrain=area,
                  aire_soustraite=area-g.area,aire_produite_m2=area_added,type=meta['type'],
                  categorie=meta['detail'],source=meta['source'],dalles=sorted(tiles),composantes=chunks,niveaux=model.summary)
        if meta['gid'] in FLOW_IDS:print(meta['id'],round(area_added),len(tiles),'dalles',flush=True)
        report.append(info)
        n+=1
    save(OUT/'biefs.json',dampoints(gauges))
    save(OUT/'surfaces.json',dict(produites=report,ecartees=ignored))
    # Les emprises et le maillage sont toujours recalculés depuis les mêmes contours.
    meshes=[]
    for (key,material),parts in sorted(assembled.items()):
        meshes.append(save_mesh(MESH/f'{key}_{material}_decor.npz',parts))
    for key,features in sorted(masks.items()):
        fc=dict(type='FeatureCollection',crs=dict(type='name',properties=dict(name='EPSG:2154')),features=features)
        write(MASK/f'{key}.geojson',json.dumps(fc,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode())
    if central_hash!=sha(PILOT/'meshes'/'water_decor.npz'):
        raise ValueError('Le maillage pilote a changé pendant le calcul')
    record=dict(crs='EPSG:2154',ordre='Est,Nord,H',vertical='NGF-IGN69',pas=GRID,
                source_pilote_sha256=central_hash,nb_dalles=len(masks),nombre_surfaces=n,
                superficie_m2=sum(r['aire_produite_m2'] for r in report),maillages=meshes,
                fichiers_masques=sorted([k+'.geojson'for k in masks]),masque_h='terrain à min(z, h) sous l’eau',
                nb_polygones_masques=sum(len(f)for f in masks.values()),
                sommets=sum(p['sommets']for p in meshes),faces=sum(p['faces']for p in meshes))
    save(OUT/'index.json',record)
    print({k:v for k,v in record.items()if k not in ('maillages','fichiers_masques')},flush=True)
    return record

if __name__=='__main__':build()
