"""Accès partiel aux volumes remarquables du CityGML de Lyon 3 et aux dalles laser utiles."""
from pathlib import Path
import argparse, datetime as dt, hashlib, json, os, re, struct, time, zlib
import requests

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'Donnees'/'tours'
CACHE=ROOT/'Cache'/'tours'
METRO=ROOT/'Cache'/'bati'
GML=DATA/'citygml'
CITY='https://www.data.gouv.fr/datasets/maquettes-3d-texturees-2018-des-communes-de-la-metropole-de-lyon'
LIDAR='https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon'
BASE='https://data.grandlyon.com/files/grandlyon/imagerie/'
PREFIX='LYON_3EME_2018/LYON_3EME_BATI_REMARQUABLE/'
TARGETS={'crayon':'62_TOUR_CRAYON','incity':'123_TOUR_INCITY_GML','oxygene':'64_TOUR_OXYGENE'}
SESSION=requests.Session()
SESSION.headers.update({'Accept-Encoding':'identity','User-Agent':'LyonCityModel/1.0 (landmark geometry)'})
BUDGET=3_850_000_000

def write(path,d):
    tmp=path.with_suffix(path.suffix+'.part')
    tmp.write_bytes(json.dumps(d,ensure_ascii=False,indent=2).encode('utf-8'))
    tmp.replace(path)

def log(url,size):
    journal=DATA/'volumes.jsonl'
    used=sum(json.loads(s)['bytes'] for s in journal.read_bytes().splitlines()) if journal.exists() else 0
    if used+size>BUDGET:raise OverflowError('Limite tours atteinte')
    with journal.open('a',encoding='utf-8') as f:f.write(json.dumps(dict(url=url,bytes=size))+'\n')

def download(url,size,etag,byte_range=None):
    if not url.startswith(BASE):raise ValueError(url)
    headers={'If-Match':etag}
    if byte_range:headers['Range']='bytes='+byte_range
    for attempt in range(3):
        time.sleep(.65)
        try:
            with SESSION.get(url,stream=True,timeout=(15,120),headers=headers) as r:
                if r.status_code==429:raise RuntimeError('Quota Grand Lyon, reprendre plus tard')
                r.raise_for_status()
                if r.status_code!=(206 if byte_range else 200) or r.headers.get('ETag')!=etag:raise ValueError('Objet différent')
                if byte_range and not r.headers.get('Content-Range','').startswith('bytes '+byte_range+'/'):raise ValueError('Plage inattendue')
                if int(r.headers.get('Content-Length',0))!=size:raise ValueError('Taille inattendue')
                log(url,size)
                data=r.content
                if len(data)!=size:raise IOError('Lecture incomplète')
                return data
        except (requests.RequestException, OSError):
            if attempt==2:raise
            time.sleep(3*(attempt+1))

def store(path,data,url,source,**extra):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.part')
    tmp.write_bytes(data)
    tmp.replace(path)
    write(path.with_suffix(path.suffix+'.source.json'),
        dict(source=source,url=url,credit='Métropole de Lyon',license='etalab-2.0',
             retrieved=dt.datetime.now(dt.timezone.utc).isoformat(),sha256=hashlib.sha256(data).hexdigest(),
             size=len(data),**extra))

def city(fetch):
    index=ROOT/'Donnees'/'bati'/'inventaires'/'69383.json'
    if not index.exists():raise FileNotFoundError('Exécuter Outils/bati/archives.py --fetch --catalogue 69383')
    db=json.loads(index.read_bytes())
    for item in db['files']:
        name=item['name']
        if not name.startswith(PREFIX):continue
        rel=name[len(PREFIX):]
        if not any(rel==base+'.gml' or rel.startswith(base+'_Appearance/') for base in TARGETS.values()):continue
        if not re.fullmatch(r'[A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)?\.(?:jpg|gml)',rel):raise ValueError(name)
        path=GML/rel
        if not path.exists():
            if not fetch:raise FileNotFoundError(path)
            a=item['offset'];b=min(db['size'],a+item['packed']+1024)
            buf=download(db['url'],b-a,db['etr'],f'{a}-{b-1}')
            sig,v,flags,method,tm,day,crc,size,uncomp,n,e=struct.unpack_from('<4s5H3I2H',buf)
            if sig!=b'PK\x03\x04' or method!=0 or flags&1 or item['size']!=item['packed']:raise ValueError(name)
            if buf[30:30+n].decode('utf-8')!=name:raise ValueError(name)
            data=buf[30+n+e:30+n+e+item['size']]
            if len(data)!=item['size'] or zlib.crc32(data)!=item['crc']:raise ValueError('CRC ZIP '+name)
            store(path,data,db['url'],CITY,member=name,crc32=hex(item['crc']),etag=db['etr'],year=2018)
        print(rel,path.stat().st_size,flush=True)

def lidar(ids,fetch):
    for name in ids:
        if not re.fullmatch(r'184[0-9][05]_517[0-9][05]',name):raise ValueError(name)
        path=DATA/(name+'.laz')
        other=[ROOT/'Donnees'/c/(name+'.laz') for c in ('bati','releves','eaux/lidar')]
        path=next((x for x in other if x.exists()),path)
        if not path.exists():
            if not fetch:raise FileNotFoundError(path)
            url=BASE+'mnt2023/lidar/laz/'+name+'.laz'
            r=SESSION.head(url,timeout=30)
            r.raise_for_status()
            size=int(r.headers.get('Content-Length',0));etag=r.headers['ETag']
            if not 0<size<300_000_000:raise ValueError(size)
            buf=download(url,size,etag)
            if buf[:4]!=b'LASF':raise ValueError('Format laser inattendu')
            store(path,buf,url,LIDAR,etag=etag,year=2023)
        print(path.name,path.stat().st_size,flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--fetch',action='store_true')
    a.add_argument('--lidar',nargs='*')
    args=a.parse_args()
    DATA.mkdir(exist_ok=True,parents=True)
    CACHE.mkdir(exist_ok=True,parents=True)
    city(args.fetch)
    if args.lidar:lidar(args.lidar,args.fetch)

