"""Téléchargement séquentiel des seuls bâtiments publics de la Métropole de Lyon."""
from pathlib import Path
import argparse, datetime as dt, hashlib, json, os, re, struct, time, zlib
import requests

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'Donnees' / 'bati'
CACHE = ROOT / 'Cache' / 'bati'
OTHER = ROOT / 'Donnees' / 'facades'
SOURCE = 'https://data.grandlyon.com/portail/fr/jeux-de-donnees/maquettes-3d-texturees-2018-communes-metropole-lyon'
INDEX = 'https://data.grandlyon.com/geoserver/metropole-de-lyon/ows'
PARAM = dict(service='WFS',version='2.0.0',request='GetFeature',typeNames='metropole-de-lyon:ima_gestion_images.imaliencitygml2018',outputFormat='application/json',srsName='EPSG:2154')
PREFIX = 'https://download.data.grandlyon.com/files/grandlyon/imagerie/2018/maquette/'
PRIORITY = ['69382','69383','69387','69381','69385','69386','69384','69388','69389','69266','69034','69029','69259','69244','69081','69256','69142','69149','69202','69290','69275']

def atomic_bytes(path,data):
    temp=path.with_suffix(path.suffix+'.part')
    temp.write_bytes(data)
    temp.replace(path)

def atomic_json(path, data):
    atomic_bytes(path, json.dumps(data,ensure_ascii=False,indent=2).encode('utf-8'))

def record(path, url, **extra):
    with path.open('rb') as f:
        sha=hashlib.file_digest(f,'sha256').hexdigest()
    atomic_json(path.with_suffix(path.suffix+'.source.json'),dict(
        url=url, credit='Métropole de Lyon, 2018',license='etalab-2.0',source=SOURCE,
        retrieved=dt.datetime.fromtimestamp(path.stat().st_mtime,dt.timezone.utc).isoformat(),
        sha256=sha, size=path.stat().st_size,**extra))

def catalog(fetch=False):
    path=DATA/'index.json'
    if fetch:
        DATA.mkdir(exist_ok=True,parents=True)
        if not path.exists():
            r=requests.get(INDEX,params=PARAM,timeout=60)
            r.raise_for_status()
            if len(r.json()['features'])!=67: raise ValueError('Le catalogue des 67 secteurs 2018 a changé')
            atomic_bytes(path,r.content)
        if not (DATA/'index.json.source.json').exists():
            record(path,requests.Request('GET',INDEX,params=PARAM).prepare().url)
    cat={f['properties']['uid']:f['properties'] for f in json.loads(path.read_bytes())['features']}
    if len(cat)!=67: raise ValueError('Catalogue incomplet')
    for uid,q in cat.items():
        url=q['lien_citygml']
        if not url.startswith(PREFIX) or not re.fullmatch('[A-Z0-9_]+_2018[.]zip',url[len(PREFIX):]):
            raise ValueError(f'URL inattendue {url}')
        q['file']=Path(url).stem.removesuffix('_2018')+'_BATI_2018.gml'
        q['uid']=uid
    return {k:cat[k] for k in PRIORITY+sorted(set(cat)-set(PRIORITY))}

def locate(q):
    for folder in (DATA,OTHER):
        p=folder/q['file']
        meta=p.with_suffix('.gml.source.json')
        if p.exists() and meta.exists():
            d=json.loads(meta.read_bytes())
            if d['size']==p.stat().st_size and d['url']==q['lien_citygml']: return p

def extract(q, remaining):
    path=DATA/q['file']
    url=q['lien_citygml']
    # Le serveur n'accepte pas les plages d'octets. L'entrée BATI est en tête.
    with requests.get(url,timeout=(20,125),stream=True,headers={'Accept-Encoding':'identity','User-Agent':'LyonCityModel/1.0 (public CityGML geometry only)'}) as r:
        r.raise_for_status()
        f=r.raw
        sig,vs,flags,method,tm,day,crc,size,uncomp,n,e=struct.unpack('<4s5H3I2H',f.read(30))
        filename=f.read(n).decode('utf-8')
        f.read(e)
        if sig!=b'PK\x03\x04' or flags&8 or method!=0 or size!=uncomp or size>950000000 or Path(filename).name!=q['file']:
            raise ValueError((sig,filename,flags,method,size))
        if size+65536>remaining: raise OverflowError(f'Budget épuisé, {size} octets supplémentaires nécessaires')
        tmp=path.with_suffix('.gml.part')
        have=0
        check=0
        with tmp.open('wb') as out:
            while have<size:
                chunk=f.read(min(1<<20,size-have))
                if not chunk: raise IOError(f'Entrée ZIP tronquée à {have} / {size}')
                check=zlib.crc32(chunk,check)
                out.write(chunk)
                have+=len(chunk)
        if check!=crc:raise IOError('CRC ZIP incorrect')
        nxt=f.read(30)
        following=''
        if nxt.startswith(b'PK\x03\x04') and len(nxt)==30:
            following=f.read(struct.unpack_from('<H',nxt,26)[0]).decode('utf-8')
        tmp.replace(path)
    record(path,url,member=filename,crc32=hex(crc),following=following)
    return path

def acquire(ids=(),budget=14000000000):
    cat=catalog(True)
    ids=ids or list(cat)
    logfile=DATA/'transferts.jsonl'
    used=sum(json.loads(s)['bytes'] for s in logfile.read_bytes().splitlines()) if logfile.exists() else 0
    for uid in ids:
        q=cat[uid]
        path=locate(q)
        if path:
            print(uid,'local',path.name,path.stat().st_size,flush=True)
            continue
        for retry in range(3):
            start=time.monotonic()
            try:
                if uid=='69142':
                    # Le TIN précède le bâtiment à La Mulatière. Passer par le répertoire ZIP.
                    from archives import inventory, fetch_members
                    db=inventory(uid,True)
                    choices=[f for f in db['files'] if f['name'].endswith('/'+q['file'])]
                    if len(choices)!=1:raise ValueError('Entrée BATI introuvable')
                    fetch_members(uid,db,choices)
                    path=locate(q)
                    if not path:raise IOError('Échec de la lecture partielle BATI')
                else:
                    path=extract(q,budget-used)
                break
            except (OSError,requests.RequestException,struct.error,ValueError) as e:
                print(uid,'Erreur',repr(e),flush=True)
                if isinstance(e,ValueError): break
                time.sleep(8*(retry+1))
            finally:
                part=DATA/Path(q['file']).with_suffix('.gml.part')
                size=path.stat().st_size if path else part.stat().st_size if part.exists() else 0
                used+=size+65536
                with logfile.open('a',encoding='utf8') as f:
                    f.write(json.dumps(dict(uid=uid,bytes=size+65536,completed=bool(path),date=dt.datetime.now(dt.timezone.utc).isoformat()))+'\n')
        if path:
            print(uid,path.name,path.stat().st_size,round(time.monotonic()-start,1),'s, total',round(used/1e9,3),'Go',flush=True)
        time.sleep(1.0)
    missing=[uid for uid in ids if not locate(cat[uid])]
    if missing: raise SystemExit('Manquants '+str(missing))

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--fetch',action='store_true',help='Accéder au catalogue et aux archives distantes')
    a.add_argument('ids',nargs='*',help='Codes INSEE, par défaut les 67 secteurs')
    options=a.parse_args()
    if options.fetch:
        acquire(options.ids)
    else:
        for uid,q in catalog().items():
            print(uid,locate(q) or 'Absent')

