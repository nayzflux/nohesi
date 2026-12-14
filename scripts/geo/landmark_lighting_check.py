"""Audit an atlas-only rebake against the existing landmark catalogue.

python -B scripts/geo/landmark_lighting_check.py [--stage] [IDs...]
Only --stage writes the verified colour+mask packets to the offline cache.
Keeping both inputs allows a stale historical snapshot to fail explicitly
rather than silently replacing unrelated geometry or daylight colours.
"""
import argparse
import base64
import json
import struct
import zlib
from landmark_model import WORK,ROOT,DEFAULT,np,compile_model


def unpack(encoded):
    data=zlib.decompress(base64.b64decode(encoded))
    width,height=struct.unpack_from('<HH',data,4)
    start=len(data)-width*height
    return data[:start],np.frombuffer(data,'u1',width*height,start).reshape(height,width)


def compare(ident,before,after):
    a0,a=unpack(before)
    b0,b=unpack(after)
    if a0!=b0:raise ValueError(f'{ident}: geometry or UVs changed')
    if not np.array_equal(a&63,b&63):raise ValueError(f'{ident}: colours changed')
    indices=b&63
    if np.max(indices)>47:raise ValueError(f'{ident}: invalid colour index')
    active=b>=64
    tints=np.unique(indices[active])
    if not np.isin(tints,[0,6,25,26,27,30]).all():
        raise ValueError(f'{ident}: unexpected emissive palette slot {tints}')
    delta=(len(after)-len(before))*3//4
    print(f'{ident}: {np.count_nonzero(active):>7} active texels, {delta:+6} bytes',flush=True)
    return delta


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ids',type=int,nargs='*')
    parser.add_argument('--stage',action='store_true')
    args=parser.parse_args()
    file=(ROOT/'src/map/landmark.js').read_text(encoding='utf-8')
    data=json.loads(file.split('export default ')[1])
    ids=args.ids or DEFAULT
    total=0
    failed=[]
    for ident in ids:
        before=data[str(ident)]
        after=compile_model(ident)
        try:
            total+=compare(ident,before,after)
        except ValueError as exc:
            print(exc,flush=True)
            failed.append(ident)
            continue
        if args.stage:(WORK/f'{ident}.txt').write_text(after,encoding='ascii')
    if failed:raise ValueError(f'Confirm source changes before repacking: {failed}')
    print(f'{len(ids)} verified, change {total:+d} bytes')


if __name__=='__main__':main()
