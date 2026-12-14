"""Read the 10 cm overview of Lyon's 2023 5 cm orthophoto, offline after --fetch.

https://www.data.gouv.fr/datasets/orthophotographie-2023-de-la-metropole-de-lyon
Métropole de Lyon / CRAIG, Licence Ouverte 2.0. No imagery in the game bundle.
Python dependencies: requests, numpy, pyproj and opencv-python-headless 4.12.
"""
import argparse
import math
import struct
import sys
import time
from pathlib import Path

cache = Path('F:/lyon-work/ortho')
sys.path[:0] = ['.geo/lib', str(cache / 'lib')]
import cv2 as cv
import numpy as np
from pyproj import Transformer
import requests

URL = 'https://data.grandlyon.com/files/grandlyon/imagerie/ortho2023/ortho/tiff/Vue_ensemble_5cm_CC46/Ortho2023_Dalle_unique_5cm_CC46.tiff'
ETAG = '"67d7e36e-a56017d3a"'
size = 44392611130
session = requests.Session()
forward = Transformer.from_crs(4326,3946,always_xy=True)
reverse = Transformer.from_crs(3946,4326,always_xy=True)


def chunk(start, length, fetch):
    path = cache / f'{start}-{length}.bin'
    if path.exists() and path.stat().st_size==length:
        return path.read_bytes()
    if not fetch:
        raise FileNotFoundError(path)
    used = sum(p.stat().st_size for p in cache.rglob('*') if p.is_file())
    if used + length > 19_900_000_000 or length > 32_000_000:
        raise ValueError('Refusing to exceed cache limits')
    end = start+length-1
    for attempt in range(4):
        try:
            with session.get(URL, headers={'Range':f'bytes={start}-{end}','If-Match':ETAG},
                             timeout=(10,60), stream=True) as resp:
                resp.raise_for_status()
                if resp.status_code!=206 or resp.headers.get('Content-Range')!=f'bytes {start}-{end}/{size}':
                    raise ValueError('Server or survey changed')
                data = resp.raw.read(length)
                if len(data)!=length:
                    raise IOError('short read')
                path.write_bytes(data)
                return data
        except (requests.RequestException, IOError):
            if attempt==3: raise
            time.sleep(2**(attempt+1))


class Survey:
    def __init__(self, fetch):
        # This specific BigTIFF has JPEG image blocks followed by masks.
        # Read only offset/count tables and contiguous runs within a row.
        h = chunk(0, 32768, fetch)
        if h[:4]!=b'II+\x00': raise ValueError('Wrong COG')
        p = struct.unpack_from('<Q',h,8)[0]
        self.fetch = fetch
        while p:
            count = struct.unpack_from('<Q',h,p)[0]
            tags = {k:(n,v) for k,t,n,v in struct.iter_unpack('<HHQQ',h[p+8:p+8+20*count])}
            p = struct.unpack_from('<Q',h,p+8+20*count)[0]
            if 33922 in tags:
                self.e,self.n = struct.unpack_from('<dd',h,tags[33922][1]+24)
                original = tags[256][1]
            if tags[256][1]*2 == original and 347 in tags:
                break
        assert tags[322][1]==tags[323][1]==512 and tags[259][1]==7
        self.columns = math.ceil(tags[256][1]/512)
        length, start = tags[347]
        self.table = h[start:start+length-2]
        total, offset = tags[324]
        self.offset = np.frombuffer(chunk(offset,8*total,fetch),'<u8').reshape(-1,self.columns)
        self.length = np.frombuffer(chunk(tags[325][1],4*total,fetch),'<u4').reshape(-1,self.columns)
        # Entire playable rectangle incl. the CC46 rotation.
        corners = [forward.transform(4.83365+x/77800,45.7578-z/111140)
                   for x in (-5760,7200) for z in (-5760,7680)]
        cols,rows = zip(*[(math.floor((e-self.e)/51.2),math.floor((self.n-n)/51.2)) for e,n in corners])
        self.left,self.right = min(cols),max(cols)
        self.rows = sorted(range(min(rows),max(rows)+1),
                           key=lambda y:abs(y-(self.n-forward.transform(4.83365,45.7578)[1])/51.2))

    def region(self,row):
        offset = int(self.offset[row,self.left])
        end = int(self.offset[row,self.right])+int(self.length[row,self.right])
        return offset,end-offset

    def read(self,row):
        return chunk(*self.region(row),self.fetch)


def roads(survey):
    data = np.fromfile('.geo/ortho-roads.bin','<f4').reshape(-1,5)
    x,z = data[:,:4].astype('d').reshape(-1,2).T
    e,n = forward.transform(4.83365+x/77800,45.7578-z/111140)
    data[:,:4] = np.column_stack(((e-survey.e)*10,(survey.n-n)*10)).reshape(-1,4)
    data[:,4] *= 20
    return np.rint(data).astype('i')


def bands(image, mask):
    # Local brightness compensates for cast shadows. Width is measured
    # across the outer pixel centres, so allow one pixel on either side.
    bg = cv.blur(image,(21,21))
    ink = cv.compare(cv.subtract(image,bg),23,cv.CMP_GT)
    ink &= mask
    ink = cv.morphologyEx(ink,cv.MORPH_OPEN, np.ones((2,2),'u1'))
    contours,_ = cv.findContours(ink, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)
    for c in contours:
        area = cv.contourArea(c)
        if not 40<=area<=410: continue
        (x,y),(w,h),angle = cv.minAreaRect(c)
        if h>w: w,h,angle=h,w,angle+90
        if not (21<=w<=72 and 2.3<=h<=7.0 and area>.575*w*h): continue
        # The 2x2 opening shifted by one pixel. Return pixel-centre coords.
        yield x-.5,y-.5,w+1,h+1,math.radians(angle),area/(w*h)


def extract(survey,rows):
    import collections
    from concurrent.futures import ThreadPoolExecutor
    cv.setNumThreads(1)
    lines = roads(survey)
    # Chunk boundaries must not split a stripe. Each centre is owned by a
    # single block, with a 5 m halo from its four neighbours.
    halo = 50
    pool = ThreadPoolExecutor(max_workers=4)
    slots = collections.OrderedDict()

    def tile(key):
        r,c = key
        a = int(survey.offset[r,c])-survey.region(r)[0]
        b = a+int(survey.length[r,c])
        buf = survey.table + slots[r][a+2:b]
        image = cv.imdecode(np.frombuffer(buf,np.uint8),cv.IMREAD_GRAYSCALE)
        if image is None or image.shape!=(512,512):
            raise ValueError(f'Bad JPEG {key}')
        return image

    def detect(item):
        row,col,draw = item
        x0,y0 = col*512,row*512
        mask = np.zeros((1024+2*halo,)*2,np.uint8)
        for x,z,u,v,d in draw.tolist():
            cv.line(mask,(x-x0+halo,z-y0+halo),(u-x0+halo,v-y0+halo),255,d)
        if not cv.countNonZero(mask): return []
        pixels = np.zeros_like(mask)
        for i in range(-1,3):
            for j in range(-1,3):
                if row+i not in slots or not survey.left<=col+j<=survey.right: continue
                x,y = halo+j*512,halo+i*512
                left,top = max(x,0),max(y,0)
                region = pixels[top:y+512,left:x+512]
                h,w = region.shape
                if not cv.countNonZero(mask[top:y+512,left:x+512]): continue
                region[:] = tile((row+i,col+j))[top-y:top-y+h,left-x:left-x+w]
        return [(x+x0-halo,y+y0-halo,w,h,a,f) for x,y,w,h,a,f in bands(pixels,mask)
                if halo<=x<1024+halo and halo<=y<1024+halo]

    t = time.monotonic()
    hits = []
    first,last = min(rows),max(rows)
    y0 = np.minimum(lines[:,1],lines[:,3])-lines[:,4]//2
    y1 = np.maximum(lines[:,1],lines[:,3])+lines[:,4]//2
    for r in range(first,last+1,2):
        for old in list(slots):
            if old<r-1: del slots[old]
        for j in range(max(first,r-1),min(last,r+2)+1):
            if j not in slots: slots[j] = survey.read(j)
        local = lines[(y0<=(r+2)*512+halo)&(y1>=r*512-halo)]
        x0 = np.minimum(local[:,0],local[:,2])-local[:,4]//2
        x1 = np.maximum(local[:,0],local[:,2])+local[:,4]//2
        jobs = ((r,c,local[(x0<=(c+2)*512+halo)&(x1>=c*512-halo)])
                for c in range(survey.left,survey.right+1,2))
        for matches in pool.map(detect,jobs):
            hits.extend(matches)
        if (r-first)%10==0 or r>=last-1:
            print(r,last,len(hits),round(time.monotonic()-t,1),flush=True)
    pool.shutdown()
    # Local convergence of CC46 differs from game north. Project both ends.
    x,y,w,h,a,f = np.asarray(hits).T
    def project(x,y):
        lon,lat = reverse.transform(survey.e+x/10,survey.n-y/10)
        return (lon-4.83365)*77800,(45.7578-lat)*111140
    u,v = project(x,y)
    p,q = project(x+w*np.cos(a),y+w*np.sin(a))
    np.column_stack([u,v,p-u,q-v,h/10,f]).astype('<f4').tofile('.geo/ortho-bands.bin')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    parser.add_argument('--rows',type=int)
    parser.add_argument('--extract',action='store_true')
    args = parser.parse_args()
    if args.rows is not None and (args.extract or args.rows<1):
        parser.error('--rows is only for a download probe, not a partial city build')
    if args.fetch: cache.mkdir(exist_ok=True,parents=True)
    survey = Survey(args.fetch)
    rows = survey.rows[:args.rows]
    total = sum(survey.region(r)[1] for r in rows)
    print(survey.left,survey.right,len(rows),f'{total/1e6:.1f} MB',flush=True)
    if args.extract: sys.exit(extract(survey,rows))
    t = time.monotonic()
    size_read = 0
    for i,r in enumerate(rows):
        size_read += len(survey.read(r))
        if i%10==0 or i==len(rows)-1:
            print(i+1,r,round(size_read/1e6),round(time.monotonic()-t,1),flush=True)
