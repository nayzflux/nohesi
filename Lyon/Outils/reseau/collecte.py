"""WFS des tronçons BD TOPO IGN et emprise des 58 communes Grand Lyon.
Aucune requête par défaut. Les paramètres, horodatages et empreintes sont enregistrés.
"""
from pathlib import Path
from datetime import datetime, timezone
from hashlib import sha256
import argparse, gzip, json, os, shutil, time
import requests
import shapely as sh

BASE = Path(__file__).resolve().parents[2]
D = BASE / 'Donnees' / 'reseau'
C = BASE / 'Cache' / 'reseau'
IGN = 'https://data.geopf.fr/wfs/ows'
METRO = 'https://data.grandlyon.com/geoserver/metropole-de-lyon/ows'
COMMUNES = 'metropole-de-lyon:adr_voie_lieu.adrcomgl_2024'
IGN_ROUTES = 'BDTOPO_V3:troncon_de_route'
IGN_FIELDS = ','.join((
    'cleabs', 'geometrie', 'nature', 'importance', 'fictif', 'position_par_rapport_au_sol',
    'etat_de_l_objet', 'date_modification', 'methode_d_acquisition_planimetrique',
    'precision_planimetrique', 'methode_d_acquisition_altimetrique','precision_altimetrique',
    'nombre_de_voies','largeur_de_chaussee','prive','sens_de_circulation','reserve_aux_bus',
    'urbain','acces_vehicule_leger','periode_de_fermeture','nature_de_la_restriction',
    'restriction_de_hauteur','restriction_de_largeur','insee_commune_gauche','insee_commune_droite',
    'nom_voie_ban_gauche','nom_voie_ban_droite','nom_collaboratif_gauche','nom_collaboratif_droite',
    'cpx_numero','cpx_toponyme_route_nommee','cpx_classement_administratif','nature_detaillee_dfci'))
PILOT = (842350,6518650,843650,6519550)
CAP = 5000
DEFAULT_PARAMS = dict(service='WFS',version='2.0.0',request='GetFeature',outputFormat='application/json',srsName='EPSG:2154')
def atomic(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    part=path.with_suffix(path.suffix+f'.{os.getpid()}.part')
    part.write_bytes(raw)
    part.replace(path)
def save(path,data):
    atomic(path,json.dumps(data,ensure_ascii=False,indent=2).encode())
def bboxstr(rect):
    return ','.join(map(str,rect))+',EPSG:2154'
def load(key):
    return json.loads(gzip.decompress((D/(key+'.geojson.gz')).read_bytes()))
def communes():
    return load('communes')['features']
def domaine():
    return sh.union_all([sh.make_valid(sh.geometry.shape(f['geometry'])) for f in communes()])
class WFS:
    def __init__(self,fetch=False):
        self.http=requests.Session()
        self.http.headers['User-Agent']='LyonMetropole3D/0.1 (independent geographical study)'
        self.fetch=fetch
        self.last=0; self.used=0; self.calls=0
    def query(self,key,url,info,**params):
        path=D/(key+'.geojson.gz')
        meta=D/(key+'.meta.json')
        args=dict(DEFAULT_PARAMS,**params)
        if path.is_file() and meta.is_file():
            spec=json.loads(meta.read_bytes())
            if spec['params']!=args or spec['endpoint']!=url: raise RuntimeError(f'Cache incohérent {key}')
            blob=path.read_bytes()
            if sha256(blob).hexdigest()!=spec['sha256']:raise RuntimeError('Fichier modifié '+key)
            return json.loads(gzip.decompress(blob))
        if not self.fetch:raise FileNotFoundError(f'Entrée absente {key}. Ajouter --fetch pour contacter le WFS.')
        if self.used>1_500_000_000 or self.calls>360 or shutil.disk_usage(BASE).free<150*2**20:
            raise RuntimeError('Arrêt sur réserve réseau ou disque')
        for k in range(4):
            time.sleep(max(0,self.last+.55-time.monotonic()))
            self.last=time.monotonic();self.calls+=1
            try:
                r=self.http.get(url,params=args,timeout=(8,70));r.raise_for_status()
                raw=r.content
                if len(raw)>100_000_000:raise RuntimeError('Réponse trop volumineuse')
                if not raw.lstrip().startswith(b'{'):raise RuntimeError(raw[:850])
                obj=json.loads(raw)
                crs=obj['crs']['properties']['name']
                if not crs.endswith('EPSG::2154'):raise ValueError(f'Projection inattendue {crs}')
                if len(obj['features'])!=int(obj['numberReturned']):raise ValueError('Réponse incomplète')
                self.used+=len(raw);break
            except requests.HTTPError as ex:
                if r.status_code==429:raise RuntimeError('Service occupé. Respecter Retry-After='+str(r.headers.get('Retry-After'))) from ex
                if 400<=r.status_code<500 or k==3:raise
                time.sleep([3,14,60][k])
            except (ValueError,requests.RequestException):
                if k==3:raise
                time.sleep([3,14,60][k])
        blob=gzip.compress(raw,compresslevel=5,mtime=0)
        atomic(path,blob)
        save(meta,dict(endpoint=url,url=r.url,params=args,source=info,license='Licence Ouverte 2.0',
                       retrieved_utc=datetime.now(timezone.utc).isoformat(),server_date=obj.get('timeStamp'),
                       matched=int(obj['numberMatched']),returned=int(obj['numberReturned']),bytes=len(blob),sha256=sha256(blob).hexdigest()))
        print('%s %s/%s    %.2f MiB cumulés'%(key,obj['numberReturned'],obj['numberMatched'],self.used/2**20),flush=True)
        return obj
    def ign(self,rect):
        key='ign_'+'_'.join(map(str,rect))
        data=self.query(key,IGN,'https://www.data.gouv.fr/datasets/bd-topo-r',typeNames=IGN_ROUTES,propertyName=IGN_FIELDS,
                        bbox=bboxstr(rect),count=CAP)
        if int(data['numberMatched'])>int(data['numberReturned']):
            l,b,r,t=rect
            if min(t-b,r-l)<200:raise ValueError(f'Revoir le découpage {rect}')
            if r-l>=t-b:
                m=(l+r)//2
                return self.ign((l,b,m,t))+self.ign((m,b,r,t))
            m=(b+t)//2
            return self.ign((l,b,r,m))+self.ign((l,m,r,t))
        return [key]
    def prepare(self,pilot=False):
        city=self.query('communes',METRO,'https://www.data.gouv.fr/datasets/communes-de-la-metropole-de-lyon-a-partir-de-2024',
                        typeNames=COMMUNES,count=80)
        if not len(city['features'])==int(city['numberMatched'])==58:
            raise ValueError('Revoir la liste des communes')
        geom=domaine()
        x0,y0,x1,y1=map(int,geom.bounds)
        size=4000
        cells=[(a,b,a+size,b+size) for a in range((x0-80)//size*size,x1+81,size)
               for b in range((y0-80)//size*size,y1+81,size) if geom.distance(sh.box(a,b,a+size,b+size))<80]
        cells.sort(key=lambda c:(c[0]+size/2-843000)**2+(c[1]+size/2-6519000)**2)
        keys=[]
        for cell in cells[:1] if pilot else cells:
            keys.extend(self.ign(cell))
        save(D/('index_pilote.json' if pilot else 'index.json'),dict(projection='EPSG:2154',perimeter='adrcomgl_2024',
             bounds=[x0,y0,x1,y1],area=geom.area,keys=keys))
        print(len(keys),'dalles',round(geom.area*1e-6,2),'km²')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    parser.add_argument('--pilot',action='store_true')
    opt=parser.parse_args()
    WFS(opt.fetch).prepare(opt.pilot)
