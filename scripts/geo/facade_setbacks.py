"""Compact, qualified wall-plane setbacks. Raw survey stays on the build PC.

Rebuild after mesh_recess.py. Only recesses are applied. A projection out
towards the street would also need evidence for the space under the eave
and for roadside opacities unseen in these two surveys.
"""
import base64
from collections import Counter
import json
import pickle
import zlib

from facade_images import MESH, ROOT, WORK, walls
from facade_frames import frame, frames


def table(path):
    return pickle.loads(path.read_bytes()) if path.is_file() else {}


def export():
    result={}
    totals=Counter()
    region=WORK.parent/'municipal'
    if not (region/'facts.pkl').exists():
        raise FileNotFoundError('Build municipal_images.py and the matching wall frames first')
    keys,_=table(region/'facts.pkl')
    for tile_key in sorted(keys):
        path=region/'survey'/f'{tile_key}.pkl'
        offsets=table(MESH.parent/'recess'/path.name)
        newer=table(region/'recess'/path.name)
        if not (offsets or newer):
            continue
        slopes=table(MESH.parent/'slopes'/path.name)
        for key in newer:
            slopes.pop(key,None)
        slopes.update(table(region/'slopes'/path.name))
        offsets.update(newer)
        out=[]
        tile=table(path)
        exact=frames(tile,region/'frames')
        for key,building,wall in walls(tile):
            if key not in offsets:
                continue
            wall=frame(exact,key,wall)
            if not wall:
                totals['retired']+=1
                continue
            offset,quality=offsets[key]
            totals['measured']+=1
            if (not .103<=offset<=1.18 or quality<159 or wall['width']<max(2.8,offset*5)
                    or wall['top']-wall['base']<3.15):
                continue
            model=key[1] | (int(key[0]=='footprints')<<24)
            out.append([model,len(building['walls']),key[2],round(wall['width']*20),
                        round(offset*100)*wall['facing'],quality])
            if key in slopes:
                slope=slopes[key]
                if abs(slope)<.053 and offset-abs(slope)*wall['width']*.5>.064:
                    out[-1].append(round(1e4*slope)*wall['facing'])
                    totals['sloping']+=1
            totals[key[0]]+=1
            totals['regional']+=int(key in newer)
            totals['cm']+=round(offset*100)
        if out:
            body=json.dumps(out,separators=(',',':')).encode()
            result[path.stem]=base64.b64encode(zlib.compress(body,9)).decode()
    if not result:
        raise ValueError('Missing depth and PCRS alignments')
    text=('// Domain: individual measured wall setbacks (cm). Métropole de Lyon, Licence Ouverte.\n'
          '// Rebuild with scripts/geo/facade_setbacks.py.\nexport default '
          +json.dumps(result,separators=(',\n',':'))+'\n')
    output=ROOT/'src/map/recess.js'
    output.write_text(text,encoding='utf8',newline='\n')
    print(dict(totals),len(result),'tiles',output.stat().st_size,'bytes')


if __name__=='__main__':
    export()
