"""Final LiDAR pass over remaining hard roofs. Run after roof-wings.py and
the volume survey. Never replaces an accepted fit or a stepped building."""
import argparse
from collections import Counter
import gzip
import json
import pickle
import struct
import time

from roof_source import WORK, block, cv, footprint_key, np, source
from roof_multi import measure
from volumes import datum_lookup


def inventory(tiles):
    volumes = source('volumes')
    result, stats = [], Counter()
    for key in sorted(tiles):
        path = f'{key}.pkl.gz'
        _, roofs = pickle.loads(gzip.decompress((WORK/'blocks'/path).read_bytes()))
        if not roofs:
            continue
        wings, offsets = pickle.loads(gzip.decompress((WORK/'wings'/path).read_bytes()))
        levels = block(volumes,key)
        for h, style, pitched, rings, name, *extra in block(tiles,key)[3]:
            handle = footprint_key(rings)
            if name or handle not in roofs or handle in wings or handle in offsets:
                continue
            common, angle, form, _ = roofs[handle]
            if form is not None:
                continue
            if str(handle) in levels:
                stats['volumes'] += 1
                continue
            if h<37 or (extra and extra[0]):
                stats['low/raised'] += 1
                continue
            area = cv.contourArea(np.asarray(rings[0],'f').reshape(-1,2))/100
            if area<45 or area>13500 or sum(map(len,rings))>192:
                stats['discarded'] += 1
                continue
            result.append((key,handle,h,style,pitched,rings,common,angle))
            stats['candidates'] += 1
            if len(rings[0])>8:
                stats['complex'] += 1
            if area>=450:
                stats['large'] += 1
            if common[1]&3==1:
                stats['clay'] += 1
    print(stats,flush=True)
    return result


def encode(height, contours, mesh):
    planes, tree, datum, palette, _, eave = mesh
    stamp = 2166136261
    for ring in contours:
        for value in (len(ring),*ring):
            stamp = ((stamp ^ (value&65535))*16777619)&0xffffffff
    record = bytearray(struct.pack('<HHI',height,eave,stamp))

    def emit(node):
        if isinstance(node,list):
            record.append(len(node))
            for i in node:
                a,b,c = planes[i]
                record.extend(struct.pack('<hhhHB',round(a*1024),round(b*1024),round(c*50)+datum*5,*palette[i]))
        else:
            line,left,right = node
            record.extend(struct.pack('<BHh',0,*line))
            emit(left)
            emit(right)
    emit(tree)
    if len(record)>255:
        raise ValueError('Too many roof planes')
    return bytes(record)


def report(audit):
    # Keep the complete cache for unloaded municipal tiles. Report only
    # the roofs still used in the detailed map after all replacements.
    municipal = source('municipal')
    volumes = source('volumes')
    active = []
    skipped = {}
    for row in audit:
        key,handle = row[:2]
        if key not in skipped:
            omit = {int(i) for i in block(volumes,key)}
            if key in municipal:
                omit.update(i for _,i in block(municipal,key)[2])
            skipped[key] = omit
        if handle not in skipped[key]:
            active.append(row)
    print('Active roofs',len(active),'fallback only',len(audit)-len(active))
    if not active:
        return
    sample = np.asarray(active)
    n,old,new,old_shape,new_shape,raw_old,raw_new,within = sample[:,6:].T
    print('Planes',int(sample[:,5].sum()),'test returns',int(n.sum()))
    print('Mean absolute error (m) on untouched points, weighted equally per building:')
    print('absolute',raw_old.mean(),raw_new.mean(),'offset removed',old_shape.mean(),new_shape.mean())
    print('per building quantiles P50,P90',np.percentile(raw_old,[50,90]),np.percentile(raw_new,[50,90]))
    print('Worse cases',int((raw_new>raw_old).sum()),'within 50 cm',np.average(within,weights=n))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--sample', type=int)
    mode.add_argument('--report', action='store_true',help='Audit existing active profiles after replacements')
    args = parser.parse_args()
    report_file = WORK / 'multiple-audit.json'
    if args.report:
        report(json.loads(report_file.read_text()))
        return
    tiles = source('tiles')
    records = inventory(tiles)
    if args.sample:
        np.random.default_rng(2023).shuffle(records)
        records = records[:args.sample]
    stats = Counter()
    datum = datum_lookup(tiles)
    data, audit = {}, []
    start = time.monotonic()
    for i,record in enumerate(records,1):
        key,handle,h,_,_,rings,_,_ = record
        mesh = measure(record,datum,stats,True)
        if mesh:
            data.setdefault(key,{})[handle] = encode(h,rings,mesh)
            x,z = np.asarray(rings[0]).reshape(-1,2).mean(0)/10
            audit.append([key,handle,float(x),float(z),mesh[5]/10,len(mesh[0]),*mesh[4]])
        if i%1500==0:
            print(i, '/', len(records), stats['accepted'], 'accepted,',round(time.monotonic()-start,1),'s',flush=True)
    print(stats)
    if not audit:
        raise ValueError('No measurements')
    report(audit)
    if args.sample:
        return
    bundle = WORK/'multiple.pkl.gz'
    tmp = bundle.with_suffix('.partial')
    tmp.write_bytes(gzip.compress(pickle.dumps(data,protocol=5)))
    tmp.replace(bundle)
    report_file.write_text(json.dumps(audit))


if __name__ == '__main__':
    main()
