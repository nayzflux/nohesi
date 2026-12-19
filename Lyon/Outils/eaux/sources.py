"""Surfaces d'eau de la Métropole, empreintes et millésimes. Récupération explicite et bornée."""
from pathlib import Path
import os,json,argparse,hashlib,datetime,gzip
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'Donnees'/'eaux'
OUT=ROOT/'Cache'/'eaux'
DEM=ROOT/'Donnees'/'reseau'/'MNT2023_Altitude_50cm.tif'
RGE=ROOT/'Cache'/'terrain'/'rge_5m.tif'
BORDER=ROOT/'Donnees'/'reseau'/'communes.geojson.gz'
PILOT=ROOT/'Cache'/'rhone'
WFS='https://data.grandlyon.com/geoserver/metropole-de-lyon/ows'
CAT='https://www.data.gouv.fr/datasets/surface-en-eau-de-la-metropole-de-lyon'
FPC='metropole-de-lyon:fpc_fond_plan_communaut.'
IGN='https://data.geopf.fr/wfs/ows'
BDTOPO='https://www.data.gouv.fr/datasets/bd-topo-r'
LAYERS={'surfaces':(WFS,FPC+'fpcplandeaudetail',CAT,2500),
        'bdtopo':(IGN,'BDTOPO_V3:surface_hydrographique',BDTOPO,10000),
        'ouvrages':(IGN,'BDTOPO_V3:construction_lineaire',BDTOPO,25000),
        'emprises':(IGN,'BDTOPO_V3:construction_surfacique',BDTOPO,25000)}
RESERVE=350_000_000  # hors LAZ (445 Mo) et fiches des catalogues

def write(path,content):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(f'{path.name}.{os.getpid()}.part')
    tmp.write_bytes(content)
    tmp.replace(path)

def save(path,data):
    write(path,json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False).encode('utf-8'))

def read(path):
    if path.suffix=='.gz':
        with gzip.open(path,'rb') as f:return json.load(f)
    return json.loads(path.read_bytes())

def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def get(session,url,params=None,budget=RESERVE):
    with session.get(url,params=params,timeout=(15,120),stream=True) as resp:
        resp.raise_for_status()
        if int(resp.headers.get('Content-Length',0))>budget:raise ValueError('Volume HTTP trop grand')
        data=bytearray()
        for part in resp.iter_content(2**19):
            data+=part
            if len(data)>budget:raise ValueError('Volume décompressé trop grand')
        return json.loads(data),dict(url=resp.url,sha256=hashlib.sha256(data).hexdigest(),
                                   date=resp.headers.get('Date'),bytes=len(data))

def fetch(name,online):
    DATA.mkdir(parents=True,exist_ok=True)
    meta=DATA/(name+'.meta.json')
    path=DATA/(name+'.geojson.gz')
    if meta.exists() and path.exists():
        info=read(meta)
        if sha(path)!=info['sha256']:raise ValueError(f'Empreinte invalide {path}')
        return info
    if not online:raise FileNotFoundError(f'{path} absent. Utiliser --fetch')
    url,layer,catalog,maxfeatures=LAYERS[name]
    used=sum(read(p)['network_uncompressed'] for p in DATA.glob('*.meta.json'))
    features=[]
    pages=[]
    with requests.Session()as session:
        session.headers.update({'User-Agent':'Lyon-Hydro/1.0'})
        session.mount('https://', HTTPAdapter(max_retries=Retry(total=3,backoff_factor=2.,
                              allowed_methods={'GET'},status_forcelist=[429,500,502,503,504])))
        fiche,origin=get(session,catalog.replace('/datasets/','/api/1/datasets/')+'/',budget=1_000_000)
        if fiche['license']!='lov2' or (url==WFS and not any(layer in r['url'] for r in fiche['resources'])):
            raise ValueError(f"Vérifier la licence de {layer}")
        while len(features)<maxfeatures:
            params=dict(service='WFS',version='2.0.0',request='GetFeature',typeNames=layer,
                        outputFormat='application/json',srsName='EPSG:2154',count=2000,sortBy='gid',
                        startIndex=len(features))
            if url==IGN:
                params.update(bbox='831000,6496000,861000,6540000,EPSG:2154',count=5000,sortBy='cleabs')
            fc,entry=get(session,url,params,RESERVE-used)
            used+=entry['bytes']
            pages.append(entry)
            if not fc['crs']['properties']['name'].endswith('::2154'):raise ValueError('Projection')
            part=fc['features']
            if int(fc['numberReturned'])!=len(part) or not part:raise ValueError('Page WFS incomplète')
            features.extend(part)
            if len(features)==int(fc['numberMatched']):break
        else:raise ValueError('Nombre maximal dépassé')
    if len(set(f['id'] for f in features))!=len(features):raise ValueError('Doublons de géométries')
    data=dict(type='FeatureCollection',crs=fc['crs'],features=features)
    archive=gzip.compress(json.dumps(data,separators=(',',':'),ensure_ascii=False).encode(),mtime=0,compresslevel=5)
    info=dict(source=catalog,producer='Métropole de Lyon' if url==WFS else 'IGN',licence=fiche['license'],layer=layer,
            date=datetime.datetime.now(datetime.timezone.utc).isoformat(),updated=fiche.get('last_update'),
            network_uncompressed=sum(p['bytes'] for p in pages),bytes=len(archive),
            sha256=hashlib.sha256(archive).hexdigest(),features=len(features),pages=pages,catalogue=origin)
    write(path,archive)
    save(meta,info)
    return info

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fetch',action='store_true')
    args=p.parse_args()
    for name in LAYERS:print(fetch(name,args.fetch),flush=True)
