"""Bounded samples only. Keep the 2018 CityGML solids as primary roof data."""
import gzip
import json
import os
from pathlib import Path
import urllib.request
import urllib.parse

from facade_common import WORK
from pyproj import Transformer

CACHE = Path(os.environ.get('LYON_OVERHANGS',WORK.parent/'overhangs'))
SOLIDS = WORK.parent/'municipal'/'solids'
URL = 'https://data.grandlyon.com/geoserver/metropole-de-lyon/ows'
LAYERS = {'roof':'fpc_fond_plan_communaut.fpctoit_2018',
          'upper':'fpc_fond_plan_communaut.fpcsurtoit',
          'pcrs':'pub_pcrs.proeminencebatipcrs'}
# Wall observations in the centre and detached and institutional buildings
# farther out. These areas are for consistency checks against the WFS.
SITES = [(-130,-280),(-350,-1510),(2300,-200),(3650,-2700),(-3600,-1100)]


def fetch(layer):
    dest = CACHE/(layer+'.json.gz')
    if dest.exists():
        return json.loads(gzip.decompress(dest.read_bytes()))
    features = {}
    project = Transformer.from_crs(4326,3946,always_xy=True)
    for x,z in ([(0,0)] if layer=='upper' else SITES):
        opts = dict(service='WFS',version='2.0.0',request='GetFeature',outputFormat='application/json',
                    typename='metropole-de-lyon:'+LAYERS[layer],srsName='EPSG:3946')
        # 2015 secondary roof sections are a small independent layer (~6 MB).
        # Never request an unrestricted PCRS or 2018 building survey.
        if layer=='upper':
            opts['count']=16000
        else:
            e,n = project.transform(4.83365+x/77800,45.7578-z/111140)
            opts['bbox']=f'{int(e-210)},{int(n-210)},{int(e+210)},{int(n+210)},EPSG:3946'
            opts['count']=1200
        url = URL+'?'+urllib.parse.urlencode(opts)
        with urllib.request.urlopen(url,timeout=60) as response:
            content = response.read(9_000_001)
        if len(content)>9_000_000:
            raise ValueError('Refusing oversized WFS response')
        data = json.loads(content)
        if '3946' not in str(data['crs']):
            raise ValueError('Unexpected horizontal frame')
        if layer=='upper' and len(data['features'])!=data['numberMatched']:
            raise ValueError('Incomplete 2015 secondary roof layer')
        for f in data['features']:
            features[f['id']] = f
    result = list(features.values())
    if not result:
        raise ValueError('No roof sample')
    temp = dest.with_suffix('.partial')
    temp.write_bytes(gzip.compress(json.dumps(result,separators=(',',':')).encode()))
    temp.replace(dest)
    return result


if __name__=='__main__':
    CACHE.mkdir(exist_ok=True,parents=True)
    for key in LAYERS:
        rows = fetch(key)
        print(key,len(rows),rows[0]['properties'],flush=True)
