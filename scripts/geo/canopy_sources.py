"""Reproduce the two vegetation caches. Run from the repository root.

The public tree inventory is queried over the extent of fetch-lyon.ps1.
The 2018 classified raster is distributed separately under ODbL.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time
import urllib.request

CACHE = Path(os.environ.get('LYON_CANOPY', 'F:/lyon-work/canopy' if os.name == 'nt'
                            else '.geo/canopy'))
WFS = ('https://data.grandlyon.com/geoserver/ows?service=WFS&version=2.0.0&request=GetFeature'
       '&typeNames=metropole-de-lyon:abr_arbres_alignement.abrarbre&outputFormat=application/json'
       '&srsName=EPSG:4326&bbox=4.75,45.68,4.93,45.81,CRS:84'
       '&propertyname=the_geom,genre,espece,variete,architecture,hauteurfut_m,hauteurtotale_m,'
       'diametrecouronne_m,localisation,anneeplantation&sortBy=gid&count=20000&startIndex=')
RASTER = 'https://download.data.grandlyon.com/files/rdata/evg_esp_veg/MNC_class_2022_INT1U.tif'
RASTER_FILE = CACHE/'strata-2018.tif'


def fetch(url, path, limit, offline):
    if path.exists():
        return
    if offline:
        raise FileNotFoundError(path)
    tmp = path.with_suffix(path.suffix+'.tmp')
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url,timeout=90) as src, tmp.open('wb') as out:
                total = 0
                while data := src.read(1024*1024):
                    total += len(data)
                    if total>limit:
                        raise ValueError(f'Unexpected file size: {url}')
                    out.write(data)
                expected = src.getheader('Content-Length')
                if expected and total!=int(expected):
                    raise OSError('Incomplete download')
            tmp.replace(path)
            return
        except OSError:
            if attempt==2:
                raise
            time.sleep(2**attempt)


def inventory(offline=True,report=None):
    start,total,last = 0,None,-1
    while total is None or start<total:
        path = CACHE/f'alignment-{start}.json'
        fetch(WFS+str(start),path,32_000_000,offline)
        data = path.read_bytes()
        page = json.loads(data)
        if total is None:
            total = int(page['numberMatched'])
        if not page['features'] or int(page['numberMatched'])!=total:
            raise RuntimeError('Inconsistent inventory pages')
        if report is not None:
            report.append(dict(url=WFS+str(start),time=page['timeStamp'],
                               sha256=hashlib.sha256(data).hexdigest()))
        for item in page['features']:
            dataset,num = item['id'].rsplit('.',1)
            if dataset!='abr_arbres_alignement.abrarbre' or int(num)<=last:
                raise ValueError('Unexpected or unordered tree ID')
            last=int(num)
            yield item
        start+=len(page['features'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    CACHE.mkdir(parents=True,exist_ok=True)
    pages=[]
    n=sum(1 for _ in inventory(args.offline,pages))
    print(n,'inventory records',flush=True)
    fetch(RASTER,RASTER_FILE,110_000_000,args.offline)
    with RASTER_FILE.open('rb') as f:
        if f.read(4) not in (b'II*\0',b'MM\0*',b'II+\0'):
            raise ValueError('Expected GeoTIFF')
        f.seek(0)
        digest=hashlib.file_digest(f,'sha256').hexdigest()
    print(RASTER_FILE.stat().st_size,'raster bytes',digest)
    (CACHE/'sources.json').write_text(json.dumps(dict(records=n,pages=pages,
        raster=dict(url=RASTER,sha256=digest)),indent=2),encoding='utf8')


if __name__=='__main__':
    main()
