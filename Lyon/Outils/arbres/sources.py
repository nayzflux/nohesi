"""Fetch only the municipal tree inventories for a bounded Lambert 93 footprint.

Geometry is backed by the local LAZ survey from Outils/releves. No remote
request is made unless --fetch, --refresh or --comparer is explicitly specified.
"""
from pathlib import Path
import argparse, datetime as dt, json, hashlib, time

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'Donnees'/'arbres'
CACHE=ROOT/'Cache'/'arbres'
BBOX=(842350,6518650,843650,6519550)
BUFFER=16
URL='https://data.grandlyon.com/geoserver/metropole-de-lyon/ows'
TYPES={
    'alignements':('abr_arbres_alignement.abrarbre','arbres-dalignement-de-la-metropole-de-lyon'),
    'pcrs':('pub_pcrs.arbrepcrs','pcrs-de-la-metropole-de-lyon-arbre')
}
def save_json(path, data, indent=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    raw=json.dumps(data,ensure_ascii=False,indent=indent,allow_nan=False).encode('utf-8')
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_bytes(raw)
    tmp.replace(path)

def load(path):
    return json.loads(path.read_bytes())

def changes(previous,current,key):
    """Report semantic edits by business identifier, ignoring service timestamp and GID churn."""
    def keyed(fc):
        rows={f['properties'][key]:f for f in fc['features']}
        if None in rows or len(rows)!=len(fc['features']): raise ValueError(f'Identifiants {key} non uniques')
        return rows
    a=keyed(previous);b=keyed(current)
    report=dict(ajouts=sorted(b.keys()-a.keys()),retraits=sorted(a.keys()-b.keys()),modifications=[])
    for fid in sorted(a.keys()&b.keys()):
        u=a[fid];v=b[fid]
        up=u['properties'];vp=v['properties']
        edits={k:[up.get(k),vp.get(k)] for k in sorted((up.keys()|vp.keys())-{'gid'}) if up.get(k)!=vp.get(k)}
        if u['geometry']!=v['geometry']:
            edits['geometry']=[u['geometry'],v['geometry']]
        if edits:report['modifications'].append({key:fid,'champs':edits})
    return report

def fetch(online=False,refresh=False,compare=False):
    import requests
    bbox=[x+(-1 if i<2 else 1)*BUFFER for i,x in enumerate(BBOX)]
    sources={}; pending={}; differences={}
    source_file=DATA/'sources.json'
    baseline=load(source_file) if source_file.exists() else {}
    if compare and not baseline:
        raise SystemExit('Collecte initiale requise avant la comparaison.')
    for title,(name,slug) in TYPES.items():
        dest=DATA/(title+'.geojson')
        source='https://www.data.gouv.fr/datasets/'+slug
        params=dict(service='WFS',version='2.0.0',request='GetFeature',
            typeNames='metropole-de-lyon:'+name,outputFormat='application/json',srsName='EPSG:2154',
            bbox=','.join(map(str,bbox))+',EPSG:2154',sortBy='gid',count=20000)
        url=requests.Request('GET',URL,params=params).prepare().url
        do_fetch=refresh or compare or not dest.exists()
        if do_fetch:
            if not (online or refresh or compare): raise SystemExit('Missing '+str(dest)+' ; run sources.py --fetch')
            r=requests.get(url,timeout=(10,90))
            r.raise_for_status()
            raw=r.content
            time.sleep(.6)
        else:
            raw=dest.read_bytes()
        data=json.loads(raw)
        assert data['type']=='FeatureCollection' and data['crs']['properties']['name'].endswith(':2154')
        features=data['features']
        ids={x['id'] for x in features}
        assert len(ids)==len(features)==data['numberReturned']==int(data['numberMatched'])>0
        assert all(x['geometry']['type'] in ('Point','MultiPoint') and x['id'].startswith(name+'.') for x in features)
        if do_fetch: pending[dest]=raw
        sources[title]=dict(producteur='Métropole de Lyon',fiche=source,licence='Licence Ouverte 2.0',
            service=url,coordonnees='EPSG:2154',emprise=bbox,heure_WFS=data.get('timeStamp'),
            nombre=len(features),octets=len(raw),sha256=hashlib.sha256(raw).hexdigest())
        if compare:
            expected=baseline[title]
            original=dest.read_bytes()
            if hashlib.sha256(original).hexdigest()!=expected['sha256'] or expected['emprise']!=bbox:
                raise ValueError(f'Baseline changed for {title}')
            key='identifiant' if title=='alignements' else 'idobjetvecteur'
            delta=changes(json.loads(original),data,key)
            n=sum(len(v) for v in delta.values())
            differences[title]=dict(base=expected['heure_WFS'],courant=sources[title]['heure_WFS'],
                                    nombre_changements=n,**delta)
            print(title,n,'changements')
        if not do_fetch and baseline:
            expected=baseline[title]
            if expected['sha256']!=sources[title]['sha256'] or expected['emprise']!=bbox:
                raise ValueError(f'Source changed for {title}; verify content before refreshing')
        print(title,len(features),sources[title]['heure_WFS'])
    if compare:
        save_json(CACHE/'evolution.json',differences,2)
        return
    # Stage only after both responses are complete and validated.
    for dest,raw in pending.items():
        dest.parent.mkdir(parents=True,exist_ok=True)
        tmp=dest.with_suffix('.tmp')
        tmp.write_bytes(raw);tmp.replace(dest)
    if pending or not baseline: save_json(source_file,sources,2)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group()
    g.add_argument('--fetch',action='store_true')
    g.add_argument('--refresh',action='store_true')
    g.add_argument('--comparer',action='store_true',help='Interroger le WFS et décrire les changements sans modifier les sources')
    args=p.parse_args()
    fetch(args.fetch,args.refresh,args.comparer)

