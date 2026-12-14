"""Restore high-confidence OSM volumes missed by the 2018 CityGML hull test.

Offline after pack-lyon.py and roof-lidar.py. From the repository root:
  python -B scripts/renewals.py
  python -B scripts/renewals.py --check
  node scripts/renewals-check.mjs

The packed base is read-only. Indices in existing tiles never change.
The local report in .geo/renewals/records.json includes rejected candidates.
"""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import pickle
import subprocess

from roof_source import Patch, block, cv, footprint_key, np, source
from volumes import datum_lookup, patch_mask, polygon, quantise
import shapely as geo

OUTPUT = Path('src/map/renewals.js')
REPORT = Path('.geo/renewals/records.json')


def additions():
    return source('renewals')


def renderer(mode, payload):
    js = subprocess.run(['node', 'scripts/renewals-check.mjs', mode], check=True,
                        input=json.dumps(payload).encode('ascii'), stdout=subprocess.PIPE)
    return json.loads(js.stdout)


def projected(record):
    # Project actual planes (including courtyard edges). Keep isolated
    # vertical faces, even in open meshes missing their roof triangles.
    _, coords, indices = record[:3]
    xyz = np.asarray(coords).reshape(-1, 3)
    triangles = xyz[np.asarray(indices).reshape(-1, 3)][:, :, [0, 2]]
    u, v = (triangles[:, 1:] - triangles[:, :1]).transpose(1, 0, 2)
    flat = u[:, 0]*v[:, 1] == u[:, 1]*v[:, 0]
    roofs = geo.union_all(geo.polygons(triangles[~flat]/10))
    if flat.any():
        edges = geo.multilinestrings(geo.linestrings(triangles[flat]/10))
        if not roofs.covers(edges):
            roofs = roofs.union(edges)
    return roofs, int(xyz[:, 1].max())/10


def pack_index(candidates, tiles):
    # Start with cheap bounding boxes. Only project models near the owner
    # of at least one potential omission, including neighbouring tiles.
    shapes, tops, owners, occupied = [], [], [], defaultdict(set)
    models = source('models')
    for key in sorted(models):
        for i,model in enumerate(block(models,key)):
            vertices = np.asarray(model[1]).reshape(-1, 3)[:, [0, 2]] / 10
            box = geo.box(*vertices.min(0), *vertices.max(0))
            if len(candidates.query(box)):
                p, roof = projected(model)
                shapes.append(p)
                tops.append(roof)
                owners.append((key,i))
    for key in tiles:
        i = round(key/1000)
        x, z = 240*i, 240*(key-1000*i)
        if not len(candidates.query(geo.box(x-240, z-240, x+480, z+480))):
            continue
        for record in block(tiles, key)[3]:
            occupied[key].add(footprint_key(record[3]))
            p = polygon(record[3])
            if len(candidates.query(p)):
                shapes.append(p if p.is_valid else p.buffer(0))
                # Never stack a new building on top of current OSM.
                tops.append(math.inf)
    return geo.STRtree(shapes), tops, occupied, lambda j:block(models,owners[j][0])[owners[j][1]]


def clip_outlines(rows):
    polygons = []
    for width, points in rows:
        if width:
            line = geo.Point(points[0]) if len(points)==1 else geo.LineString(points)
            polygons.append(line.buffer(width, quad_segs=8))
        elif len(points)>=3:
            polygons.append(geo.Polygon(points).buffer(0))
    return geo.union_all(polygons)


def axis_samples(p):
    for ring in [p.exterior, *p.interiors]:
        points = np.asarray(ring.coords)
        yield from zip(points[:-1], points[1:])


def supported(shape, match, patch):
    # Require support near each long facade, not just a laser return at
    # the centre. This rejects courtyard slabs and long unsupported wings.
    tested = []
    for a, b in axis_samples(shape):
        d = b-a
        length = np.linalg.norm(d)
        if length < 6:
            continue
        xy = a+np.linspace(.12,.88,int(length)+1)[:,None]*d
        normal = np.array([-d[1],d[0]])/length
        sign = np.where(geo.contains_xy(shape,*(xy+normal*.75).T),1,-1)
        u,v = patch.pixel(xy + normal*sign[:,None]*.8).T
        tested.append(float(match[v,u].mean()))
    return min(tested,default=1.0)


def inset(p, patch, support):
    # Long service blocks can include an open lane in OSM. Recover only
    # the supported core in the building's own frame, never extrapolate.
    box = np.array(p.minimum_rotated_rectangle.exterior.coords)
    axis = box[1:3]-box[:2]
    axis /= np.linalg.norm(axis,axis=1)[:,None]
    points = np.column_stack(np.where(support)[::-1])*patch.step + patch.start
    uv = points@axis.T
    low,high = np.percentile(uv,[1,99],axis=0)
    cross = int(np.argmin(high-low))
    if np.max(high-low)<3*(high-low)[cross]:
        return
    density,edges = np.histogram(uv[:,cross],
        bins=np.arange(np.floor(low[cross]),np.ceil(high[cross])+.5,.5))
    dense = np.flatnonzero(density>.82*density.max())
    if not len(dense):
        return
    low[cross] = max(low[cross],edges[dense[0]])
    high[cross] = min(high[cross],edges[dense[-1]+1])
    core = geo.Polygon(np.asarray(geo.box(*low,*high).exterior.coords)@axis)
    q = p.intersection(core)
    if q.geom_type=='Polygon' and q.area>p.area*.68:
        return q


def survey(p, base, ign, row, trim=True):
    x,z,X,Z = p.bounds
    patch = Patch(np.array([[x,z],[X,Z]]), .25, pad=3)
    values = patch.get(True).astype('f')*.01
    mask = patch_mask(patch, p).astype('B')
    inner = cv.erode(mask,np.ones((7,7),'B')) > 0
    if inner.sum()<750:
        return
    local = cv.dilate(values,np.ones((3,3),'B'))
    laser = local[inner]
    top = float(np.median(laser))
    if not base+7.5 <= top <= base+145:
        return
    covered = float(np.mean(laser>base+5))
    close = np.abs(local-top)<max(3,(top-base)*.12)
    agreement = float(close[inner].mean())
    # Nearest returns may cover one or two outlying canopy pixels.
    # Require a full-density plateau as well as a coherent outline.
    raw = values[inner]
    plateau = float(np.mean(np.abs(raw[raw>base+5]-top)<1.25))
    density = float(np.mean(raw>base+5))
    edges = supported(p, local > base+.58*(top-base), patch)
    ib = ign.geometries[ign.query(p)]
    cover = geo.union_all(ib).intersection(p).area/p.area
    row.update(base=round(base,2), roof=round(top,2), coverage=round(covered,3),
               ign=round(cover,3), edges=round(edges,3), close=round(agreement,3),
               plateau=round(plateau,3), density=round(density,3))
    if (trim and p.area>1400 and .84<covered<.93 and cover>.86 and
            plateau>.63 and density>.68 and agreement>.66):
        q = inset(p,patch,(local>top-5)&inner)
        if q is not None:
            row['core']=round(q.area)
            return survey(q,base,ign,row,False)
    # Dense multi-tier roofs needn't have a single dominant plane.
    tiers = (p.area>1400 and covered>.995 and cover>.96 and density>.93
             and agreement>.68 and edges>.84 and np.mean(np.abs(laser-top)<6)>.92)
    if covered<.93 or density<.21 or agreement<.62 or (plateau<.36 and not tiers) or edges<.56:
        return
    # A missing IGN footprint requires exceptionally clear evidence of a
    # flat roof at this exact position, common on post-2018 towers.
    if cover<.78 and not (covered>.975 and plateau>.78 and agreement>.86
                          and density>.36 and top>base+17 and edges>.84):
        return
    return p,top


def clear_part(p, obstacles, threshold, minimum=115):
    # Discard fragments and short spurs rather than dragging an outline
    # around a footway, a tram platform or a surviving 2018 facade.
    free = p.difference(obstacles.buffer(.21,join_style='mitre'))
    if free.is_empty:
        return
    q = max(geo.get_parts(free), key=lambda geom:geom.area)
    if q.area<p.area*threshold or q.area<minimum:
        return
    clean = q.buffer(-.44,join_style='mitre').buffer(.44,join_style='mitre').intersection(q)
    if clean.geom_type!='Polygon' or clean.area<p.area*threshold:
        return
    for tolerance in [.32,.105,.04]:
        packed = quantise(clean.simplify(tolerance))
        if not packed:
            continue
        shape,rings = packed
        if shape.area<p.area*threshold or shape.area<minimum or shape.area<shape.length*1.52:
            continue
        if any(np.linalg.norm(a-b)<.27 for a,b in axis_samples(shape)):
            continue
        if (obstacles.is_empty or shape.distance(obstacles)>.055) and p.buffer(.38).covers(shape):
            return packed


def key_for(p):
    x,z,X,Z = p.bounds
    i,j = math.floor(p.centroid.x/240),math.floor(p.centroid.y/240)
    if min(x-i*240,z-j*240,(i+1)*240-X,(j+1)*240-Z)<-95:
        return
    return i*1000+j



def podium(p, old, support, model, hi, base):
    # When a few roof vents stand above the existing slab, carry the
    # shaft down to the slab around them. Preserve every original face.
    xyz = np.asarray(model[1]).reshape(-1,3)/10
    faces = xyz[np.asarray(model[2]).reshape(-1,3)]
    xz = faces[:,:,[0,2]]
    footprints = geo.buffer(geo.polygons(xz),.002)
    relevant = geo.intersects(footprints,p)
    level = faces[:,:,1].max(1)
    for y in np.unique(level[relevant]):
        if not base+3<y<hi-1.6:
            continue
        peaks = geo.union_all(footprints[relevant & (level>y)])
        if peaks.intersection(p).area > p.area*.05:
            continue
        piece = clear_part(p.intersection(old), peaks.union(support), .80,75)
        if piece and piece[0].area>p.area*.14:
            return piece[1],y


def make(shape, old, upper, restricted, datum, style, roof, log, model):
    def shell(rings, top, under=None):
        base = datum(rings[0])
        entry = [round((top-base)*10),style,0,rings,'']
        if under is not None:
            entry.append(round((under-base)*10))
        return entry

    free = clear_part(shape, restricted, .92)
    if not free:
        log['status']='public way'
        return
    p,rings = free
    key = key_for(p)
    if key is None:
        log['status']='tile reach'
        return
    full = clear_part(p, old, .78)
    if full:
        q,qrings = full
        if key_for(q) is None or q.area < .76*shape.area:
            log['status']='insufficient remainder'
            return
        return key_for(q), [shell(qrings,roof)]
    # Disconnected, substantial wings around an old block. Never infer a
    # bridge through the obstacle. Require near-complete combined coverage.
    if shape.area>1700:
        wings = []
        for q in geo.get_parts(p.difference(old.buffer(.02))):
            if q.area<shape.area*.15:
                continue
            part = clear_part(q,old,.90)
            if part and key_for(part[0]) is not None:
                wings.append(part)
        if 2<=len(wings)<=3 and sum(q.area for q,_ in wings)>.795*shape.area:
            return key,[shell(r,roof) for _,r in wings]
    # A tower whose footprint straddles a low historical podium. Keep
    # the original podium intact. Require a separate, solid street-level
    # complement and project the continuous upper shaft above both.
    base = datum(rings[0])
    if not (roof-base>38 and upper<base+(roof-base)*.4 and upper>base+3):
        log['status']='old volume'
        return
    support = clear_part(p, old,.42)
    if not support:
        log['status']='incomplete podium'
        return
    q,qrings = support
    if (p.difference(q.union(old)).area > p.area*.038 or
        not p.buffer(.1).covers(q) or not key_for(q)==key):
        log['status']='unsupported shaft'
        return
    shaft = shell(rings,roof,upper+.13)
    low = datum(rings[0])+shaft[5]/10
    entries = [shell(qrings,low-.075)]
    if model:
        extra = podium(p,old,q,model,upper,base)
        if extra:
            edge,y = extra
            entries.append(shell(edge,low-.075,y+.12))
    return key,[*entries,shaft]


def conflicts(entries, restricted, index, tops, record, datum):
    """Recheck quantised solids, including podium cut-outs, after all fits."""
    volumes = []
    for height,_,_,rings,_,*under in entries:
        shape = polygon(rings)
        if not restricted.is_empty and shape.distance(restricted)<.04:
            return True
        base = datum(rings[0])
        low = base+under[0]/10 if under else -math.inf
        high = base+height/10
        for q,a,b in volumes:
            if a<high and b>low and shape.intersects(q):
                return True
        volumes.append((shape,low,high))
        for j in index.query(shape,predicate='intersects'):
            if tops[j]<low-.04:
                continue
            if not under or not math.isfinite(tops[j]):
                return True
            _, xyz, ids = record(j)[:3]
            triangles = np.asarray(xyz).reshape(-1,3)[np.asarray(ids).reshape(-1,3)]/10
            above = triangles[triangles[:,:,1].max(axis=1)>=low-.04]
            # Convex hull also handles a perfectly vertical triangle.
            if geo.intersects(geo.convex_hull(geo.polygons(above[:,:,[0,2]])),shape).any():
                return True
    return False


def generate():
    def cache(name):
        return pickle.loads(Path('.geo',name+'.pkl').read_bytes())

    tiles = source('tiles')
    datum = datum_lookup(tiles)
    osm = cache('buildings')
    hulls = geo.STRtree(cache('models')[1])
    ign = geo.STRtree([p for p,_,_ in cache('BATIMENT')])
    shapes = {}
    for i,(p,h,levels,kind,roof,name,clearance) in enumerate(osm):
        if clearance or kind in ('carport','roof','train_station','construction','ruins'):
            continue
        if not (175<=p.area<=8000 and p.is_valid and p.geom_type=='Polygon'):
            continue
        if key_for(p) not in tiles or not len(hulls.query(p.representative_point(),predicate='within')):
            continue
        shapes[i] = p
    print('Blocked by coarse hulls',len(shapes),flush=True)
    boxes = geo.envelope(geo.buffer(list(shapes.values()),1))
    index,tops,occupied,record = pack_index(geo.STRtree(boxes),tiles)
    measured,logs = [],[]
    for i,p in shapes.items():
        ids = sorted(index.query(p.buffer(.65),predicate='intersects'))
        old = geo.union_all(index.geometries[ids])
        fraction = old.intersection(p).area / p.area
        if fraction > .59:
            continue
        contacts = [j for j in ids if p.distance(index.geometries[j])<.45]
        upper = max((tops[j] for j in contacts),default=0)
        _,_,_,kind,_,name,_ = osm[i]
        row = dict(id=i,name=name,area=round(p.area),old=round(fraction,3),status='weak evidence')
        logs.append(row)
        initial = quantise(p.simplify(.25))
        if not initial:
            continue
        base = datum(initial[1][0])
        if base is None:
            continue
        result = survey(p,base,ign,row)
        if result:
            p,roof = result
            style = 2 if kind in ('industrial','warehouse','parking','garage','garages') else 1
            model = record(contacts[0]) if len(contacts)==1 and upper<math.inf and roof-base>38 else None
            measured.append((i,p,old,upper,style,roof,model,row))
    print('Measured',len(measured),'of',len(logs),'omissions',flush=True)
    masks = renderer('--constraints',[p.bounds for _,p,*_ in measured])
    # Stable preference for well-supported, large outlines where two
    # OSM records describe the same site, independent of source ordering.
    groups,placed = [],[]
    for (i,p,old,upper,style,roof,model,row),mask in sorted(zip(measured,masks,strict=True),
            key=lambda item:(-item[0][-1]['coverage'],-item[0][1].area,item[0][1].wkb)):
        restricted = clip_outlines(mask)
        group = make(p,old,upper,restricted,datum,style,roof,row,model)
        if not group:
            continue
        key,entries = group
        if conflicts(entries,restricted,index,tops,record,datum):
            row['status']='clearance'
            continue
        ids = [footprint_key(r[3]) for r in entries]
        if len(set(ids))!=len(ids) or set(ids) & occupied[key]:
            row['status']='identity'
            continue
        outline = geo.union_all([polygon(r[3]) for r in entries])
        if any(outline.distance(other)<.05 for other in placed):
            row['status']='duplicate'
            continue
        row.update(key=key,footprints=ids,final=round(outline.area),status='accepted')
        occupied[key].update(ids)
        placed.append(outline)
        groups.append((key,entries,row))

    def packed():
        out = defaultdict(list)
        for key,entries,row in sorted(groups,key=lambda g:(g[0],g[2]['footprints'])):
            if row['status']=='accepted':
                out[key].extend(entries)
        return out

    check = renderer('--verify',packed())
    rejected = {(key,h):reasons for key,h,*reasons in check['failures']}
    for key,_,row in groups:
        for h in row['footprints']:
            if (key,h) in rejected:
                row['status']=', '.join(rejected[key,h])
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    REPORT.write_text(json.dumps(logs,ensure_ascii=False,indent=1),'utf8')
    print(check,Counter(r['status'] for r in logs))
    if not packed():
        raise ValueError('No measurements passed inspection')
    return packed()


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='regenerate and compare without editing packed data')
    args = parser.parse_args()
    result = generate()
    if args.check:
        if result!=additions():
            raise SystemExit('Out-of-date src/map/renewals.js')
    else:
        text = ('// OSM contributors (ODbL), IGN and Métropole de Lyon. Generated by scripts/renewals.py.\n'
                'export default '+json.dumps(result,separators=(',',':'))+'\n')
        OUTPUT.write_text(text,'utf8')
