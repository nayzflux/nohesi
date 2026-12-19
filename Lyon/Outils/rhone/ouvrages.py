"""Petit complément WFS borné du Rhône, cache local et preuve d'origine."""
import argparse,requests,hashlib,datetime,time
from nuage import *
def fetch(layers):
    (ROOT/'Donnees/rhone').mkdir(parents=True,exist_ok=True)
    for name in layers:
        p=ROOT/f'Donnees/rhone/{name}.geojson'
        if p.exists():continue
        layer=('pub_pcrs.' if name.endswith('pcrs') else 'fpc_fond_plan_communaut.')+name
        bbox='842000,6517800,843350,6520300' if name=='fpcpont' else '842480,6518625,843180,6519530'
        r=requests.get('https://data.grandlyon.com/geoserver/metropole-de-lyon/ows',
                params={'service':'WFS','version':'2.0.0','request':'GetFeature','typeNames':'metropole-de-lyon:'+layer,'srsName':'EPSG:2154','outputFormat':'application/json','bbox':bbox+',EPSG:2154','sortBy':'gid','count':12000},
                timeout=(8,90))
        r.raise_for_status()
        d=r.json()
        assert int(d['numberMatched'])==len(d['features'])<12000
        assert not d['features'] or d['crs']['properties']['name'].endswith('EPSG::2154')
        stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
        meta=dict(source='Métropole de Lyon',layer=layer,url=r.url,utc=stamp,features=len(d['features']),sha256=hashlib.sha256(r.content).hexdigest())
        p.write_bytes(r.content)
        p.with_suffix('.meta.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf-8')
        print(name,len(d['features']),d['features'][0]['properties'] if d['features'] else '-')
        time.sleep(.5)
if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--fetch',action='store_true',required=True)
    args.parse_args()
    fetch(['murpcrs','marcheescalierpcrs','fpcpont','quaifluviomaritimepcrs'])
