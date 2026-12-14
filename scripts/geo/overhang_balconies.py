"""Short repeated private decks on rectified 2023 CityGML facades."""
import base64
import json
import pickle
import struct
import sys
import zlib
from collections import Counter

from facade_common import WORK, ROOT
from overhang_sources import CACHE
from facade_frames import transform,frame,frames
from mesh_tiles import CACHE as MESH
sys.path.insert(0,str(ROOT/'scripts'))
from roof_source import source, np, cv

MUNICIPAL = WORK.parent/'municipal'
SCALE = 12


def openings(encoded,needed):
    """Read the actual distributed measurements, including all existing slabs."""
    data = zlib.decompress(base64.b64decode(encoded))
    version,count = struct.unpack_from('<BH',data)
    if version!=5:
        raise ValueError('Check aperture schema')
    p = 3
    for building in range(count):
        i,n,walls = struct.unpack_from('<IHH',data,p)
        p+=8
        for wall in range(walls):
            slot,width,base,height,flags,rows = struct.unpack_from('<HHhH6xBB',data,p)
            p+=16
            k = ('models',i,slot)
            use = k in needed and rows>=2 and height>75
            windows = []
            for row in range(rows):
                y,number = struct.unpack_from('<HB',data,p)
                p+=3
                if use:
                    x = 0
                    for j in range(p,p+number*9,9):
                        dx,dy,w,h,code = struct.unpack_from('<HBBBB',data,j)
                        x+=dx
                        windows.append((x*.05,(y+dy)*.05,w*.05,h*.05,code))
                p+=number*9
            p+=1+4*data[p]
            slabs = data[p]
            p+=1
            # 2018 imagery can qualify only if the 2023 photomesh was
            # already registered there by the multi-bay detector.
            if use and (flags&64 or slabs):
                existing = [(x*.05,(y&16383)*.05,w*.05)
                            for x,y,w,d in struct.iter_unpack('<HHHB',data[p:p+7*slabs])]
                yield k,n,width,base,1 if flags&128 else -1,windows,existing
            p+=7*slabs
    if p!=len(data):
        raise ValueError('Bad aperture data length')


def crests(png,delta,along,altitude):
    mm = cv.imdecode(np.frombuffer(png,np.uint8),-1)
    if mm.shape[0]<72 or mm.shape[1]<40:
        return
    # Compare against both storeys, cancelling a tilted plane and any
    # uniform offset from the CityGML roof outline.
    seen = (mm>0).astype('f')
    count = cv.blur(seen,(5,3))
    z = cv.blur((mm.astype('f')-32768)*seen,(5,3))*.001/np.maximum(count,.01)
    step = 15
    high,mid,low = z[:-30],z[15:-15],z[30:]
    valid = (count[:-30]>.66)&(count[15:-15]>.74)&(count[30:]>.66)
    diff = mid-(high+low)*.5
    mask = valid&(diff>.31)&(mid>np.maximum(high,low)+.22)
    if not mask.any():
        return
    blobs = cv.morphologyEx(mask.astype('uint8'),cv.MORPH_CLOSE,np.ones((2,4),'uint8'))
    blobs = cv.erode(blobs,np.ones((1,10),'uint8'))
    _,_,boxes,_ = cv.connectedComponentsWithStats(blobs)
    for left,top,w,h,area in boxes[1:]:
        if not (8<=w<=30 and h<=19 and area>=13):
            continue
        a,b = left-5,left+w+4
        if a<5 or b>mm.shape[1]-5:
            continue
        levels = np.where(mask[top:top+h,a:b],diff[top:top+h,a:b],0)
        strength = levels.sum(1)
        if not strength.max():
            continue
        peak = int(np.flatnonzero(strength>=.97*strength.max())[-1])
        band = levels[max(0,peak-2):peak+3].max(0)
        good = band>0
        if good.mean()<.83:
            continue
        d = float(np.median(band[good]))
        if not .48<=d<=1.35 or np.median(np.abs(band[good]-d))>.15:
            continue
        # A cropped continuous ledge with a blind spot is not a balcony.
        # Require a return towards the wall on BOTH flanks.
        r = top+peak
        if not all(((diff[r,l:l+5]<d*.55)&valid[r,l:l+5]).sum()>=3 for l in [a-5,b]):
            continue
        x = ((a+b)/(2*SCALE)-delta)/along
        y = altitude-(r+step+.5)/SCALE
        yield x,y,(b-a)/SCALE/along,d


def find(features,windows,existing,width,street,roof,stats):
    result = []
    for x,y,w,d in features:
        stats['crests']+=1
        if min(x,width-x)<w/2+.38 or not street+2.92<=y<=min(47.8,roof-3):
            continue
        bays = [bay for bay in windows if abs(bay[0]-x)<(bay[2]+w)/2+.04]
        doors = [s for u,s,b,h,code in bays if not (code&131) and h>=1.55
                 and abs(u-x)<.25*w and abs(u-x)+b*.5<w*.5+.08 and -.12<s-y<.90]
        if len(doors)!=1:
            continue
        y = min(y+.12,doors[0]-.065)
        if any(s+.02<y and s+h>y-.21 for u,s,b,h,code in bays):
            continue
        if any(abs(u-x)<(b+w)/2+.32 and abs(s-y)<1.50 for u,s,b,*rest in existing+result):
            continue
        result.append((x,y,w,d))
    stats['single']+=len(result)
    # Never infer an extra storey. Require a second independent projection
    # with a tall, measured opening in the same bay.
    pairs = [(x,y,w,d) for x,y,w,d in result if any(
        (abs(u-x)<.32 and 2.45<abs(s-y)<4.60 and abs(a-d)<.25 and abs(b-w)<.62)
        or (abs(s-y)<.21 and (w+b)*.5+.45<abs(u-x)<7.5 and abs(a-d)<.14 and abs(b-w)<.48)
        for u,s,b,a in result)]
    return pairs if len(existing)+len(pairs)<=16 else []


def main():
    stats = Counter()
    result = {}
    for key,encoded in source('apertures').items():
        samples = {}
        for folder in [MESH,MUNICIPAL]:
            path = folder/'depth'/f'{key}.pkl'
            if path.exists():
                samples.update(pickle.loads(path.read_bytes()))
        if not samples:
            continue
        seen = list(openings(encoded,samples))
        if not seen:
            continue
        raw = pickle.loads((MUNICIPAL/'survey'/f'{key}.pkl').read_bytes())
        index = frames(raw,MUNICIPAL/'frames')
        models = {b['id']:b['walls'] for b in raw['models']}
        for k,n,width,base,side,windows,existing in seen:
            _,i,slot = k
            if len(models.get(i,[]))!=n or not samples[k]:
                continue
            old = models[i][slot]
            wall = frame(index,k,old)
            if not wall or abs(wall['width']-.05*width)>.03 or wall['facing']!=side:
                continue
            stats['walls']+=1
            delta,along,_ = transform(old,wall)
            features = crests(samples[k],delta,along,old['top']-.1*base)
            hits = find(features,windows,existing,wall['width'],wall['street']-.1*base,wall['top']-.1*base,stats)
            if hits:
                stats['facades']+=1
                stats['balconies']+=len(hits)
                result.setdefault(key,[]).append([i,n,slot,width,base,side,
                    [[round(v*100) for v in group] for group in hits]])
    print(stats)
    (CACHE/'balconies.json').write_text(json.dumps(result,separators=(',',':')))
    (CACHE/'balconies-audit.json').write_text(json.dumps(stats))


if __name__=='__main__':
    main()
