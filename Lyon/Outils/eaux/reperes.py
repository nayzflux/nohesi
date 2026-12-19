"""Vérification locale par classe 9 primaire sur des dalles de part et d'autre des barrages."""
from mesurer import np,sh,ROOT,OUT,DATA,CC,regions,read,sha,save,write
from sources import get,WFS,FPC
from pyproj import Transformer
import laspy,requests,hashlib,datetime,os,argparse

L93=Transformer.from_crs(3946,2154,always_xy=True)
API='https://www.data.gouv.fr/api/1/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon/'
BASE='https://data.grandlyon.com/files/grandlyon/imagerie/mnt2023/lidar/laz/'
LAYER='metropole-de-lyon:ima_gestion_images.imamnt2023laz500mcc46'
PROBES={'18420_51845':'Couzon','18430_51675':'Pierre-Bénite ouest','18430_51685':'Pierre-Bénite est',
        '18485_51755':'Cusset','18570_51785':'Jonage'}
SHARED={'18420_51855':'Saône amont'}
BUDGET=445_000_000
RAW=DATA/'lidar'
CAL=OUT/'lidar'

def download(session,key,online):
    name=key+'.laz'
    path=RAW/name
    meta=RAW/(name+'.json')
    if path.exists() and meta.exists():
        if sha(path)!=read(meta)['sha256']:raise ValueError(f'Empreinte invalide {key}')
        return path
    if not online:raise FileNotFoundError(f'{path} absent. Utiliser --fetch')
    raw_size=sum(p.stat().st_size for p in RAW.glob('*.laz'))
    x,y=[100*int(t)+250 for t in key.split('_')]
    geodata,origin=get(session,WFS,dict(service='WFS',version='2.0.0',request='GetFeature',typeNames=LAYER,
              outputFormat='application/json',srsName='EPSG:3946',count=2,
              bbox=f'{x-2},{y-2},{x+2},{y+2},EPSG:3946'),50000)
    item,=geodata['features']
    url=item['properties']['url'].strip()
    if url!=BASE+name or item['properties']['campagne_releve']!='2023':raise ValueError(item['id'])
    tmp=path.with_name(f'{path.name}.{os.getpid()}.part')
    try:
        with session.get(url,timeout=(10,90),stream=True,allow_redirects=False) as r:
            size=int(r.headers.get('Content-Length',0))
            if r.status_code!=200 or not 1<=size<=BUDGET-raw_size:raise ValueError(f'Volume refusé {size}')
            digest=hashlib.sha256()
            with tmp.open('wb') as stream:
                for block in r.iter_content(2**20):
                    if stream.tell()+len(block)>size:raise ValueError('Flux incohérent')
                    digest.update(block);stream.write(block)
                if stream.tell()!=size:raise ValueError('Flux tronqué')
            info=dict(source=API,url=url,index=origin,updated=r.headers.get('Last-Modified'),
                      licence='lov2',bytes=size,sha256=digest.hexdigest(),gid=item['id'],
                      recupere=datetime.datetime.now(datetime.timezone.utc).isoformat())
        save(meta,info)
        tmp.replace(path)
        return path
    finally:
        if tmp.exists():tmp.unlink()

def lidar(path):
    out=CAL/(path.stem+'.npz')
    expected=sha(path)
    if out.exists():
        with np.load(out,allow_pickle=False) as cache:
            if 'source_sha256' in cache and str(cache['source_sha256'])==expected:return
    xy=[];z=[]
    with laspy.open(path,laz_backend=laspy.LazBackend.Lazrs) as f:
        if f.header.parse_crs().to_epsg()!=3946:raise ValueError('SCR')
        total=0
        for pts in f.chunk_iterator(600000):
            total+=len(pts)
            ix=np.asarray(pts.classification)==9
            if not ix.any():continue
            x,y=L93.transform(np.asarray(pts.x)[ix],np.asarray(pts.y)[ix])
            xy.append(np.c_[x,y]);z.append(np.asarray(pts.z)[ix])
        if total!=f.header.point_count:raise ValueError('Nuage incomplet')
    coords=np.concatenate(xy) if xy else np.empty((0,2))
    heights=np.concatenate(z) if z else np.empty(0)
    print(path.name,total,'points et',len(heights),'retours eau',flush=True)
    tmp=out.with_suffix('.tmp.npz')
    np.savez_compressed(tmp,xy=coords,z=heights,total=np.array(total),source_sha256=np.array(expected))
    tmp.replace(out)

def observations(online):
    RAW.mkdir(exist_ok=True,parents=True)
    CAL.mkdir(exist_ok=True,parents=True)
    with requests.Session()as session:
        session.headers.update({'User-Agent':'Lyon-Hydro/1.0','Accept-Encoding':'identity'})
        if online and any(not (RAW/(key+'.laz')).exists() or not (RAW/(key+'.laz.json')).exists()
                          for key in PROBES):
            meta,origin=get(session,API,budget=2_000_000)
            if meta['license']!='lov2' or not any(LAYER in r['url']for r in meta['resources']):
                raise ValueError('Licence ou couche modifiée')
        for key in PROBES:lidar(download(session,key,online))
    for key in SHARED:
        path=ROOT/'Donnees'/'terrain'/'couzon'/(key+'.laz')
        if path.exists():lidar(path)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fetch',action='store_true')
    observations(p.parse_args().fetch)
