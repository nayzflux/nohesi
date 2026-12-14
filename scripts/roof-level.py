"""Reconcile OSM roof peaks with the 2023 NGF elevation grid.

Run after roof-survey, roof-wings, roof-multi, volumes and municipal.
python -B scripts/roof-level.py --campus    # regional preview
python -B scripts/roof-level.py             # whole map
python -B scripts/roof-level.py --report    # refresh ownership and reports
The offline CSVs include every original footprint, even exclusions.
"""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import inspect
import json
from pathlib import Path
import pickle
import re
import time

from roof_source import WORK, block, cv, footprint_key, np, source
from roof_calibration import assess, sample, shape
from roof_level import TABLE, checksum, encode
from volumes import datum_lookup
from lyon_sources import geo, osmium, root

OUT = WORK / 'levels'


def dated_buildings():
    """Protect dated new work and construction sites from an older flight."""
    data = root/'lyon.osm.pbf'
    name = hashlib.sha256(data.read_bytes()).hexdigest()[:16]
    cache = OUT/f'recent-{name}.pkl.gz'
    if cache.exists():
        return geo.STRtree(pickle.loads(gzip.decompress(cache.read_bytes())))
    processor = (osmium.FileProcessor(str(data)).with_locations().with_areas()
                 .with_filter(osmium.filter.EntityFilter(osmium.osm.AREA))
                 .with_filter(osmium.filter.KeyFilter('building','building:part','construction')))
    factory = osmium.geom.WKBFactory()
    keep = []
    for obj in processor:
        t = obj.tags
        recent = any(re.search(r'\b20(?:2[3-9]|[3-9]\d)\b',t.get(tag,''))
                     for tag in ('start_date','building:year','construction:date','opening_date'))
        if not (recent or t.get('building') in ('construction','proposed') or
                t.get('construction') in ('building','apartments','residential','office')):
            continue
        p = geo.from_wkb(factory.create_multipolygon(obj))
        p = geo.affinity.affine_transform(p,[77800,0,0,-111140,-4.83365*77800,45.7578*111140])
        keep.append(p if p.is_valid else geo.make_valid(p))
    cache.write_bytes(gzip.compress(pickle.dumps(keep,protocol=5)))
    print(len(keep),'recent projects',flush=True)
    return geo.STRtree(keep)


def owners():
    protected = defaultdict(set)
    for name in ('campus-owners','campus-extra'):
        text = Path('src/map',name+'.js').read_text('utf8')
        for key,ids in re.findall(r'(-?\d+)\s*:\s*\[([^\]]+)\]',re.sub(r'//.*','',text)):
            protected[int(key)].update(map(int,re.findall(r'\d+',ids)))
    return protected


def protected_footprints():
    out = defaultdict(set)
    # Match the custom Part-Dieu station halls in railway-stations.js.
    out[7998].add(3352056)
    out[7999].add(9695429)
    for key,rows in source('renewals').items():
        out[key].update(footprint_key(r[3]) for r in rows)
    return out


def scan(key,tiles,datum,municipal,volumes,multiple,protected,recent,retired):
    def load(group):
        return pickle.loads(gzip.decompress((WORK/group/f'{key}.pkl.gz').read_bytes()))
    shell = load('blocks')[1]
    wings,offsets = load('wings')
    replaced = {i for i,_ in block(municipal,key)[2]} if key in municipal else set()
    tiers = block(volumes,key)
    rows = block(tiles,key)[3]
    counts = Counter(footprint_key(row[3]) for row in rows)
    for idx,(height,style,pitched,rings,label,*extra) in enumerate(rows):
        handle = footprint_key(rings)
        arr = [np.asarray(c).reshape(-1,2)/10 for c in rings]
        x,z = arr[0].mean(0)
        area = sum((1 if j==0 else -1)*cv.contourArea(c.astype('f')) for j,c in enumerate(arr))
        item = dict(tile=key,index=idx,handle=handle,x=round(float(x),1),z=round(float(z),1),
                    area=round(area,1),height=height/10,stamp=checksum(rings))
        reason = None
        if counts[handle]!=1:
            reason = 'duplicate'
        elif idx in replaced:
            reason = 'municipal'
        elif idx in retired.get(str(key),[]) or handle in protected[key] or label:
            reason = 'dedicated'
        elif extra and extra[0]:
            reason = 'passage'
        elif str(handle) in tiers:
            reason = 'volume'
        elif handle in multiple.get(key,{}):
            reason = 'sectioned'
        elif height<20 or area<7:
            reason = 'small'
        if not reason:
            base = datum(rings[0])
            if base is None:
                reason = 'edge'
            else:
                item.update(base=round(base,3),old=round(base+height*.1,3))
        if not reason:
            poly = geo.Polygon(arr[0],arr[1:])
            if not poly.is_valid:
                reason = 'invalid'
            elif any(recent.geometries[j].intersection(poly).area>area*.20 for j in recent.query(poly)):
                reason = 'recent'
        if not reason:
            samples = sample(arr)
            if samples is None:
                reason = 'sparse'
        if reason:
            item['status'] = reason
        else:
            xy,laser,fold,smooth = samples
            kind,depth,relative = shape(arr,pitched,shell.get(handle),wings.get(handle),offsets.get(handle))
            item['kind'] = kind
            item.update(assess(base,height/10,kind,depth,relative(xy),laser,fold,smooth))
        yield item


def summary(rows):
    scored = [r for r in rows if 'held' in r]
    changed = [r for r in scored if r['status']=='level']
    totals = dict(footprints=len(rows),evaluated=len(scored),adjusted=len(changed),
                  tiles=len({r['tile'] for r in rows}),touched=len({r['tile'] for r in changed}))
    for label,subset in [('all',scored),('changed',changed)]:
        if not subset:
            continue
        n = np.asarray([r['held'] for r in subset])
        before,after = np.asarray([[r['old_mae'],r['mae']] for r in subset]).T
        totals[label] = dict(held=int(n.sum()),old_mae=round(float(before.mean()),4),
                             mae=round(float(after.mean()),4),old_weighted=round(float(before@n/n.sum()),4),
                             weighted=round(float(after@n/n.sum()),4),
                             old_bad=sum(r['old_bad'] for r in subset),bad=sum(r['bad'] for r in subset),
                             worse=int(np.sum(after>before)),worse_25cm=int(np.sum(after>before+.25)))
    return totals


def write_csv(name,items):
    if items:
        with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
            writer = csv.DictWriter(f,fieldnames=dict.fromkeys(k for row in items for k in row))
            writer.writeheader()
            writer.writerows(items)


def fallback_rows(key,rows,tiles,datum,volumes,multiple,protected,recent,retired):
    # Only needed for the unstreamed OSM backup. It never replaces a
    # municipal mesh, even in tiles with several independent owners.
    use = {r['index'] for r in rows if r['status']=='municipal'}
    use.difference_update(retired.get(str(key),[]))
    omitted = {str(key):set(range(len(rows)))-use}
    return [r for r in scan(key,tiles,datum,{},volumes,multiple,protected,recent,omitted)
            if r['index'] in use]


def campus_report(rows,tiles):
    folder = WORK.parent/'campus'/'survey'
    if not (folder/'inventory.pkl').exists():
        return
    regions,buildings = pickle.loads((folder/'inventory.pkl').read_bytes())
    zone = next(p for p,_,name,*_ in regions if name=='Lyon-Tech La Doua')
    inventory = {ident:(p,name or ref) for p,ident,name,_,_,_,ref,_ in buildings}
    sites,shapes = [],[]
    for key in sorted({r['tile'] for r in rows if in_campus(r['tile'])}):
        parts = block(tiles,key)[3]
        for i,row in enumerate(parts):
            rings = [np.asarray(r).reshape(-1,2)/10 for r in row[3]]
            poly = geo.Polygon(rings[0],rings[1:])
            if poly.is_valid:
                sites.append((key,i))
                shapes.append(poly)
    tree = geo.STRtree(shapes)
    lookup = {(r['tile'],r['index']):r for r in rows}
    matched = {}
    for ident,(p,name) in inventory.items():
        if not (zone.contains(p.representative_point()) or p.intersection(zone).area>.5*p.area):
            continue
        overlaps = [(shapes[j].intersection(p).area/p.area,j) for j in tree.query(p)]
        if not overlaps or max(overlaps)[0]<.35:
            continue
        ratio,j = max(overlaps)
        r = lookup[sites[j]]
        if sites[j] not in matched or p.area>matched[sites[j]]['osm_area']:
            matched[sites[j]]=dict(id=ident,name=name,osm_area=round(float(p.area),1),
                                   overlap=round(float(ratio),3),**r)
    table = sorted(matched.values(),key=lambda r:-r.get('bad',0))
    write_csv('campus.csv',table)
    print('Campus matches',summary(table),flush=True)
    for r in table[:10]:
        print(r['name'][:29],r['tile'],r['handle'],r.get('old'),r.get('level'),r.get('bad'),r['status'])


def in_campus(key):
    i = round(key/1000)
    return 7<=i<=17 and -15<=key-i*1000<=-9


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--campus',action='store_true')
    p.add_argument('--report',action='store_true')
    p.add_argument('--redo',action='store_true')
    args = p.parse_args()
    start = time.monotonic()
    OUT.mkdir(exist_ok=True,parents=True)
    tiles,municipal,volumes = source('tiles'),source('municipal'),source('volumes')
    datum = datum_lookup(tiles)
    recent = dated_buildings() if not args.report else None
    protected = protected_footprints()
    landmarks = Path('src/map/landmark-extra.js').read_text('utf8')
    retired = json.loads(re.search(r'export const replacedOSM=(.*)',landmarks)[1])
    hidden = json.loads(re.search(r'export const municipalFallback=(.*)',landmarks)[1])
    multiple = pickle.loads(gzip.decompress((WORK/'multiple.pkl.gz').read_bytes()))
    building = hashlib.sha256(Path('scripts/roof_calibration.py').read_bytes())
    for fn in (scan,dated_buildings,protected_footprints):
        building.update(inspect.getsource(fn).encode())
    building.update(str((root/'lyon.osm.pbf').stat().st_mtime_ns).encode())
    for name in ('renewals','landmark-extra'):
        building.update(Path('src/map',name+'.js').read_bytes())
    keys = sorted(k for k in tiles if not args.campus or in_campus(k))
    rows,by_tile,backup = [],{},{}
    for n,key in enumerate(keys,1):
        dep = building.copy()
        for values in (tiles,municipal,volumes):
            dep.update(values.get(key,'').encode())
        dep.update(str(sorted(multiple.get(key,{}))).encode())
        for root_dir in ('blocks','wings'):
            dep.update(str((WORK/root_dir/f'{key}.pkl.gz').stat().st_mtime_ns).encode())
        target = OUT / f'{key}.pkl.gz'
        old,items = pickle.loads(gzip.decompress(target.read_bytes())) if target.exists() else (None,None)
        if old!=dep.digest() or args.redo:
            if args.report:
                raise ValueError(f'Stale roof profile cache in {key}, rerun roof-level.py')
            items = list(scan(key,tiles,datum,municipal,volumes,multiple,protected,recent,retired))
            tmp = target.with_suffix('.partial')
            tmp.write_bytes(gzip.compress(pickle.dumps((dep.digest(),items),protocol=5),compresslevel=2))
            tmp.replace(target)
        rows.extend(items)
        by_tile[key] = items
        if key in municipal:
            path = OUT / f'backup-{key}.pkl.gz'
            cached,other = pickle.loads(gzip.decompress(path.read_bytes())) if path.exists() else (None,None)
            dep.update(inspect.getsource(fallback_rows).encode())
            if cached!=dep.digest() or args.redo:
                if args.report:
                    raise ValueError(f'Stale municipal backup levels on {key}')
                other = fallback_rows(key,items,tiles,datum,volumes,multiple,protected,recent,hidden)
                tmp = path.with_suffix('.partial')
                tmp.write_bytes(gzip.compress(pickle.dumps((dep.digest(),other),protocol=5),compresslevel=2))
                tmp.replace(path)
            backup[key] = other
        if n%200==0:
            print(n,'/',len(keys),len(rows),'footprints',round(time.monotonic()-start,1),'s',flush=True)
    exclusive = owners()
    encoded = {}
    for key,active in by_tile.items():
        items = active+backup.get(key,[])
        for row in items:
            if row['handle'] in exclusive[key]:
                row['status']='campus'
                for field in ('held','old_bad','bad','level'):
                    row.pop(field,None)
        keep = {r['handle']:(r['level'],r['stamp']) for r in items if r['status']=='level'}
        if keep:
            encoded[key] = encode(keep)
    totals = summary(rows)
    totals['status'] = Counter(r['status'] for r in rows)
    supplemental = [r for group in backup.values() for r in group]
    totals['fallback_only'] = summary(supplemental)
    write_csv('fallback.csv',supplemental)
    split = [r for r in rows if 'lower' in r and 'held' in r and r['check_bad']>.04]
    split.sort(key=lambda r:-r['area']*r['check_bad'])
    totals['two_levels'] = len(split)
    write_csv('steps.csv',split)
    write_csv('levels.csv',rows)
    tile_stats=[]
    for key,items in by_tile.items():
        report=summary(items)
        tile_stats.append(dict(tile=key,footprints=len(items),evaluated=report['evaluated'],
                               adjusted=report['adjusted'],**report.get('all',{})))
    write_csv('tiles.csv',tile_stats)
    (OUT/'levels.json').write_text(json.dumps(totals,indent=2))
    campus_report(rows,tiles)
    print(totals,flush=True)
    if args.campus:
        prior = source('roof-level')
        encoded.update({k:v for k,v in prior.items() if not in_campus(k)})
    text = 'export default '+json.dumps(encoded,separators=(',',':'))+'\n'
    tmp = TABLE.with_suffix('.partial')
    tmp.write_bytes(text.encode('ascii'))
    tmp.replace(TABLE)
    print(len(text),'bytes',round(time.monotonic()-start,1),'s',flush=True)


if __name__=='__main__':
    main()
