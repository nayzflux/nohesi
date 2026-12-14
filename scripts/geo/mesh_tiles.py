"""Read the public 2023 photomesh from the Métropole de Lyon (Licence Ouverte 2.0).

https://www.data.gouv.fr/datasets/photomaillage-3d-de-la-metropole-de-lyon
https://geodesie.ign.fr/grilles-de-conversion (IGN, RAF20)
A small purpose-built reader for this dataset's b3dm + binary glTF 1 layout.
Never contact the service without --fetch. Everything is cached on LYON_MESH.
"""
from email.utils import parsedate_to_datetime
from functools import lru_cache
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import struct
import sys
import time

from facade_common import ROOT, WORK

sys.path[:0] = [str(ROOT / '.geo/lib'), str(WORK.parent / 'ortho/lib')]
import cv2
import numpy as np
from pyproj import Transformer
import requests

CACHE = Path(os.environ.get('LYON_MESH', 'F:/lyon-work/mesh-2023'))
URL = 'https://data.grandlyon.com/files/grandlyon/2023/mesh/'
RAF = 'https://www.ign.fr/publications-de-l-ign/Geodesie/RAF20.tac'
RAF_HASH = '4196c68d1a5789c04f2ee104417462bcd5c3c70d83c9a64ca68467424e8c38ea'
LIMIT = 40_000_000_000


class BudgetExhausted(RuntimeError):
    """The next complete public leaf would exceed the offline survey budget."""


def retry_wait(value, attempt):
    # A public server's Retry-After wins over the local backoff. Never
    # shorten a long wait. Stop cleanly instead of retrying too early.
    wait = (30,90,300,900)[min(attempt,3)]
    if value:
        try:
            delay = int(value) if value.isdigit() else parsedate_to_datetime(value).timestamp()-time.time()
            wait = max(wait,delay)
        except (ValueError,TypeError,OverflowError):
            pass
    if wait>3600:
        raise RuntimeError('Source unavailable for over an hour. Resume the survey later.')
    return wait


class Store:
    def __init__(self, path=CACHE, fetch=False, requests_limit=150):
        self.path = Path(path)
        self.fetch = fetch
        self.limit = requests_limit
        self.interval = .25
        self.max_download = LIMIT-500_000_000
        self.calls = self.downloaded = 0
        self.last = 0.
        self.session = requests.Session()
        # Offline review may run repeatedly while further areas are being
        # populated. It cannot consume download budget or write new leaves.
        self.size = (sum(p.stat().st_size for p in self.path.rglob('*')
                         if p.is_file() and p.parent.name!='walls') if fetch else 0)

    def read(self, name, *, persist=True):
        """Only a one-pass wall stream may request a transient mesh leaf.

        A temporary response has the same source, transport checks, request
        limits and byte budget. It consumes no disk allocation. Index files
        are always persistent so the survey remains reproducible offline.
        """
        if not re.fullmatch(r'root\.json|RAF20\.tac|pyramid/tileset\.json|Tile-[\d-]+/(?:tileset\.json|[mu]-\d+\.b3dm)', name):
            raise ValueError(f'Unexpected tile path: {name}')
        if not persist and not name.endswith('.b3dm'):
            raise ValueError('Only mesh leaves may be transient')
        file = self.path / name
        if file.is_file():
            return file.read_bytes()
        if not self.fetch:
            raise FileNotFoundError(file)
        url = RAF if name=='RAF20.tac' else URL+('tileset.json' if name=='root.json' else name)
        attempts = 3 if persist else 5
        for attempt in range(attempts):
            if self.calls >= self.limit:
                raise BudgetExhausted(f'Request budget of {self.limit} reached')
            self.calls += 1
            time.sleep(max(0., self.last+self.interval-time.monotonic()))
            # A second reader (landmark processing) can have populated the
            # shared cache while this session was waiting for its rate slot.
            if file.is_file():
                self.calls -= 1
                return file.read_bytes()
            self.last = time.monotonic()
            try:
                with self.session.get(url, timeout=(10,60), stream=True) as resp:
                    if resp.status_code in (429,500,502,503,504):
                        if persist or attempt+1==attempts:
                            raise RuntimeError(f'Service busy ({resp.status_code}), retry later')
                        delay=retry_wait(resp.headers.get('Retry-After'),attempt)
                        print(f'Source busy ({resp.status_code}), retry in {delay:.0f}s',flush=True)
                        resp.close()
                        time.sleep(delay)
                        continue
                    resp.raise_for_status()
                    limit = min(32_000_000, self.max_download - self.downloaded)
                    if persist:
                        limit = min(limit, LIMIT - self.size - 500_000_000)
                    if limit <= 0 or int(resp.headers.get('Content-Length',0))>limit:
                        raise BudgetExhausted('Refusing to exceed cache budget')
                    raw = bytearray()
                    for block in resp.iter_content(65536):
                        raw.extend(block)
                        if len(raw)>limit: raise BudgetExhausted('Source exceeds budget')
                    break
            except (requests.Timeout, requests.ConnectionError, requests.exceptions.ChunkedEncodingError):
                if attempt+1==attempts: raise
                time.sleep(2**(attempt+1) if persist else retry_wait(None,attempt))
        if name.endswith('.json'):
            json.loads(raw)
        if name.endswith('.b3dm'):
            if raw[:4]!=b'b3dm' or struct.unpack_from('<I',raw,8)[0]!=len(raw):
                raise ValueError(f'Invalid mesh {name}')
        if name=='RAF20.tac' and sha256(raw).hexdigest()!=RAF_HASH:
            raise ValueError('Unexpected RAF20')
        if not persist:
            self.downloaded += len(raw)
            return bytes(raw)
        file.parent.mkdir(parents=True,exist_ok=True)
        tmp = file.with_suffix(file.suffix+f'.{os.getpid()}.part')
        tmp.write_bytes(raw)
        tmp.replace(file)
        self.downloaded += len(raw)
        self.size += len(raw)
        return bytes(raw)


class Frame:
    def __init__(self, raw):
        if sha256(raw).hexdigest()!=RAF_HASH:
            raise ValueError('Unexpected RAF20 grid')
        header, body = raw.split(b'\n',1)
        west,east,south,north,dx,dy = map(float, header.split()[:6])
        self.origin = west,north
        self.step = dx,dy
        self.grid = np.fromstring(body.decode('ascii'),sep=' ')[::2].reshape(
            round((north-south)/dy)+1,round((east-west)/dx)+1)
        self.transform = Transformer.from_crs(4978,4979,always_xy=True)

    def geoid(self, lon, lat):
        # IGN TAC format 2, rows north to south, columns west to east.
        u,v = (lon-self.origin[0])/self.step[0],(self.origin[1]-lat)/self.step[1]
        i,j = np.floor(u).astype(int),np.floor(v).astype(int)
        fx,fy = u-i,v-j
        a = self.grid
        return ((1-fy)*((1-fx)*a[j,i]+fx*a[j,i+1])+
                fy*((1-fx)*a[j+1,i]+fx*a[j+1,i+1]))

    def local(self, ecef):
        lon,lat,h = self.transform.transform(*ecef.T)
        return np.column_stack(((lon-4.83365)*77800,h-self.geoid(lon,lat),(45.7578-lat)*111140))


def decode(raw, frame):
    """The root Y_UP_Transform cancels the 3D Tiles glTF→Z-up conversion.
    Vertex coordinates are ECEF offsets from CESIUM_RTC. Preserve float64.
    All texture coordinates are glTF UVs (origin at the top left)."""
    magic,version,length,ft,fb,bt,bb = struct.unpack_from('<4s6I',raw)
    if (magic,version,length)!=(b'b3dm',1,len(raw)): raise ValueError('Bad b3dm')
    p = 28+ft+fb+bt+bb
    magic,version,size,n,kind = struct.unpack_from('<4s4I',raw,p)
    if (magic,version,kind)!=(b'glTF',1,0) or p+size>length: raise ValueError('Bad binary glTF')
    doc = json.loads(raw[p+20:p+20+n].rstrip(b'\0 '))
    buf = memoryview(raw)[p+20+n:p+size]
    rtc = np.asarray(doc['extensions']['CESIUM_RTC']['center'],float)
    identity = np.eye(4).ravel().tolist()
    y_up = [1,0,0,0,0,0,-1,0,0,1,0,0,0,0,0,1]
    if any(node.get('matrix',identity) not in [identity,y_up] for node in doc['nodes'].values()):
        raise ValueError('Unsupported local transformation')

    def view(key):
        v = doc['bufferViews'][key]
        start = v.get('byteOffset',0)
        return buf[start:start+v['byteLength']]

    def array(key):
        spec = doc['accessors'][key]
        dtype = np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[spec['componentType']])
        dim = {'SCALAR':1,'VEC2':2,'VEC3':3}[spec['type']]
        stride = spec.get('byteStride') or dim*dtype.itemsize
        return np.ndarray((spec['count'],dim),dtype,view(spec['bufferView']),
                          offset=spec.get('byteOffset',0),strides=(stride,dtype.itemsize))

    parts=[]
    for mesh in doc['meshes'].values():
        for prim in mesh['primitives']:
            if prim.get('mode',4)!=4: raise ValueError('Not triangles')
            attrs = prim['attributes']
            points = frame.local(array(attrs['POSITION']) + rtc)
            tri = array(prim['indices']).reshape(-1,3)
            uv = array(attrs['TEXCOORD_0'])
            tex = doc['materials'][prim['material']]['values']['diffuse']
            source = doc['images'][doc['textures'][tex]['source']]['extensions']['KHR_binary_glTF']
            jpeg = np.frombuffer(view(source['bufferView']),np.uint8)
            image = cv2.imdecode(jpeg,cv2.IMREAD_COLOR)
            if image is None: raise ValueError('Unreadable texture')
            parts.append((points,tri,uv,image))
    return parts


def leaves(node):
    if node.get('children'):
        for child in node['children']: yield from leaves(child)
    else:
        yield node


def box(node):
    west,south,east,north,bottom,top=node['boundingVolume']['region']
    return ((math.degrees(west)-4.83365)*77800,(45.7578-math.degrees(north))*111140,
            (math.degrees(east)-4.83365)*77800,(45.7578-math.degrees(south))*111140,bottom,top)


def uncertain_span(x, z, dx, dz, facing, extent, distances):
    """Conservative along-wall span of an absent leaf inside the viewing slab."""
    a,b,c,d=extent
    corners=[((u-x)*dx+(v-z)*dz, (v-z)*dx-(u-x)*dz)
             for u,v in ((a,b),(a,d),(c,d),(c,b))]
    low,high=distances[0]-.2,distances[1]+.2
    clipped=[]
    for (u,p),(v,q) in zip(corners,corners[1:]+corners[:1]):
        if low<=p<=high:
            clipped.append((u,p))
        for bound in (low,high):
            if min(p,q)<bound<max(p,q):
                clipped.append((u+(v-u)*(bound-p)/(q-p),bound))
    if not clipped:
        return None
    return (min(u for u,_ in clipped)-.2,max(u for u,_ in clipped)+.2,
            max(t*facing for _,t in clipped)+.2)


class MeshCity:
    def __init__(self,cache=CACHE,fetch=False,requests_limit=150):
        self.store = Store(cache,fetch,requests_limit)
        self.frame = Frame(self.store.read('RAF20.tac'))
        if json.loads(self.store.read('root.json'))['root']['content']['uri']!='pyramid/tileset.json':
            raise ValueError('Unexpected pyramid')
        root = json.loads(self.store.read('pyramid/tileset.json'))['root']
        self.index={}
        for leaf in leaves(root):
            name=leaf['content']['uri'].removeprefix('../')
            a,b,c,d,_,_=box(leaf)
            for x in range(math.floor(a/128),math.floor(c/128)+1):
                for z in range(math.floor(b/128),math.floor(d/128)+1):
                    self.index.setdefault((x,z),{})[name]=(a,b,c,d)

    @lru_cache(maxsize=64)
    def sector(self,name):
        root=json.loads(self.store.read(name))['root']
        return [(name.split('/')[0]+'/'+t['content']['uri'],box(t)) for t in leaves(root)]

    @lru_cache(maxsize=72)
    def parts(self,name):
        return decode(self.store.read(name),self.frame)

    def candidates(self,origin,direction,width,base,top,facing=0,reach=.9,holes=None):
        x,z=origin
        dx,dz=direction
        # Reject obstructions in the near foreground. A building across
        # the street beyond this range isn't part of the target facade.
        near = max(reach,5.)
        distances = [-reach,near] if facing>0 else [-near,reach] if facing<0 else [-near,near]
        corners = [(x+dx*t-dz*d,z+dz*t+dx*d) for t in (0,width) for d in distances]
        l,n = np.min(corners,axis=0)-.2
        r,s = np.max(corners,axis=0)+.2
        geoid = self.frame.geoid(4.83365+x/77800,45.7578-z/111140)
        sectors={}
        for i in range(math.floor(l/128),math.floor(r/128)+1):
            for j in range(math.floor(n/128),math.floor(s/128)+1):
                sectors.update(self.index.get((i,j),{}))
        for name,(a,b,c,d) in sorted(sectors.items()):
            if c<l or a>r or d<n or b>s: continue
            if holes is not None and not (self.store.path/name).is_file():
                span=uncertain_span(x,z,dx,dz,facing,(a,b,c,d),distances)
                if span: holes.append((*span,base,top))
                continue
            for key,(a,b,c,d,y0,y1) in self.sector(name):
                if c<l or a>r or d<n or b>s or y0>top+geoid+1 or y1<base+geoid-1: continue
                q = [(u-x,v-z) for u in (a,c) for v in (b,d)]
                across = [dz*-u+dx*v for u,v in q]
                along = [dx*u+dz*v for u,v in q]
                if max(across)<distances[0]-.2 or min(across)>distances[1]+.2: continue
                if max(along)<-.2 or min(along)>width+.2: continue
                if holes is not None and not (self.store.path/key).is_file():
                    span=uncertain_span(x,z,dx,dz,facing,(a,b,c,d),distances)
                    if span: holes.append((*span,y0-geoid-1,y1-geoid+1))
                    continue
                yield key
