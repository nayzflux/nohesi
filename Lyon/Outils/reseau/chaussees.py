"""Complément officiel de largeur, vitesse, nom et revêtement du Grand Lyon."""
from collecte import WFS, METRO, load, D, save
import argparse, json

PVO='metropole-de-lyon:pvo_patrimoine_voirie.pvochausseetrottoir'
PVO_INFO='https://www.data.gouv.fr/datasets/chaussees-et-trottoirs-de-la-metropole-de-lyon'
def tables(fetch=False):
    wfs=WFS(fetch)
    count=4000
    start=0
    ids=set()
    keys=[]
    total=None
    while total is None or start<total:
        key=f'pvo_{start}'
        data=wfs.query(key,METRO,PVO_INFO,typeNames=PVO,startIndex=start,count=count,sortBy='gid')
        n=int(data['numberMatched'])
        rows=data['features']
        if not rows or len(rows)!=len({f['properties']['gid'] for f in rows}) or total not in (None,n):raise ValueError('Pagination PVO')
        ids.update(f['properties']['gid'] for f in rows)
        start+=len(rows)
        if len(ids)!=start:raise RuntimeError('Doublons de pagination PVO')
        keys.append(key)
        total=n
    save(D/'index_pvo.json',dict(projection='EPSG:2154',source=PVO_INFO,rows=len(ids),keys=keys))
    print(len(ids),'tronçons PVO',flush=True)

def pvo():
    index=json.loads((D/'index_pvo.json').read_bytes())
    for key in index['keys']:yield from load(key)['features']

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    tables(parser.parse_args().fetch)

