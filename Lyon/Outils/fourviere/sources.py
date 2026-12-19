"""Accès partiel aux levés de la Métropole. Aucune écriture dans les caches partagés."""
import argparse, datetime as dt, json, hashlib, sys, struct, requests, time, zlib, re
from pathlib import Path
import numpy as np
from pyproj import Transformer
import shapely as sh
ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'Donnees'/'fourviere'
C=ROOT/'Cache'/'fourviere'
HERE=ROOT/'Outils'/'fourviere'
MM=ROOT/'Donnees'/'maillage'
sys.path.append(str(ROOT/'Outils'/'ville'))
from collecte import edges,validate
for p in (C,D):p.mkdir(exist_ok=True,parents=True)
BASE='https://data.grandlyon.com/files/grandlyon/'
TILES='18415_51750'
tr=Transformer.from_crs(3946,2154,always_xy=True)
cc=Transformer.from_crs(2154,3946,always_xy=True)
def write_json(path,d):path.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def read_json(p):return json.loads(Path(p).read_bytes())
def empreinte(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def geos():
    for suffix,prefix in [('.laz','mnt2023/lidar/laz/'),('_5cm_CC46.tif','ortho2023/ortho/tiff/500m_5cm_cc46/')]:
        yield TILES+suffix,BASE+'imagerie/'+prefix+TILES+suffix
def leaves(ext):
    for p in sorted(MM.glob('Tile-9[2-3]-17[12]-1-1/tileset.json')):
        q=[read_json(p)['root']]
        for node in q:
            if not sh.intersects(sh.box(*edges(node)),ext):continue
            if node.get('children'):q.extend(node['children']);continue
            uri=node['content']['uri']
            assert re.fullmatch(r'[mu]-\d+\.b3dm',uri),uri
            yield p.parent.name+'/'+uri
def files():
    return sorted(set(leaves(sh.box(841598,6519606,841697,6519739))))
def mesh_path(k):return MM/k if (MM/k).exists() else D/k
class Importer:
    def __init__(self,online):
        self.online=online
        self.src=requests.Session()
        self.src.headers.update({'Accept-Encoding':'identity','User-Agent':'AtelierLyon/1.0 (public data, Fourviere)'})
        self.conso=0
        self.journal=D/'sources.json'
        self.db=read_json(self.journal) if self.journal.exists() else {}
    def get(self,name,url,archive=None):
        path=D/name
        if path.exists() and name in self.db:
            rec=self.db[name]
            if empreinte(path)!=rec['sha256']:raise ValueError('Données corrompues '+str(path))
            return path
        if not self.online:raise FileNotFoundError(path)
        assert url.startswith(BASE)
        head={}
        if archive:
            db,member=archive
            off=member['offset']
            last=min(db['size']-1,off+member['packed']+1024)
            head={'Range':f'bytes={off}-{last}','If-Match':db['etr']}
        print(name,flush=True)
        for essai in range(4):
            time.sleep(.48 if not essai else 2**essai)
            try:
                with self.src.get(url,headers=head,stream=True,timeout=(12,85)) as r:
                    if r.status_code==429:raise RuntimeError('Débit limité, patienter')
                    r.raise_for_status()
                    if archive:
                        if r.status_code!=206 or r.headers.get('Content-Range')!=f"bytes {off}-{last}/{db['size']}":raise RuntimeError("Plage incorrecte")
                    elif r.status_code!=200:raise RuntimeError("Réponse incomplète")
                    if self.conso+int(r.headers.get('Content-Length',0))>4.5e9:raise RuntimeError("Limite de volume")
                    raw=r.content
                    self.conso+=len(raw)
                    last_modified=r.headers.get('Last-Modified')
                    if archive:
                        assert raw[:4]==b'PK\x03\x04'
                        n,e=struct.unpack_from('<HH',raw,26);k=30+n+e
                        raw=raw[k:k+member['packed']]
                        if member['method']==8:raw=zlib.decompress(raw,-15)
                        assert len(raw)==member['size'] and zlib.crc32(raw)==member['crc']
                    if name.endswith('.b3dm'):validate(name,raw)
                    if name.endswith('.laz'):assert raw[:4]==b'LASF'
                    if name.endswith('.tif'):assert raw[:2] in (b'II',b'MM')
                    if name.endswith('.gml'):assert b'<gml:' in raw
                    path.parent.mkdir(parents=True,exist_ok=True)
                    tmp=path.with_suffix(path.suffix+'.tmp')
                    tmp.write_bytes(raw);tmp.replace(path)
                    self.db[name]=dict(url=url,access=dt.datetime.now(dt.timezone.utc).isoformat(),updated=last_modified,bytes=len(raw),sha256=empreinte(path))
                    if archive:self.db[name]['membre']=member['name']
                    write_json(self.journal,self.db)
                    return path
            except requests.RequestException:
                if essai==3:raise
    def gml(self,identifier):
        db=read_json(ROOT/'Donnees/bati/inventaires/69385.json')
        member=next(f for f in db['files'] if f['name'].endswith('/'+identifier+'.gml'))
        return self.get(identifier+'.gml',db['url'],(db,member))
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--fetch',action='store_true')
    a.add_argument('--photo',action='store_true')
    a.add_argument('--tour',action='store_true')
    args=a.parse_args()
    ia=Importer(args.fetch)
    ia.gml('16_BASILIQUE_FOURVIERE')
    if args.tour:ia.gml('63_TOUR_METALLIQUE')
    for k,url in geos():ia.get(k,url)
    if args.photo:
        for k in files():
            if (MM/k).exists():continue
            ia.get(k,BASE+'2023/mesh/'+k)
    print(len(ia.db),'objets','transfert',ia.conso,'octets')
