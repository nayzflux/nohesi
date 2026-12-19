"""Acquisition volontaire et locale des sources géoréférencées du mobilier."""
import argparse, csv, gzip, hashlib, json, os, re, time
from datetime import datetime, timezone
from pathlib import Path
import requests
from pyproj import Transformer
R=Path(__file__).resolve().parents[2]
D=R/'Donnees'/'mobilier'
C=R/'Cache'/'mobilier'
T=R/'Outils'/'mobilier'
S=R/'Cache'/'releves'
EPSG=2154
EXTENT=842350,6518650,843650,6519550
WFS='https://data.grandlyon.com/geoserver/metropole-de-lyon/ows'
CATALOG='https://www.data.gouv.fr/api/1/datasets/'
LAYERS={
'point': ('pub_pcrs.affleurantpointpcrs','pcrs-de-la-metropole-de-lyon-affleurant-point'),
'mobilier':('pvo_patrimoine_voirie.pvomobilierurbain','mobilier-urbain-de-la-metropole-de-lyon'),
'habillage':('pub_pcrs.habillagepointpcrs','pcrs-de-la-metropole-de-lyon-habillage-point'),
'arceaux':('pvo_patrimoine_voirie.pvostationnementvelo','parcs-de-stationnement-velos-de-la-metropole-de-lyon'),
'fontaines':('eau.bornefontaine','fontaines-deau-potable-de-la-metropole-de-lyon'),
}
def now():
    return datetime.now(timezone.utc).isoformat()
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def save(f,b):
    if f.is_file() and f.stat().st_size==len(b) and f.read_bytes()==b:return
    f.parent.mkdir(parents=True,exist_ok=True)
    t=f.with_suffix(f.suffix+'.%d.tmp'%os.getpid())
    t.write_bytes(b);t.replace(f)
def dump(f,obj):
    data=json.dumps(obj,ensure_ascii=False,indent=2).encode('utf-8')
    save(f,data)
def fetch(session,uri,params):
    for i in range(3):
        time.sleep(0.75*(2**i))
        res=session.get(uri,params=params,timeout=(8,90))
        if res.status_code>=500:continue
        res.raise_for_status()
        return res
    res.raise_for_status()
def read(name,online=False):
    layer,slug=LAYERS[name]
    fname=D/(name+'.geojson.gz')
    meta=D/(name+'.meta.json')
    if fname.exists():
        m=json.loads(meta.read_bytes())
        assert tuple(m["extent"])==EXTENT
        raw=gzip.decompress(fname.read_bytes())
        assert sha(raw)==m["sha256"]
        return json.loads(raw)["features"]
    if not online:raise FileNotFoundError(fname)
    with requests.Session() as session:
        session.headers.update({'User-Agent':'AtelierLyon-Mobilier/1.0'})
        metadata=dict(source='Métropole de Lyon',layer=layer,extent=EXTENT,crs=EPSG,acquired=now(),pages=[])
        try:
            meta_response=fetch(session,CATALOG+slug+'/',{})
            data=meta_response.json()
            metadata.update(license=data['license'],title=data['title'],source_url=data['page'],last_update=data.get('last_update'))
            save(D/(name+'.source.json'),meta_response.content)
            if data['license'] not in ['lov2','lov2-fr','lov2-en','lov2.0']:print('Licence à vérifier',data['license'])
        except requests.HTTPError as ex:print('Vérifier fiche',name,ex)
        records=[];seen=set()
        page_size=8000
        total=None
        while total is None or len(records)<total:
            params=dict(service='WFS',version='2.0.0',request='GetFeature',typeNames='metropole-de-lyon:'+layer,
                        bbox=','.join(str(q)for q in EXTENT)+',EPSG:2154',outputFormat='application/json',srsName='EPSG:2154',
                        count=page_size,startIndex=len(records),sortBy='gid')
            res=fetch(session,WFS,params)
            try:p=res.json()
            except ValueError:raise ValueError(res.text[:350])
            if total is None:total=int(p['numberMatched'])
            items=p['features']
            if int(p['numberMatched'])!=total or len(items)!=min(page_size,total-len(records)) or p['numberReturned']!=len(items):
                raise ValueError('Pagination incohérente')
            if items and not p['crs']['properties']['name'].endswith('EPSG::2154'):raise ValueError('Mauvais SCR')
            for item in items:
                if item['id'] in seen: raise ValueError('Doublon WFS')
                seen.add(item['id'])
            metadata['pages'].append(dict(url=res.url,time=p['timeStamp'],sha256=sha(res.content)))
            records.extend(items)
        raw=json.dumps(dict(type='FeatureCollection',crs=p['crs'],features=records),ensure_ascii=False,separators=(',',':')).encode('utf-8')
        metadata.update(count=total,sha256=sha(raw))
        save(fname,gzip.compress(raw,compresslevel=5,mtime=0))
        dump(meta,metadata)
        return records
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--fetch',action='store_true')
    ap.add_argument('--layers',nargs='*',choices=LAYERS,default=list(LAYERS))
    args=ap.parse_args()
    for name in args.layers:
        try:
            rows=read(name,args.fetch)
            print(name,len(rows),(rows[0] if rows else '-').__str__()[:750],flush=True)
        except Exception as e:print('ERREUR',name,repr(e),flush=True)
