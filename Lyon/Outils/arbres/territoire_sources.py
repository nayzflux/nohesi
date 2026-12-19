"""Download a bounded, paginated WFS snapshot of Greater Lyon. Read cached pages by default."""
import argparse,gzip,hashlib,json,time
from pathlib import Path
import requests
from sources import URL,DATA,save_json,load
OUT=DATA/'metropole'
LIMIT=1_250_000_000  # compressed traffic if server supports it, reserve retries
LAYERS={
    'alignements':('abr_arbres_alignement.abrarbre',
       'gid,identifiant,genre,essence,architecture,anneeplantation,nomvoie,datereleve,circonference_cm,hauteurtotale_m,hauteurfut_m,diametrecouronne_m,codeinsee,the_geom',20000),
    'pcrs':('pub_pcrs.arbrepcrs','gid,idobjetvecteur,idprecisionplanimetrique,dateleve,geom',20000),
    'canoparcs':('evg_esp_veg.evgparcindiccanope_latest',None,2000),
    'parcs':('com_donnees_communales.comparcjardin_1_0_0',None,1000),
    'murs':('pub_pcrs.murpcrs','gid,geom',20000),
}
def filepath(layer,i):return OUT/layer/(f'{i:07d}.geojson.gz')
def read(path):
    with gzip.open(path,'rb') as f: return json.load(f)
def features(layer):
    pages=load(OUT/(layer+'.json'))['pages']
    for p in pages:
        yield from (f for f in read(filepath(layer,p['offset']))['features'] if f.get('geometry'))
def acquire(online=False):
    OUT.mkdir(exist_ok=True,parents=True)
    s=requests.Session()
    s.headers['Accept-Encoding']='gzip'
    traffic=0
    for layer,(name,fields,count) in LAYERS.items():
        dest=OUT/(layer+'.json')
        prev=load(dest) if dest.exists() else None
        info=dict(name=name,producer='Métropole de Lyon',crs='EPSG:2154',pages=[])
        i=0;n=None;last=None
        while n is None or i<n:
            path=filepath(layer,i)
            meta=path.with_suffix('.json')
            args=dict(service='WFS',version='2.0.0',request='GetFeature',typeNames='metropole-de-lyon:'+name,
                outputFormat='application/json',srsName='EPSG:2154',sortBy='gid',startIndex=i,count=count)
            if fields:args['propertyName']=fields
            fresh=not (path.exists() and meta.exists())
            if fresh:
                if not online: raise SystemExit('Missing page, run with --fetch')
                path.parent.mkdir(exist_ok=True,parents=True)
                for attempt in range(3):
                    try:
                        with s.get(URL,params=args,stream=True,timeout=(12,120)) as r:
                            r.raise_for_status()
                            chunks=[]
                            received=0
                            while block:=r.raw.read(262144,decode_content=False):
                                chunks.append(block)
                                received+=len(block);traffic+=len(block)
                                if traffic>LIMIT:raise SystemExit('Download budget exhausted')
                            raw=b''.join(chunks)
                            if r.headers.get('Content-Encoding','')=='gzip':raw=gzip.decompress(raw)
                            content=json.loads(raw)
                            row=dict(offset=i,url=r.url,wire=received,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
                                     timestamp=content.get('timeStamp'),number=content.get('numberReturned'))
                            break
                    except (requests.RequestException,ValueError) as err:
                        if attempt==2:raise
                        time.sleep(2**(attempt+1))
                time.sleep(.65)
            else:
                row=load(meta)
                with gzip.open(path,'rb') as p:raw=p.read()
                assert hashlib.sha256(raw).hexdigest()==row['sha256']
                content=json.loads(raw)
            if n is None:n=int(content['numberMatched'])
            assert n==int(content['numberMatched']) and n>0
            assert content['crs']['properties']['name'].endswith(':2154')
            objects=content['features']
            assert len(objects)==int(content['numberReturned'])>0
            ids=[f['properties']['gid'] for f in objects]
            assert all(y>x for x,y in zip(ids,ids[1:]))
            if last is not None:assert ids[0]>last
            row['null_geometry']=sum(int(not f.get('geometry')) for f in objects)
            if row['wire']==0:row['wire']=row['bytes']
            last=ids[-1]
            if fresh:
                tmp=path.with_suffix('.part')
                tmp.write_bytes(gzip.compress(raw,compresslevel=2,mtime=0))
                tmp.replace(path)
                save_json(meta,row,2)
            info['pages'].append(row)
            i+=len(objects)
            print(layer,i,'/',n,'download',round(traffic/1e6,2),'MB',flush=True)
            del content,objects,raw
        assert i==n
        info['count']=n
        info['transferred_bytes']=sum(p['wire'] for p in info['pages'])
        if prev is not None:assert info==prev
        else:save_json(dest,info,2)
    print('Network this invocation',traffic)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    acquire(parser.parse_args().fetch)

