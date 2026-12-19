"""Acquisition volontaire de géométrie CityGML et métadonnées Panoramax IGN, sans aspiration de photos.
Les archives non compressées sont arrêtées à la fin de la première entrée BATI.
"""
from pathlib import Path
import argparse, datetime, json, hashlib, struct, requests, time, zlib, os, re

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'Donnees' / 'facades'
CACHE = ROOT / 'Cache' / 'facades'
BOUNDS = (842350,6518650,843650,6519550)
PANORAMAX = 'https://panoramax.ign.fr/api/'
CATALOG = 'https://data.grandlyon.com/geoserver/metropole-de-lyon/ows'
LICENSE = 'https://www.data.gouv.fr/datasets/maquettes-3d-texturees-2018-des-communes-de-la-metropole-de-lyon'
def record(path, url, credit, license_url=LICENSE, **kwargs):
    path.with_suffix(path.suffix+'.source.json').write_text(json.dumps(dict(
        url=url, credit=credit, license='etalab-2.0', license_url=license_url,
        retrieved=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        sha256=hashlib.file_digest(path.open('rb'),'sha256').hexdigest(),
        size=path.stat().st_size,**kwargs),ensure_ascii=False,indent=2),encoding='utf-8')

def get_json(path, url, fetch, params=None, credit='Métropole de Lyon, 2018',lic=LICENSE):
    if path.exists() and path.with_suffix(path.suffix+'.source.json').exists():
        return json.loads(path.read_bytes())
    if not fetch:
        raise FileNotFoundError(path)
    response=requests.get(url,params=params,timeout=(12,90))
    response.raise_for_status()
    obj=response.json()
    path.parent.mkdir(parents=True,exist_ok=True)
    file=path.with_suffix('.partial')
    file.write_bytes(response.content)
    file.replace(path)
    record(path,response.url,credit,lic)
    return obj

def obtain_buildings(id_, url, fetch):
    name=f'LYON_{id_}EME_BATI_2018.gml'
    if not re.fullmatch(r'https://download\.data\.grandlyon\.com/files/grandlyon/imagerie/2018/maquette/LYON_\dEME_2018\.zip',url):
        raise ValueError(url)
    output=DATA/name
    if output.exists() and output.with_suffix('.gml.source.json').exists():
        return output
    if not fetch:
        raise FileNotFoundError(output)
    print('Archive',url,flush=True)
    with requests.get(url,stream=True,timeout=(12,130)) as res:
        res.raise_for_status()
        f=res.raw
        hdr=f.read(30)
        sig,version,flags,method,tm,dt,crc,size,uncomp,n,e=struct.unpack('<4s5H3I2H',hdr)
        entry=f.read(n).decode('ascii')
        f.read(e)
        if sig!=b'PK\x03\x04' or flags&8 or method!=0 or size!=uncomp or size>450*1024**2 or entry.split('/')[-1]!=name:
            raise ValueError((sig,entry,flags,method,size))
        part=output.with_suffix('.gml.partial')
        have=0; check=0
        with part.open('wb') as out:
            while have<size:
                chunk=f.read(min(1<<20,size-have))
                if not chunk: raise IOError('Truncated ZIP')
                check=zlib.crc32(chunk,check);have+=len(chunk)
                out.write(chunk)
        if check!=crc:raise IOError('Wrong ZIP CRC')
        part.replace(output)
    record(output,url,'Métropole de Lyon, 2018',member=entry)
    print(output.name,output.stat().st_size,flush=True)
    return output

def city(fetch=False,ids=(2,3,7)):
    DATA.mkdir(parents=True,exist_ok=True)
    if fetch:
        for slug in ('maquettes-3d-texturees-2018-des-communes-de-la-metropole-de-lyon',
                     'pcrs-de-la-metropole-de-lyon-facade'):
            d=get_json(DATA/(slug+'.json'),'https://www.data.gouv.fr/api/1/datasets/'+slug+'/',True,
                       credit='Métropole de Lyon',lic='https://www.data.gouv.fr/datasets/'+slug)
            if d.get('license')!='lov2':raise ValueError(('Licence du jeu à vérifier',slug))
    db=get_json(DATA/'index.json',CATALOG,fetch,dict(service='WFS',version='2.0.0',request='GetFeature',
        typeNames='metropole-de-lyon:ima_gestion_images.imaliencitygml2018',outputFormat='application/json',srsName='EPSG:2154',
        bbox=','.join(map(str,BOUNDS))+',EPSG:2154'))
    byid={int(f['properties']['uid'][-1]):f['properties'] for f in db['features'] if f['properties']['uid'].startswith('6938')}
    for code in ids:
        obtain_buildings(code,byid[code]['lien_citygml'],fetch)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--fetch',action='store_true',help='Autoriser les requêtes vers Grand Lyon')
    a.add_argument('--arrondissements',type=int,nargs='+',default=[2,3,7])
    options=a.parse_args()
    city(options.fetch,options.arrondissements)
