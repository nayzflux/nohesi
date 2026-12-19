"""Convertir les volumes du CityGML LOD2 en fragments par commune puis par dalle."""
from concurrent.futures import ProcessPoolExecutor
from collections import Counter, defaultdict
from pathlib import Path
import argparse, json, os, time
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
import shapely as sh
from shell import blocks, building
from citydata import CACHE, catalog, locate, atomic_json, atomic_bytes
STAGE=CACHE/'secteurs'
SCHEMA=1
CRS={'type':'name','properties':{'name':'urn:ogc:def:crs:EPSG::2154'}}

def combine(parts):
    points=0
    d=defaultdict(list)
    for part in parts:
        for k,v in part.items():
            if k in ('role','material'):continue
            d[k].append(v+points if k=='faces' else v)
        points+=len(part['vertices'])
    return {k:np.concatenate(v) for k,v in d.items()}

def save_npz(path,arrays,compress=False):
    scratch=path.with_suffix('.npz.part')
    fn=np.savez_compressed if compress else np.savez
    with scratch.open('wb') as f:fn(f,**arrays)
    scratch.replace(path)

def feature(props,fp):
    return {'type':'Feature','id':props['building_id'],'properties':props,'geometry':json.loads(sh.to_geojson(fp))}

def save_features(path,features):
    data=dict(type='FeatureCollection',crs=CRS,features=features)
    atomic_bytes(path,json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8'))

def process(item):
    q,path,force=item
    uid=q['uid']
    folder=STAGE/uid
    folder.mkdir(exist_ok=True,parents=True)
    tag=folder/'done.json'
    source=json.loads(path.with_suffix('.gml.source.json').read_bytes())
    if not force and tag.exists():
        desc=json.loads(tag.read_bytes())
        if desc['schema']==SCHEMA and desc['sha256']==source['sha256']:
            return uid,'cache',desc['stats']['buildings']
    start=time.monotonic()
    stats=Counter()
    issues=[]
    files=defaultdict(lambda:defaultdict(list))
    footprints=defaultdict(list)
    for rank,gml_id,block in blocks(path):
        try:
            b,status=building(uid,rank,gml_id,block,stats)
        except Exception as e:
            raise RuntimeError(f'{path.name} #{rank} {gml_id}') from e
        if not b:
            issues.append(dict(rank=rank,gml_id=gml_id,reason=status))
            continue
        props,fp,parts=b
        tile=props['tile']
        footprints[tile].append(feature(props,fp))
        for mat,part in parts.items():files[tile][mat].append(part)
    for tile,gr in files.items():
        save_features(folder/(tile+'.geojson'),footprints[tile])
        for mat,parts in gr.items():
            save_npz(folder/(tile+'_'+mat+'.npz'),combine(parts))
    result=dict(schema=SCHEMA,sha256=source['sha256'],name=q['libofficiel'],uid=uid,
                source=source['url'],stats=stats,issues=issues,
                tiles={k:sorted(v) for k,v in files.items()})
    atomic_json(tag,result)
    return uid,round(time.monotonic()-start,1),len(files),stats['buildings'],len(issues),stats['triangulation_mismatch']

def selected(group,ids,cat):
    if ids:return ids
    if group=='pilote':return ['69382','69383','69387']
    if group=='lyon':return [uid for uid in cat if uid.startswith('6938')]
    if group=='disponible':return [uid for uid in cat if locate(cat[uid])]
    return list(cat)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--groupe',choices=['pilote','lyon','disponible','metropole'],default='pilote')
    a.add_argument('--workers',type=int,default=1)
    a.add_argument('--force',action='store_true')
    a.add_argument('ids',nargs='*')
    args=a.parse_args()
    cat=catalog()
    batch=[]
    for uid in selected(args.groupe,args.ids,cat):
        q=cat[uid]
        path=locate(q)
        if not path: raise FileNotFoundError(f'{uid} {q["file"]}')
        batch.append((q,path,args.force))
    print('Secteur, secondes, dalles, bâtiments, lacunes, incohérences',flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for record in executor.map(process,batch):print(*record,flush=True)

if __name__=='__main__':main()

