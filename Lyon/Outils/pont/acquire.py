"""Fetch public survey data for the Guillotière bridge.

From the project directory, python Outils/pont/acquire.py --fetch
The results may be exported to other PCs along with their provenance JSON.
"""
from pathlib import Path
import argparse, datetime, json, hashlib, subprocess, time
from urllib.parse import urlencode

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'Donnees'/'pont'
CACHE=ROOT/'Cache'/'pont'
WFS='https://data.grandlyon.com/geoserver/metropole-de-lyon/ows'
LIC='https://www.etalab.gouv.fr/licence-ouverte-open-licence/'
BBOX=(842700,6518730,843400,6519250)
LAYERS={
'piers':('pilepontpcrs','pile-de-pont'),
'quays':('quaifluviomaritimepcrs','quai-fluvio-maritime'),
'walls':('murpcrs','mur'),
}
def get(url):
    return subprocess.check_output(['curl.exe','-fsSL','--max-time','90','--compressed',url])
def acquire(key):
    DATA.mkdir(parents=True,exist_ok=True)
    name,slug=LAYERS[key]
    file=DATA/f'{key}.json'
    if file.exists():
        return json.loads(file.read_bytes())
    layer='metropole-de-lyon:pub_pcrs.'+name
    url=WFS+'?'+urlencode(dict(service='WFS',version='2.0.0',request='GetFeature',typeNames=layer,
                        outputFormat='application/json',srsName='EPSG:2154',
                        bbox=','.join(map(str,BBOX))+',EPSG:2154',sortBy='gid',count=20000),safe=',:/')
    raw=get(url)
    if not raw.startswith(b'{'):
        raise ValueError(raw[:300])
    data=json.loads(raw)
    if int(data['numberMatched'])!=int(data['numberReturned']) or (data['numberReturned'] and not data['crs']['properties']['name'].endswith('EPSG::2154')):
        raise ValueError('Truncated response or unexpected CRS')
    file.write_bytes(raw)
    note={'source':'Métropole de Lyon • PCRS','dataset':'https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-'+slug,
          'url':url,'accessed':datetime.datetime.now(datetime.UTC).isoformat(),
          'sha256':hashlib.sha256(raw).hexdigest(),'license':LIC,
          'count':data['numberReturned'],'bbox':BBOX,'crs':'EPSG:2154'}
    file.with_suffix('.provenance.json').write_text(json.dumps(note,ensure_ascii=False,indent=2),encoding='utf-8')
    return data

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fetch',action='store_true',required=True)
    args=p.parse_args()
    for key in LAYERS:
        print(key,acquire(key)['numberReturned'])
        time.sleep(1)

