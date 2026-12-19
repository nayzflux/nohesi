"""Témoin complémentaire des contours au sol, PCI DGFiP septembre 2026 via Etalab."""
import argparse, datetime as dt, gzip, hashlib, requests
from citydata import DATA,atomic_json
URL='https://cadastre.data.gouv.fr/data/etalab-cadastre/2026-09-01/geojson/departements/69/cadastre-69-batiments.json.gz'
PATH=DATA/'cadastre-69-batiments-2026-09.geojson.gz'

def acquire(fetch):
    if PATH.exists():return PATH
    if not fetch:raise FileNotFoundError(PATH)
    with requests.get(URL,stream=True,timeout=(15,120),headers={'Accept-Encoding':'identity'}) as response:
        response.raise_for_status()
        size=int(response.headers.get('Content-Length',0))
        if not (0<size<65_000_000):raise ValueError('Volume cadastral inattendu')
        sha=hashlib.sha256()
        tmp=PATH.with_suffix('.part')
        with tmp.open('wb') as out:
            for chunk in response.iter_content(2**20):
                out.write(chunk)
                sha.update(chunk)
        if tmp.stat().st_size!=size:raise ValueError('PCI incomplet')
        with gzip.open(tmp,'rb') as f:
            if b'FeatureCollection' not in f.read(1024):raise ValueError('Format cadastral inattendu')
        tmp.replace(PATH)
    atomic_json(PATH.with_suffix('.source.json'),dict(credit='DGFiP / Etalab, PCI septembre 2026',source='https://cadastre.data.gouv.fr/datasets/cadastre-etalab',
                url=URL,retrieved=dt.datetime.now(dt.timezone.utc).isoformat(),license='etalab-2.0',
                size=size,sha256=sha.hexdigest()))
    return PATH

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--fetch',action='store_true')
    path=acquire(a.parse_args().fetch)
    with gzip.open(path,'rb') as f:print(f.read(450))

