"""Assembler le relief terrestre et ses textures. Aucune opération réseau."""
import argparse
import datetime as dt
import gzip
import io
import json
import math
import os
from pathlib import Path
import shutil
import time

import cv2
import numpy as np
import shapely as sh

from relief import ROOT,CACHE,MESHES,TEXTURES,INDEX,pattern,topology
from sources_sol import PILOT,Survey
from falaises import SPECIAL,refine,verify
from orthobords import location as ortho_ign

ORIGIN=(843000,6519000)
SPECS={250:(0,1,2048),500:(1,2,1024),1000:(2,5,2048)}
VERSION=1
BUDGET=8_000_000_000

def write(path,content):
    tmp=path.with_suffix(path.suffix+f'.{os.getpid()}.part')
    tmp.write_bytes(content)
    for k in range(6):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if k==5:
                raise
            time.sleep(.2)

def save(path,data):
    write(path,json.dumps(data,ensure_ascii=False,indent=2).encode())

def domain():
    doc=json.loads(gzip.decompress((ROOT/'Donnees'/'reseau'/'communes.geojson.gz').read_bytes()))
    if len(doc['features'])!=58:
        raise ValueError('Réviser le découpage administratif')
    return sh.union_all([sh.make_valid(sh.geometry.shape(f['geometry'])) for f in doc['features']])

def naming(x,y,size):
    return f'T_{x}_{y}_{size}'

def plan(area):
    """Sélectionner des feuilles d'un découpage quaternaire sans recouvrement."""
    focus=sh.box(*PILOT)
    center=sh.Point(*ORIGIN)
    def visit(x,y,side):
        poly=sh.box(x,y,x+side,y+side)
        if not area.intersects(poly):
            return
        if ((side==1000 and poly.distance(center)<3000)
                or (side==500 and poly.intersects(focus))):
            half=side//2
            for i,j in [(0,0),(0,half),(half,0),(half,half)]:
                yield from visit(x+i,y+j,half)
        else:
            lod,step,pixels=SPECS[side]
            result=dict(id=naming(x,y,side),bbox=[x,y,x+side,y+side],step_m=step,lod=lod,
                       pixels=pixels,texture=naming(x,y,side),pilot=poly.intersects(focus))
            if result['id'] in SPECIAL:
                result['adaptive_step_m']=.5
            yield result
    x0,y0,x1,y1=area.bounds
    tiles=[]
    sh.prepare(area)
    for x in range(math.floor(x0/1000)*1000,math.ceil(x1),1000):
        for y in range(math.floor(y0/1000)*1000,math.ceil(y1),1000):
            tiles.extend(visit(x,y,1000))
    def order(row):
        x,y,x1,y1=row['bbox']
        return (not row['pilot'],row['lod'],((x+x1)/2-ORIGIN[0])**2+((y+y1)/2-ORIGIN[1])**2)
    ordered=sorted(tiles,key=order)
    # Appuis routiers validés en dehors des 58 communes. Ce plan versionné permet
    # de construire le terrain avant les objets qui demandent son altitude.
    extensions=json.loads(Path(__file__).with_name('extensions_axes.json').read_bytes())['tiles']
    used=sh.union_all([sh.box(*r['bbox']) for r in ordered])
    for edge in extensions:
        x,y,x1,y1=edge['bbox']
        poly=sh.box(x,y,x1,y1)
        if x1-x!=500 or y1-y!=500 or x%500 or y%500 or poly.intersection(used).area:
            raise ValueError(f"Extension routière incompatible {edge['id']}")
        key=naming(x,y,500)
        ordered.append(dict(id=key,bbox=[x,y,x1,y1],step_m=5,lod=2,pixels=1024,texture=key,
                            pilot=False,road_margin=True))
        used=sh.union_all([used,poly])
    return ordered

def generate(row,src,area):
    start=time.monotonic()
    key=row['id']
    x,y,x1,y1=row['bbox']
    size=x1-x
    step=row['step_m']
    xy=pattern(size,step)[0]
    east=(xy[:,0]+x).astype('float64')
    north=(xy[:,1]+y).astype('float64')
    z,missing,pilot_nodes=src.heights(east,north)
    missing_inside=0
    if missing.any():
        missing_inside=int(sh.intersects_xy(area,east[missing],north[missing]).sum())
    rge=src.last_rge
    rge_inside=int(sh.intersects_xy(area,east[rge],north[rge]).sum()) if rge.any() else 0
    optional={}
    adaptive={}
    if key in SPECIAL:
        vertices,faces,offset,adaptive=refine(x,y,z,src,median=False,half=True)
        verify(vertices,faces,offset)
        optional['cell_offsets']=offset
        xy=vertices[:,:2]-[x,y]
        z=vertices[:,2]
    else:
        vertices=np.column_stack([east,north,z])
        faces=topology(size,step,z)
    uv=np.column_stack((xy[:,0],size-xy[:,1])).astype('float32')/size
    color=np.full((len(vertices),3),255,'uint8')
    buffer=io.BytesIO()
    np.savez_compressed(buffer,vertices=vertices,faces=faces,color=color,material=np.array('terrain'),
                         role=np.array('terrain'),uv=uv,texture=np.array(key),**optional)
    blob=buffer.getvalue()
    jpeg,params=src.texture(row['bbox'],row['pixels'])
    write(TEXTURES/(key+'.jpg'),jpeg)
    write(MESHES/(key+'.npz'),blob)
    return dict(row,vertices=len(vertices),faces=len(faces),zmin=float(z.min()),zmax=float(z.max()),
                lidar_vertices=pilot_nodes,dem_fallback_vertices=int(missing.sum()),
                dem_fallback_inside=missing_inside,rge_vertices=int(rge.sum()),rge_inside=rge_inside,mesh_bytes=len(blob),texture_bytes=len(jpeg),
                duration_s=round(time.monotonic()-start,3),**adaptive,**params)

def index(total,records,area):
    return dict(version=VERSION,crs='EPSG:2154',vertical='NGF-IGN69',unit='m',origin='southwest',
                bounds_order='xmin ymin xmax ymax',uv_origin='northwest',
                date_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                target_tiles=total,complete=total==len(records),count=len(records),
                domain_area_m2=area.area,communes=58,tiles=records)

def build(limit=None,pilot=False,force=False):
    for folder in (CACHE,MESHES,TEXTURES):
        folder.mkdir(parents=True,exist_ok=True)
    cv2.setNumThreads(2)
    area=domain()
    tiles=plan(area)
    print('Plan',len(tiles),'dalles,',sum(t['pilot'] for t in tiles),'au pilote',flush=True)
    save(CACHE/'plan.json',dict(crs='EPSG:2154',tiles=tiles))
    previous={}
    if INDEX.exists():
        doc=json.loads(INDEX.read_bytes())
        if doc['version']!=VERSION:
            raise ValueError('Versions de générateur différentes')
        previous={t['id']:t for t in doc['tiles']}
    finished=[]
    todo=[]
    image_updates=set()
    for row in tiles:
        key=row['id']
        old=previous.get(key,{})
        valid=all(row[k]==old.get(k) for k in row)
        for folder,ext,field in [(MESHES,'.npz','mesh_bytes'),(TEXTURES,'.jpg','texture_bytes')]:
            path=folder/(key+ext)
            valid=valid and path.is_file() and path.stat().st_size==old[field]
        if valid:
            finished.append(old)
        if valid and old.get('dem_fallback_vertices') and 'rge_vertices' not in old:
            from complement import OUTPUT as RGE
            valid=not RGE.exists()
        if valid and old.get('rgb_fallback_px') and not old.get('bd_ortho_px'):
            valid=not ortho_ign(row['bbox']).is_file()
            if not valid and not force:
                image_updates.add(key)
        if ((not pilot or row['pilot']) and (force or not valid) and
                (limit is None or len(todo)<limit)):
            todo.append(row)
    if not todo:
        print('Dalles à jour.',flush=True)
        return
    used=sum(f.stat().st_size for folder in (CACHE,ROOT/'Donnees'/'terrain')
             for f in folder.rglob('*') if f.is_file())
    with Survey() as survey:
        for i,row in enumerate(todo):
            if used+100_000_000>BUDGET or shutil.disk_usage(ROOT).free<15*2**30:
                raise OSError('Budget de terrain ou espace disque insuffisant')
            if row['id'] in image_updates:
                old=previous[row['id']]
                jpeg,params=survey.texture(row['bbox'],row['pixels'])
                write(TEXTURES/(row['id']+'.jpg'),jpeg)
                result=dict(old,texture_bytes=len(jpeg),**params)
            else:
                result=generate(row,survey,area)
            if row['id'] in previous:
                rec=previous[row['id']]
                used-=rec['mesh_bytes']+rec['texture_bytes']
                finished=[t for t in finished if t['id']!=row['id']]
            finished.append(result)
            used+=result['mesh_bytes']+result['texture_bytes']
            if i<32 or i%5==4 or i==len(todo)-1:
                by_id={t['id']:t for t in finished}
                ordered=[by_id[r['id']] for r in tiles if r['id'] in by_id]
                save(INDEX,index(len(tiles),ordered,area))
            print(f"{len(finished):4d}/{len(tiles)} {row['id']}  {result['zmin']:.2f}–{result['zmax']:.2f} m  "
                  f"{result['duration_s']:.2f} s   marge MNT {result['dem_fallback_vertices']} "
                  f"({result['dem_fallback_inside']} int.)  {used/1e6:.1f} Mo",flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot',action='store_true',help='Dalles recoupant la zone du pont uniquement')
    parser.add_argument('--limit',type=int,help='Nombre maximal de nouvelles dalles')
    parser.add_argument('--force',action='store_true',help='Recalculer aussi les dalles déjà produites')
    args=parser.parse_args()
    build(args.limit,args.pilot,args.force)
