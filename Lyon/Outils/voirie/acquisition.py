"""Reproducible, bounded WFS 2.0 downloads. Default offline validation."""
import argparse,datetime,hashlib,json,time,re
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'Donnees/voirie'
CACHE=ROOT/'Cache/voirie'
WFS='https://data.grandlyon.com/geoserver/metropole-de-lyon/ows'
BBOX=[842200,6518500,843800,6519700]
PREFIX={'pvo_patrimoine_voirie':['pvochausseetrottoir','pvoamenagementcyclable','couloirdebus'],
        'adr_voie_lieu':['adraxevoie'],
        'pub_pcrs':['limitevoiriepcrs','railpcrs','facadepcrs','affleurantenveloppepcrs'],
        'fpc_fond_plan_communaut':['fpcbordchaussee','fpcilotdirection','fpclignerupture','fpcpointcotesol','fpcpont','fpcilot','fpcplandeau']}
LAYERS={suffix:prefix+'.'+suffix for prefix,names in PREFIX.items() for suffix in names}
PAGE=16000

def save(path,data):
    temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_bytes(data);temp.replace(path)

def fetch(layer,bbox=BBOX,folder=DATA,online=False,refresh=False):
    key=LAYERS[layer]
    dst=folder/f'{layer}.geojson'
    meta=folder/f'{layer}.meta.json'
    if dst.exists() and meta.exists() and not refresh:
        info=json.loads(meta.read_bytes())
        assert info['bbox']==bbox and info['id']==key
        if hashlib.sha256(dst.read_bytes()).hexdigest()!=info['sha256']:
            raise RuntimeError(f'Corrupt download: {dst}')
        return info
    if not online: raise FileNotFoundError(f'No verifiable cache in {dst} (use --fetch)')
    folder.mkdir(exist_ok=True,parents=True)
    records=[]; pages=[]; ids=set(); n=None
    for i in range(32):
        p={'service':'WFS','version':'2.0.0','request':'GetFeature','typeNames':'metropole-de-lyon:'+key,'srsName':'EPSG:2154','outputFormat':'application/json','bbox':','.join(map(str,bbox))+',EPSG:2154','count':PAGE,'sortBy':'gid','startIndex':len(records)}
        if layer=='affleurantenveloppepcrs':
            # Conserver uniquement les enveloppes visibles des avaloirs et tampons d'assainissement.
            p.pop('bbox')
            p['CQL_FILTER']="BBOX(geom,"+','.join(map(str,bbox))+",'EPSG:2154') AND idnatureaffleurant IN ('01','03') AND idnaturereseau IN ('ASSAEP','ASSA')"
        for retry in range(4):
            time.sleep(.5)
            try:
                r=requests.get(WFS,p,timeout=(10,90))
                if r.status_code==429:
                    raise RuntimeError('Rate limited. Resume later.')
                if r.status_code in {500,502,503,504}:
                    raise requests.Timeout(f'Temporary error {r.status_code}')
                r.raise_for_status()
                break
            except (requests.Timeout,requests.ConnectionError):
                if retry==3: raise
                time.sleep(3**(retry+1))
        if not r.content.startswith(b'{'):raise RuntimeError(r.text[:600])
        data=r.json()
        n=int(data['numberMatched']) if n is None else n
        if int(data['numberMatched'])!=n or int(data['numberReturned'])!=len(data['features']) or not data['crs']['properties']['name'].endswith('EPSG::2154'):
            raise RuntimeError(f'Inconsistent count or CRS {r.url}')
        records.extend(data['features'])
        ids.update(f['id'] for f in data['features'])
        if len(ids)!=len(records): raise RuntimeError(f'Duplicate ids {layer}')
        pages.append(dict(url=r.url,sha256=hashlib.sha256(r.content).hexdigest(),returned=int(data['numberReturned']),server_date=r.headers.get('date')))
        if len(records)==n: break
    if len(records)!=n:raise RuntimeError(f'Partial {layer}')
    data.update(features=records,numberReturned=n)
    for k in ['links','next','previous']:data.pop(k,None)
    raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    info=dict(id=key,bbox=bbox,crs='EPSG:2154',producer='Métropole de Lyon',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),features=n,sha256=hashlib.sha256(raw).hexdigest(),pages=pages)
    save(dst,raw)
    save(meta,json.dumps(info,ensure_ascii=False,indent=2).encode())
    return info

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fetch',action='store_true');p.add_argument('--refresh',action='store_true')
    p.add_argument('--bbox',nargs=4,type=int,default=BBOX);p.add_argument('--folder',type=Path,default=DATA)
    p.add_argument('layers',nargs='*')
    a=p.parse_args()
    failures=[]
    for layer in a.layers or LAYERS:
        try:
            info=fetch(layer,a.bbox,a.folder,a.fetch,a.refresh);print(info['id'],info['features'],info['sha256'][:12],flush=True)
        except Exception as e:
            print(layer,e,flush=True);failures.append(layer)
    if failures: raise SystemExit('Missing: '+', '.join(failures))


