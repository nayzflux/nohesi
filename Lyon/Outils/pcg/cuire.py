"""Végétation basse PCG pour Rives. Métropole de Lyon, repère EPSG:2154 / NGF-IGN69.

Une dalle de livraison contient la description d'un sol enherbé, pas les plantes
individuelles. Le graphe UE échantillonne les seuls mètres actifs près des caméras.
"""
from __future__ import annotations

import os
for variable in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','GDAL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[variable]='1'
import sys
sys.dont_write_bytecode=True
import argparse, gzip, hashlib, json, math, struct, time, zlib
from pathlib import Path
from functools import lru_cache

import cv2
import numpy as np
import pyogrio.raw as ogr
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
import shapely as sh
cv2.setNumThreads(1)
ROOT=Path(__file__).resolve().parents[2]
CACHE=ROOT/'Cache'
SOURCES=ROOT/'Donnees'
DEST=CACHE/'pcg'
COOKED=DEST/'cuit'
TERRAIN=CACHE/'terrain'
sys.path.insert(0,str(ROOT/'Outils'/'terrain'))
sys.path.insert(0,str(ROOT/'Outils'/'ville'))
from relief import Tile

# Coordonnées UE en mètres. L'échantillon haut-gauche est au nord-ouest.
E0,N0,H0=843000,6519000,160
WIDTH=250
FORMAT_REV=1
HEADER=struct.Struct('<4siiIII')
RECORD=np.dtype([('i','<u2'),('flags','u1'),('tone','u1'),('h','<u2',(4,))])
assert RECORD.itemsize==12

def load(path):
    return json.loads(path.read_bytes())
def write(path:Path,data:bytes):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+'.tmp')
    temp.write_bytes(data)
    temp.replace(path)
def save(path,data):
    write(path,json.dumps(data,ensure_ascii=False,indent=2).encode())
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def valid(path):
    return path.exists() and path.stat().st_size>0
def read_geo(path):
    return [sh.geometry.shape(row['geometry']) for row in load(path)['features'] if row.get('geometry')]
def shapes_wkb(path,box,where=None):
    info,_,wkb,_=ogr.read(path,bbox=tuple(box),columns=[],where=where)
    if info['crs']!='EPSG:2154':
        raise ValueError(f'Projection inattendue {path} — {info["crs"]}')
    return sh.from_wkb(wkb)
def secteur(x,y):
    return SOURCES/'terrain'/'cosia'/f'D069_2023_{x//10000*10}_{y//10000*10+10}_vecto.gpkg'
def geos_in(path,box):
    if not valid(path):return []
    return [g for g in read_geo(path) if g.intersects(box)]
def tuiles(bbox,dossier,pas,ext='geojson',marge=4):
    x,y,r,t=bbox
    for i in range(math.floor((x-marge)/pas)*pas,r+marge,pas):
        for j in range(math.floor((y-marge)/pas)*pas,t+marge,pas):
            path=CACHE/dossier/f'E{i}_N{j}.{ext}'
            if valid(path):yield path
def supplements(bbox):
    yield from tuiles(bbox,'eaux/masques',1000)
    yield from tuiles(bbox,'bati/actualisations/empreintes',250,marge=160)
def plantations(bbox):
    yield from tuiles(bbox,'arbres/metropole',500,'json')
def sources_axes(bbox):
    x,y,r,t=bbox
    for i in range(math.floor((x-1)/500)*500,r+1,500):
        for j in range(math.floor((y-1)/500)*500,t+1,500):
            path=CACHE/'axes'/'masques'/f'E{i}_N{j}.geojson'
            if valid(path):yield path

@lru_cache(maxsize=1)
def ouvrages():
    """Découpes de l'assemblage RIV2, dont la surface entre les deux têtes de quai."""
    geoms=[]
    if valid(CACHE/'rhone'/'limites-hautes.geojson'):
        from berges import fond
        geoms.append(fond())
    if valid(CACHE/'courmont'/'ouvertures.geojson') and any((CACHE/'courmont'/'meshes').glob('*.npz')):
        geoms.extend(read_geo(CACHE/'courmont'/'ouvertures.geojson'))
    return tuple(geoms)

class Emprises:
    def __init__(self):
        raw=json.loads(gzip.decompress((SOURCES/'reseau'/'communes.geojson.gz').read_bytes()))
        assert raw['crs']['properties']['name'].endswith('2154')
        self.communes=[sh.geometry.shape(f['geometry']) for f in raw['features']]
        self.commons=sh.STRtree(self.communes)
        # Exclusion stricte des trottoirs, quais et plateaux spéciaux. Une jardinière sur dalle
        # exige un point de plantation et un niveau propres et ne doit pas recouvrir le sol naturel.
        exclusions=list(ouvrages())
        for layer in ['voirie','pont','rhone','hotel','facades']:
            path=CACHE/layer/'masque.geojson'
            if valid(path):exclusions.extend(read_geo(path))
        trees=load(CACHE/'arbres'/'instances.json')
        exclusions.extend(sh.Point(t['e'],t['n']).buffer(.22,quad_segs=3) for t in trees)
        self.exclusions=sh.STRtree(exclusions)
        # Référence de sécurité là où les couches précises ne sont pas encore produites.
        centerlines=[]; widths=[]
        with (CACHE/'reseau'/'reseau.json').open(encoding='utf-8-sig') as file:
            for line in file:
                line=line.strip().rstrip(',')
                if not line.startswith('{"id"'):continue
                row=json.loads(line)
                if row.get('tunnel') or len(row['points'])<2:continue
                centerlines.append(sh.LineString([(p[0],p[1]) for p in row['points']]))
                widths.append(max(float(row.get('width') or 3)*.5,1.25))
        if len(centerlines)<50000:raise ValueError('Index de voirie incomplet')
        self.centres=sh.STRtree(centerlines)
        self.widths=np.asarray(widths)
    def masque(self,box):
        x,y,r,t=box
        dim=(r-x)*2
        pad=8
        shape=(dim+2*pad,dim+2*pad)
        area=sh.box(x-4,y-4,r+4,t+4)
        matrix=from_origin(x-4,t+4,.5,.5)
        def paint(geoms,touched=False):
            if not len(geoms):return np.zeros(shape,np.uint8)
            return rasterize([(g,1) for g in geoms],transform=matrix,out_shape=shape,
                             all_touched=touched,dtype='uint8')
        limits=paint(self.commons.geometries.take(self.commons.query(area)))
        fixed=list(self.exclusions.geometries.take(self.exclusions.query(area)))
        fixed.extend(shapes_wkb(CACHE/'bati'/'empreintes.gpkg',area.bounds))
        for path in sources_axes(box):fixed.extend(geos_in(path,area))
        for path in supplements(box):fixed.extend(geos_in(path,area))
        for path in plantations(box):
            stems=load(path);tMax=box[3]
            fixed.extend(sh.Point(t['e'],t['n']).buffer(.22,quad_segs=3) for t in stems
                         if x-4<=t['e']<r+4 and y-4<=t['n']<tMax+4)
        ids=self.centres.query(sh.box(x-24,y-24,r+24,t+24))
        fixed.extend(sh.buffer(self.centres.geometries.take(ids),self.widths[ids],quad_segs=3))
        forbidden=paint(fixed,True)
        forbidden|=1-limits
        distance=cv2.distanceTransform(1-forbidden,cv2.DIST_L2,cv2.DIST_MASK_5)
        return distance[pad:-pad,pad:-pad]

def occupation(row,emprises):
    x,y,r,t=row['bbox'];dim=(r-x)*2
    key=row['id'];size=(dim,dim)
    mask=cv2.imread(str(TERRAIN/'masques'/(key+'.png')),cv2.IMREAD_COLOR)
    photo=cv2.imread(str(TERRAIN/'textures'/(key+'.jpg')),cv2.IMREAD_COLOR)
    if mask is None or photo is None:raise FileNotFoundError(key)
    # Travail au demi-mètre. Respecter les interstices urbains et réduire les débordements.
    grass=cv2.resize(mask[:,:,2],size,interpolation=cv2.INTER_NEAREST)>127
    wall=shapes_wkb(secteur(x,y),row['bbox'],where='numero = 10')
    bush=np.zeros(size,np.uint8)
    if len(wall):
        bush=rasterize([(g,1) for g in wall],out_shape=size,
             transform=from_origin(x,t,.5,.5),dtype='uint8')
    bush=bush.astype(bool)&~grass
    if not grass.any() and not bush.any():return np.zeros((dim//2,dim//2),'u1'),None,None
    distance=emprises.masque(row['bbox'])
    b,g,red=cv2.split(cv2.resize(photo,size,interpolation=cv2.INTER_AREA).astype(np.int16))
    excess=2*g-red-b
    # La teinte sépare les sols végétalisés crédibles des surfaces bleues ou très
    # minérales à proximité. Un gazon sec n'a pas besoin d'être vert vif.
    possible=(g>=b-8)&(g>=red-34)&(excess>-15)
    grass &= possible&(distance>=2)
    bush &= possible&(distance>=3)
    # Ne pas mettre d'arbuste de 94 cm dans une bande d'herbe très étroite.
    bush=cv2.erode(bush.astype(np.uint8),np.ones((3,3),'u1'),borderType=cv2.BORDER_REPLICATE)>0
    def bits(a):
        return sum(a[j::2,i::2].astype(np.uint8)<<(j*2+i) for j in range(2) for i in range(2))
    mg,mb=bits(grass),bits(bush)
    # Une cellule mixte est affectée uniquement à la catégorie majoritaire.
    count=np.array([i.bit_count() for i in range(16)],np.uint8)
    use_bush=count[mb]>count[mg]
    flags=np.where(use_bush,mb|32,mg).astype('u1')
    smooth=cv2.GaussianBlur(np.clip(excess,-20,130).astype(np.float32),(9,9),2.)
    tone=np.clip((cv2.resize(smooth,(dim//2,dim//2),interpolation=cv2.INTER_AREA)+20.)*2.,0,255).astype('u1')
    return flags,tone,(int(grass.sum()),int(bush.sum()))

def mesurer(row,flags,tone):
    path=TERRAIN/'meshes'/(row['id']+'.npz')
    e,s,w,n=row['bbox'];size=w-e
    with np.load(path,allow_pickle=False) as raw:
        tile=Tile(raw['vertices'],raw['faces'],size,row['step_m'],raw['cell_offsets'] if 'cell_offsets' in raw else None)
    values=[]
    # Évaluer les quatre coins et le centre sur les faces exportées.
    # L'orientation de la diagonale préserve la pente locale de chaque triangle.
    iy,ix=np.nonzero(flags)
    for begin in range(0,len(ix),50000):
        a,b=ix[begin:begin+50000],iy[begin:begin+50000]
        x=e+a;y=n-b
        elev=np.stack([tile.at((x+u).astype('f8'),(y-v).astype('f8'))
                       for u,v in [(0,0),(1,0),(0,1),(1,1),(.5,.5)]],axis=1)
        if not np.isfinite(elev).all():raise ValueError('Point hors terrain')
        nw,ne,sw,se,mid=elev.T
        back=np.abs(nw+se-2*mid)<=np.abs(ne+sw-2*mid)
        delta=np.minimum(np.abs(nw+se-2*mid),np.abs(ne+sw-2*mid))
        # Une rupture ou une forte pente doit être habillée manuellement ou en talus.
        ok=(np.ptp(elev,axis=1)<.70)&(delta<.045)&(elev.min(1)>100)&(elev.max(1)<654)
        aa=a[ok];bb=b[ok];valid=back[ok]
        rec=np.empty(len(aa),RECORD)
        rec['i']=(bb%WIDTH)*WIDTH+(aa%WIDTH)
        rec['h']=np.rint(elev[ok,:4]*100).astype('<u2')
        rec['flags']=flags[bb,aa]|(valid.astype('u1')<<4)
        rec['tone']=tone[bb,aa]
        values.append(((bb//WIDTH)*(size//WIDTH)+aa//WIDTH,rec))
    if not values:return np.array([],np.int32),np.empty(0,RECORD)
    return np.concatenate([t[0] for t in values]),np.concatenate([t[1] for t in values])

def encode(x,y,data):
    assert x%WIDTH==0 and y%WIDTH==0 and len(data)<=WIDTH**2
    raw=data.tobytes()
    compressed=zlib.compress(raw,3)
    return HEADER.pack(b'BGV1',x,y,len(data),zlib.crc32(raw),len(compressed))+compressed
def decode(blob):
    magic,x,y,count,crc,n=HEADER.unpack_from(blob)
    if magic!=b'BGV1' or count>WIDTH**2 or n!=len(blob)-HEADER.size:raise ValueError('Entête PCG')
    data=zlib.decompress(blob[HEADER.size:])
    if len(data)!=count*12 or zlib.crc32(data)!=crc:raise ValueError('Corruption PCG')
    rec=np.frombuffer(data,dtype=RECORD)
    if len(rec) and (rec['i'][-1]>=62500 or np.any(np.diff(rec['i'].astype('i4'))<=0) or not np.all(rec['flags']&15)):
        raise ValueError('Index incongru')
    return x,y,rec
def packet(row,emprises):
    flags,tone,source=occupation(row,emprises)
    e,s,w,n=row['bbox'];side=(w-e)//WIDTH
    assert (w-e)%WIDTH==0 and (e-E0)%WIDTH==0 and (N0-n)%WIDTH==0
    if flags.any():
        ids,rec=mesurer(row,flags,tone)
    else:
        ids=np.empty(0,np.int32);rec=np.empty(0,RECORD)
    items=[]
    for j in range(side):
        for i in range(side):
            x=e-E0+i*WIDTH;y=N0-n+j*WIDTH
            part=rec[ids==j*side+i]
            # Des fichiers vides explicites évitent de conserver d'anciens semis après correction.
            name=f'V_{x}_{y}.bgv'
            blob=encode(x,y,part)
            ax,ay,check=decode(blob)
            assert ax==x and ay==y and np.array_equal(part,check)
            write(COOKED/name,blob)
            items.append(dict(file=name,x=x,y=y,count=len(part),brush=int(np.count_nonzero(part['flags']&32)),
                bytes=len(blob),sha256=hashlib.sha256(blob).hexdigest()))
    return dict(id=row['id'],bbox=row['bbox'],files=items,source_pixels=source,discarded=int(np.count_nonzero(flags)-len(rec)))
def revision(row):
    name=row['id']
    deps=[Path(__file__),ROOT/'Outils'/'terrain'/'relief.py',TERRAIN/'meshes'/(name+'.npz'),TERRAIN/'masques'/(name+'.png'),
          TERRAIN/'textures'/(name+'.jpg'),secteur(*row['bbox'][:2]),CACHE/'bati'/'empreintes.gpkg',
          CACHE/'reseau'/'reseau.json',SOURCES/'reseau'/'communes.geojson.gz']
    x,y,r,t=row['bbox']
    if row['pilot'] or (x<E0+2000 and r>E0-2000 and y<N0+2000 and t>N0-2000):
        deps.extend([ROOT/'Outils'/'ville'/'berges.py',CACHE/'rhone'/'limites-hautes.geojson',
                     CACHE/'rhone'/'meshes'/'water_decor.npz',CACHE/'courmont'/'ouvertures.geojson'])
        deps.extend(sorted((CACHE/'courmont'/'meshes').glob('*.npz')))
        deps.extend(CACHE/s/'masque.geojson' for s in ['voirie','rhone','hotel','facades','pont'])
        deps.append(CACHE/'arbres'/'instances.json')
    deps.extend(sources_axes(row['bbox']))
    deps.extend(supplements(row['bbox']))
    deps.extend(plantations(row['bbox']))
    times=[(p.relative_to(ROOT).as_posix(),p.stat().st_mtime_ns,p.stat().st_size) for p in deps if p.is_file()]
    return hashlib.sha256(str((row['bbox'],row['step_m'],row['pilot'],times)).encode()).hexdigest()
def run():
    a=argparse.ArgumentParser()
    a.add_argument('--region',action='store_true',help='Retenir les 58 communes. Par défaut, dalles du pilote.')
    a.add_argument('--force',action='store_true')
    a.add_argument('--max',type=int)
    a.add_argument('--id')
    args=a.parse_args()
    idx=DEST/'index.json'
    terrain=load(TERRAIN/'index.json')
    rowset=terrain['tiles']
    ids={r['id'] for r in rowset}
    if not terrain.get('complete') or len(ids)!=terrain['target_tiles'] or len(ids)!=len(rowset):
        raise ValueError('Index de terrain en cours de fabrication')
    if args.id and args.id not in ids:raise ValueError('Dalle absente '+args.id)
    rows={r['id']:r for r in load(idx)['tiles'] if r['id'] in ids} if idx.exists() else {}
    tasks=[]
    for row in rowset:
        if args.id and args.id!=row['id']:continue
        if not args.id and not args.region and not row['pilot']:continue
        old=rows.get(row['id'])
        key=revision(row)
        if not args.force and old and old['revision']==key and all(valid(COOKED/info['file']) for info in old['files']):continue
        tasks.append((row,key))
    tasks=tasks[:args.max]
    print('Dalles à traiter',len(tasks),flush=True)
    def report():
        files=[f for t in rows.values() for f in t['files']]
        summary=dict(version=FORMAT_REV,units='m',origin=[E0,N0,H0],packet_width=WIDTH,
            tiles_done=len(rows),tiles_target=len(rowset),count=sum(f['count'] for f in files),
            brush=sum(f['brush'] for f in files),packets=len(files),bytes=sum(f['bytes'] for f in files),
            complete=len(rows)==len(rowset),
            packets_target=sum(((r['bbox'][2]-r['bbox'][0])//WIDTH)**2 for r in rowset))
        save(idx,dict(**summary,tiles=list(rows.values())))
        save(COOKED/'territoire.json',summary)
        return summary
    if not tasks:
        print(report());return
    emprises=Emprises()
    with rasterio.Env(GDAL_CACHEMAX=64*2**20):
        for i,(r,key) in enumerate(tasks):
            then=time.monotonic()
            try:result=packet(r,emprises)
            except Exception:
                print('Dalle en défaut',r['id'],flush=True)
                report();raise
            rows[r['id']]=dict(result,revision=key)
            if i<32 or i%10==9 or i==len(tasks)-1:
                print(i+1,r['id'],sum(f['count'] for f in result['files']),round(time.monotonic()-then,2),flush=True)
            if i<3 or i%10==9:report()
    print(report(),flush=True)
if __name__=='__main__':run()