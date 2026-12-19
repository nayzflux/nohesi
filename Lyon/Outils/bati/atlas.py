"""Associer les anneaux CityGML LOD2 à leurs coordonnées photo, sans rééchantillonnage."""
import argparse, mmap, re
from pathlib import Path
import numpy as np
from PIL import Image
from archives import FIRST,PHOTOS
from citydata import catalog,locate,atomic_json,CACHE
from shell import T, SURFACE,POLYGON,BLD
UV=re.compile(rb'<app:textureCoordinates ring="#([^"]+)">([^<]+)')
RING=re.compile(rb'<gml:LinearRing gml:id="([^"]+)">\s*<gml:posList>([^<]+)')
OUT=CACHE/'atlas'

def texture(data,name):
    i=data.find(b'/'+name.encode('utf8')+b'.jpg</app:imageURI>')
    if i<0:return {}
    j=data.find(b'</app:ParameterizedTexture>',i)
    if j<0:raise ValueError(name)
    return {m[1]:m[2] for m in UV.finditer(data,i,j)}

def shape(data,name,position,photo,geometry):
    end=data.find(b'</bldg:Building>',position)
    if end<position:raise ValueError(name)
    coords=texture(data,name)
    output={'gml_id':name,'jpeg':str(photo.relative_to(PHOTOS.parent.parent.parent).as_posix()),'walls':[],'roofs':[]}
    with Image.open(photo) as img:
        output['width_px'],output['height_px']=img.size
    for part in SURFACE.finditer(data,position,end):
        kind=part[1]
        if kind==b'Ground':continue
        group=output['walls' if kind==b'Wall' else 'roofs']
        for poly in POLYGON.finditer(part[2]):
            boundary=[]
            for ring in RING.finditer(poly[1]):
                uv=np.fromstring(coords.get(ring[1],b'').decode(),sep=' ').reshape(-1,2)
                row=dict(ring_id=ring[1].decode(),uv=uv.tolist())
                if geometry:
                    xyz=np.fromstring(ring[2].decode(),sep=' ').reshape(-1,3)
                    xyz[:,0],xyz[:,1]=T.transform(xyz[:,0],xyz[:,1])
                    row['xyz']=np.round(xyz,5).tolist()
                boundary.append(row)
            group.append(dict(surface_id=len(group),rings=boundary))
    return output

def export(names):
    OUT.mkdir(exist_ok=True,parents=True)
    cat=catalog()
    for uid in sorted({s[:5] for s in names}):
        with locate(cat[uid]).open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
            for name in sorted(s for s in names if s.startswith(uid)):
                photo=PHOTOS/uid/(name+'.jpg')
                if not photo.exists():continue
                position=data.find(b'<bldg:Building gml:id="'+name.encode('utf8')+b'">')
                if position<0:continue
                out=shape(data,name,position,photo,True)
                atomic_json(OUT/(name+'.json'),out)
                ok=sum(1 for f in out['walls'] if f['rings'] and len(f['rings'][0]['uv'])==len(f['rings'][0]['xyz']))
                print(name,len(out['walls']),ok,flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('names',nargs='*')
    args=a.parse_args()
    export(args.names or FIRST)

