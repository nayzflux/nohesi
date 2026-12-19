"""Références spatiales du calage des emprises et trottoirs."""
from __future__ import annotations
from functools import lru_cache
import argparse
import hashlib
import gzip
import time
from maillage import *
from releve import RECORD, MISSING, SCALE

ARCHIVE=ROOT/'Donnees'/'axes'/'fpc'
INDEX=CACHE/'reference'
LAYERS=('fpcilot','fpcbordchaussee','fpcilotdirection','fpcpont')


def build():
    import pyogrio
    INDEX.mkdir(parents=True,exist_ok=True)
    metadata=json.loads((ARCHIVE/'index.json').read_bytes())
    summary={}
    for layer in LAYERS:
        start=time.monotonic()
        meta=next(d for d in metadata if d['layer']==layer)
        path=ARCHIVE/(layer+'.geojson')
        with path.open('rb') as src:
            if meta['license']!='lov2' or hashlib.file_digest(src,'sha256').hexdigest()!=meta['data_sha256']:
                raise ValueError(f'Intégrité ou notice {layer}')
        details,fid,blob,fields=pyogrio.raw.read(path,columns=['gid'])
        if details['crs']!='EPSG:2154' or len(blob)!=meta['features']:
            raise ValueError(f'Projection ou nombre {layer}')
        obj,ids=sh.get_parts(sh.from_wkb(blob),return_index=True)
        del blob
        gid=fields[0][ids]
        original=int(sh.get_num_coordinates(obj).sum())
        obj=sh.transform(obj,lambda xy:xy-O)
        polygonal=layer in ('fpcilot','fpcpont')
        bad=~sh.is_valid(obj)
        if bad.any():
            obj[bad]=sh.make_valid(obj[bad])
        if layer!='fpcpont':
            obj=sh.simplify(obj,.018,preserve_topology=polygonal)
        if layer=='fpcilotdirection':
            closed=sh.is_closed(obj)&(sh.get_num_coordinates(obj)>=4)
            obj=sh.polygons(sh.linearrings_from_rings(obj[closed])) if hasattr(sh,'linearrings_from_rings') else np.array([sh.Polygon(x.coords) for x in obj[closed]],object)
            gid=gid[closed]
            bad=~sh.is_valid(obj)
            if bad.any():
                obj[bad]=sh.make_valid(obj[bad])
        good=~sh.is_empty(obj)&np.isfinite(sh.length(obj))&(sh.length(obj)>.045)
        bb=sh.bounds(obj)
        good &= (np.abs(bb[:,[0,2]])<30000.).all(axis=1)&(np.abs(bb[:,[1,3]])<33000.).all(axis=1)
        obj,gid=obj[good],gid[good]
        codes=sh.to_wkb(obj,byte_order=1,output_dimension=2)
        offsets=np.r_[0,np.cumsum(list(map(len,codes)),dtype='int64')]
        data=np.frombuffer(b''.join(codes),dtype='u1')
        dst=INDEX/(layer+'.npz')
        with dst.with_suffix('.partial').open('wb') as out:
            np.savez_compressed(out,ids=gid,offsets=offsets,data=data)
        dst.with_suffix('.partial').replace(dst)
        stats=dict(input_objects=meta['features'],valid=len(obj),raw_coordinates=original,
                   coordinates=int(sh.get_num_coordinates(obj).sum()),bytes=dst.stat().st_size)
        print(layer,stats,round(time.monotonic()-start,1),'s',flush=True)
        summary[layer]=stats
        del codes,data,obj
    # Caractéristiques PVO et axe d'orientation pour différencier gauche et droite.
    pvo={}
    for src in sorted((ROOT/'Donnees'/'reseau').glob('pvo_*.geojson.gz')):
        data=json.loads(gzip.decompress(src.read_bytes()))
        for feature in data['features']:
            p=feature['properties']
            code=p.get('codetroncon')
            if not code:
                continue
            geom=sh.geometry.shape(feature['geometry'])
            if geom.geom_type!='LineString':
                geom=sh.line_merge(geom)
            if geom.geom_type!='LineString' or geom.length<.05:
                continue
            points=np.round(sh.get_coordinates(geom)-O,3)
            row={k:p.get(k) for k in ('largeurchaussee','largeurcirculeechaussee','nombrevoies',
                'largeurtrottoirgauche','largeurtrottoirdroit','revetementtrottoirgauche',
                'revetementtrottoirdroit','revetementchaussee','nbvoiescouloirbus','largeurcouloirbus')}
            row['xy']=points.tolist()
            pvo[code]=row
    print(len(pvo),'sections PVO',flush=True)
    pack=json.dumps(pvo,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    (INDEX/'pvo.json.gz').write_bytes(gzip.compress(pack,compresslevel=3,mtime=0))
    summary['pvo']=dict(valid=len(pvo))
    json_out(INDEX/'index.json',summary)


class Layer:
    def __init__(self,name):
        with np.load(INDEX/(name+'.npz'),allow_pickle=False) as ds:
            self.ids=ds['ids']
            offsets=ds['offsets']
            raw=ds['data'].tobytes()
            self.geom=sh.from_wkb([raw[a:b] for a,b in zip(offsets[:-1],offsets[1:])])
        self.tree=sh.STRtree(self.geom)

    def within(self,bounds):
        box=sh.box(*bounds)
        k=np.sort(self.tree.query(box,predicate='intersects'))
        if not len(k):
            return np.empty(0,dtype=object),np.empty(0,dtype='int32')
        objects=self.geom[k]
        local=sh.clip_by_rect(objects,*bounds)
        bad=~sh.is_valid(local)
        if bad.any():
            local[bad]=sh.intersection(objects[bad],box)
        parts,which=sh.get_parts(local,return_index=True)
        return parts,self.ids[k[which]]


@lru_cache(maxsize=42)
def read_pcrs(key):
    path=CACHE/'pcrs'/(key+'.npz')
    if not path.is_file():
        return np.empty(0,dtype=RECORD)
    with np.load(path,allow_pickle=False) as source:
        return source['pcrs']


def local_pcrs(bounds):
    xmin,ymin,xmax,ymax=np.asarray(bounds)+np.r_[O,O]+[-8,-8,8,8]
    pieces=[]
    for x in range(int(xmin//TILE),int(xmax//TILE)+1):
        for y in range(int(ymin//TILE),int(ymax//TILE)+1):
            values=read_pcrs(f'E{x*TILE}_N{y*TILE}')
            if not len(values):
                continue
            middle=values['ab'][:,:,:2].astype(float).mean(axis=1)/SCALE+O
            ok=((middle[:,0]>=xmin)&(middle[:,0]<=xmax)&(middle[:,1]>=ymin)&(middle[:,1]<=ymax))
            pieces.append(values[ok])
    return np.concatenate(pieces) if pieces else np.empty(0,dtype=RECORD)


def edge_lines(objects,ids,boundary=False):
    if not len(objects):
        return np.empty((0,2,2)),np.empty(0,int)
    if boundary:
        mask=sh.get_type_id(objects)==3
        objects,ids=objects[mask],ids[mask]
        objects=sh.get_exterior_ring(objects)
    xy,k=sh.get_coordinates(objects,return_index=True)
    ok=(k[1:]==k[:-1])&(np.linalg.norm(np.diff(xy,axis=0),axis=1)>.035)
    lines=np.stack([xy[:-1][ok],xy[1:][ok]],axis=1)
    return lines,ids[k[:-1][ok]]


class Material:
    def __init__(self):
        self.pvo=json.loads(gzip.decompress((INDEX/'pvo.json.gz').read_bytes()))
        self.blocks=Layer('fpcilot')
        self.borders=Layer('fpcbordchaussee')
        self.islands=Layer('fpcilotdirection')
        self.bridges=Layer('fpcpont')

    def find(self,r):
        return self.pvo.get(getattr(r,'pvo',None))


if __name__=='__main__':
    build()

