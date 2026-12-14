"""Join the Métropole cycling register to actual game axes. Offline.

Run after the streets, walk/rail profiles and terrain. A register centreline
may represent both sides of a street. It never directly creates a new deck.
"""
import base64
from collections import Counter, defaultdict
import hashlib
import json
import subprocess
import sys
import zlib

from common import GEO, ROOT
sys.path.insert(0, str(ROOT / 'scripts'))
import numpy as np
import osmium as osm
import shapely as geo
from cycle_source import FILE, verify
from lyon_breaklines import PROJECT, sample
from lyon_sources import local, xy, inside, extent
from lyon_profiles import normalized

TYPES = {'Double sens cyclable':'shared', 'Bande Cyclable':'lane',
         'Piste Cyclable':'track', 'Voie verte':'green',
         'Couloir bus vélo élargi':'bus', 'Couloir bus vélo non élargi':'bus',
         'Chaussée à voie centrale banalisée (CVCB)':'advisory',
         'Goulotte ou rampe':'ramp', 'Vélorue':'street'}
OSM = {'lane':'lane', 'opposite_lane':'lane', 'shared_lane':'shared',
       'opposite':'shared', 'share_busway':'bus', 'opposite_share_busway':'bus',
       'track':'track', 'opposite_track':'track', 'separate':'separate', 'no':'no'}
ROADS = ('primary','secondary','tertiary','unclassified','residential','service',
         'living_street','busway','primary_link','secondary_link','tertiary_link')
PATHS = ('cycleway','footway','path','pedestrian')


def municipal(data):
    def game(coords):
        return np.array(local(*PROJECT.transform(*coords.T))).T

    total = Counter()
    lines, records = [], []
    for f in sorted(data['features'], key=lambda f: f['properties']['gid']):
        if f['geometry'] is None:
            continue
        p = f['properties']
        shape = geo.transform(geo.geometry.shape(f['geometry']), game)
        if not shape.intersects(extent):
            continue
        total[p['validite']] += 1
        if p['validite'] != 'Validé':
            continue
        kinds = [TYPES[p[k]] for k in ('typeamenagement','typeamenagement2') if p[k]]
        position = p['positionnement'] or ''
        for part in geo.get_parts(shape):
            if part.length < 1:
                continue
            lines.append(part)
            records.append(dict(gid=p['gid'], types=kinds, name=normalized(p['nom']),
                                both=position.startswith('Bilatérale'),
                                two='bidirectionnelle' in position,
                                reverse=(p['reglementation'] or '').startswith('Contresens'),
                                sidewalk=p['localisation']=='Sur trottoir'))
    print('WFS in map', total, flush=True)
    return np.asarray(lines), records


def tags(t):
    """Side of the OSM geometry, not of its administrative street name."""
    one = t.get('oneway') in ('yes','1','-1')
    generic = t.get('cycleway:both') or t.get('cycleway')
    out = []
    for key in ('left','right'):
        value = t.get('cycleway:'+key)
        if not value and generic and (not one or generic=='no' or
                generic.startswith('opposite') == ((key=='left') != (t.get('oneway')=='-1'))):
            value = generic
        value = OSM.get(value)
        if value == 'lane' and t.get('cycleway:'+key+':lane')=='advisory':
            value = 'advisory'
        out.append(value)
    return dict(name=normalized(t.get('name')), side=out, bridge=t.get('bridge','no')!='no',
                contraflow=t.get('oneway:bicycle')=='no',
                forward=t.get('oneway:bicycle')=='yes',
                directions=[t.get('cycleway:'+s+':oneway') for s in ('left','right')],
                banned=t.get('bicycle') in ('private','no','use_sidepath','dismount'))


def osm_data():
    source = osm.FileProcessor(str(GEO/'lyon.osm.pbf'), osm.osm.NODE|osm.osm.WAY).with_locations()
    source = source.with_filter(osm.filter.EntityFilter(osm.osm.WAY))
    source = source.with_filter(osm.filter.TagFilter(*(('highway', k) for k in (*ROADS,*PATHS))))
    roads, attrs, paths = [], [], {}
    for way in source:
        t = way.tags
        if (len(way.nodes)<2 or not way.nodes[0].location.valid()
                or not inside(*xy(way.nodes[0])) or t.get('area')=='yes'
                or t.get('tunnel','no')!='no' or t.get('location')=='underground'):
            continue
        k = t['highway']
        if k not in ROADS and k!='cycleway' and t.get('bicycle') not in ('yes','designated','permissive'):
            continue
        coords = [xy(n) for n in way.nodes if n.location.valid()]
        if len(coords) < 2:
            continue
        path = geo.LineString(coords)
        if path.length < .1:
            continue
        if k in ROADS:
            roads.append(path)
            attrs.append(tags(t))
            continue
        name = t.get('name','')
        if 'Berges du Rh' in name and k!='cycleway':
            continue  # Preserve separately fitted bank walks.
        points = list(path.simplify(.55).segmentize(24).coords)
        info = dict(way=way.id, one=t.get('oneway:bicycle', t.get('oneway')),
                    shared=t.get('segregated')=='no' and t.get('foot') in ('designated','yes','permissive'),
                    crossing=t.get('cycleway') in ('crossing','traffic_island')
                             or t.get('footway') in ('crossing','traffic_island'),
                    name=normalized(name))
        for i in range(0,len(points)-1,12):
            key = (k, tuple(round(v*10) for pt in points[i:i+13] for v in pt))
            paths[key] = info if key not in paths else None
    return np.asarray(roads), attrs, paths


def network():
    roads, paths, rails = [], [], []
    with subprocess.Popen(['node','scripts/cycle-network.mjs'], cwd=ROOT, stdout=subprocess.PIPE) as proc:
        for line in proc.stdout:
            key, rows = json.loads(line)
            if key=='roads':
                roads.extend(rows)
            else:
                for row in rows:
                    (rails if row[2] in ('tram','rail') else paths).append(row)
        if proc.wait():
            raise RuntimeError('Failed to read the current geometry')
    return roads, paths, rails


def heading(lines, d):
    a = geo.line_interpolate_point(lines, np.maximum(0,d-2))
    b = geo.line_interpolate_point(lines,d+2)
    return np.arctan2(geo.get_y(b)-geo.get_y(a),geo.get_x(b)-geo.get_x(a))


def match(lines, names, targets, attrs, radius, tight, allow):
    """Require a parallel overlap over a majority of samples. Direction from XY."""
    if not len(lines):
        return {}
    # Repeated endpoint matches must not extend lanes into the next street.
    index = geo.STRtree(targets)
    records = defaultdict(list)
    for t in (.23,.50,.77):
        d = geo.length(lines)*t
        point = geo.line_interpolate_point(lines,d)
        src,dst = index.query(point,predicate='dwithin',distance=radius)
        here, there = point[src], targets[dst]
        u = geo.line_locate_point(there,here)
        valid = (u>.01)&(u<geo.length(there)-.01)
        angle = heading(lines,d)[src]
        cosine = np.cos(angle-heading(there,u))
        gap = geo.distance(here,there)
        for j in np.flatnonzero(valid & (np.abs(cosine)>.89)):
            i, k = int(src[j]), int(dst[j])
            p = attrs[k]
            if not allow(i,p):
                continue
            same = bool(names[i] and names[i]==p['name'])
            if not same and (gap[j]>tight or abs(cosine[j])<.95):
                continue
            score = gap[j] + (0 if same else 2.2) + 10*(1-abs(cosine[j]))
            records[i,k].append((score, cosine[j]))
    result = {}
    for (i,k), hits in records.items():
        if len(hits)<2:
            continue
        cost = sum(s for s,c in hits)/len(hits) + (3-len(hits))*.55
        reverse = sum(c for s,c in hits)<0
        if i not in result or (cost,k)<result[i][:2]:
            result[i] = (cost,k,reverse)
    return result


def lanes(record, one, hints, reverse):
    """Infer direction from the routed way and OSM. Never from WFS vertex order."""
    kinds = set(record['types'])
    if hints and hints['banned']:
        return [None,None]
    out = [None,None]
    sides = hints['side'][::-1] if hints and reverse else hints['side'] if hints else out.copy()
    for i, side in enumerate(sides):
        if hints:
            explicit = hints['directions'][1-i if reverse else i]
            if explicit in ('yes','1','-1') and ((explicit=='-1') != reverse) != (i==0):
                continue
            if i==0 and one and hints['forward']:
                continue
        if side=='track':
            continue  # no false on-carriageway stencil for a separate alignment
        if side=='separate' or (side=='no' and not (i==0 and one and hints['contraflow'])):
            continue
        if side in kinds:
            out[i] = side
        elif side=='advisory' and 'lane' in kinds:
            out[i] = side
        elif side=='shared' and kinds & {'lane','bus','street'}:
            out[i] = side
        elif kinds == {'shared'} and one and i==0 and record['reverse']:
            out[i] = 'shared'
        elif len(kinds)==1 and kinds & {'lane','bus','advisory','street'}:
            if record['both'] or (one and i==int(not record['reverse']) and not record['two']):
                out[i] = record['types'][0]
    return out


def fingerprint(coords, h=2166136261):
    for v in coords:
        h = ((h ^ v)*16777619) & 0xffffffff
    return h


def assemble_roads(rows, lines, records, osm_lines, hints, grid, counts):
    a = np.array([r[7:11] for r in rows]).reshape(-1,2,2)/10
    roads = geo.linestrings(a)
    names = [normalized(r[3]) for r in rows]
    survey = match(roads,names,lines,records,5.25,1.9,
                   lambda i,p: bool(set(p['types'])-{'track','green','ramp'}))
    subset = sorted(survey)
    osm = match(roads[subset],[names[i] for i in subset],osm_lines,hints,4,1.8,
                lambda j,p: bool(rows[subset[j]][5])==p['bridge'])
    h = sample(grid,*a[subset].mean(axis=1).T)
    counts['road candidates'] = len(subset)
    for j,i in enumerate(subset):
        tile, route, index, name, one, bridge, order, *xyz = rows[i]
        _,k,_ = survey[i]
        p = records[k]
        _,o,flip = osm.get(j,(0,None,False))
        hint = hints[o] if o is not None else None
        if bridge or order or abs(h[j]-(xyz[4]+xyz[5])/20)>2.1:
            if not (bridge and hint and hint['bridge'] and p['name']==names[i]):
                counts['ambiguous levels excluded'] += 1
                continue
            counts['bridges corroborated'] += 1
        sides = lanes(p,one,hint,flip)
        if not any(sides):
            counts['unconfirmed side/access'] += 1
            continue
        counts['road segments'] += 1
        yield tile,[route,index,xyz,p['gid'],*sides]


def assemble_paths(rows,lines,records,mapped,counts):
    paths, attrs, candidates = [], [], []
    for row in rows:
        key,index,kind,w,bridge,p,z = row
        if bridge or z or kind not in PATHS:
            continue
        info = mapped.get((kind,tuple(p)))
        if not info or info['crossing']:
            continue
        line = geo.LineString(np.array(p).reshape(-1,2)/10)
        if line.length<3:
            continue
        paths.append(line)
        attrs.append(info)
        candidates.append(row)
    result = match(np.array(paths),[d['name'] for d in attrs],lines,records,14,10,
                   lambda i,r: ('green' in r['types'] or
                                (candidates[i][2]=='cycleway' and 'track' in r['types'])))
    for i,(score,k,_) in sorted(result.items()):
        key,index,kind,w,bridge,p,z = candidates[i]
        info, r = attrs[i], records[k]
        if kind!='cycleway' and score>4.6:
            continue
        if 'green' in r['types'] or info['shared']:
            style = 'green' if kind=='cycleway' else 'walk'
        elif info['one']=='-1':
            style = 'reverse'
        elif info['one'] in ('yes','1'):
            style = 'single'
        elif info['one']=='no' or r['two']:
            style = 'dual'
        else:
            style = 'plain'
        counts['path '+style]+=1
        yield key,[index,fingerprint(p),r['gid'],style]


def pack_runs(rows):
    """Keep contiguous runs, including their geometry checksum and source gid."""
    out = []
    for route,index,xyz,gid,left,right in rows:
        if (out and out[-1][0]==route and out[-1][2]==index
                and out[-1][4:]==[gid,left,right]):
            out[-1][2] += 1
            out[-1][3] = fingerprint(xyz, out[-1][3])
        else:
            out.append([route,index,index+1,fingerprint(xyz),gid,left,right])
    return out


def rail_masks(tiles, paths, rails, grid):
    """Retain only nearby rail prisms. Real deck heights take priority over terrain."""
    if not rails:
        return
    strips = []
    for key,index,kind,w,bridge,p,z in rails:
        points = np.reshape(p,(-1,2))
        heights = z or np.rint(sample(grid, *points.T/10)*10).astype(int).tolist()
        for i in range(len(points)-1):
            ax,az,bx,bz = p[i*2:i*2+4]
            if ax!=bx or az!=bz:
                strips.append([ax,az,bx,bz,heights[i],heights[i+1],w or 28])
    index = geo.STRtree(geo.linestrings(np.array(strips)[:,:4].reshape(-1,2,2)/10))
    nearby = defaultdict(set)
    queries, keys, ranges = [], [], []
    for key,(roads,_,_) in tiles.items():
        for _,_,xyz,*_ in roads:
            queries.append(np.reshape(xyz[:4],(-1,2))/10)
            keys.append(key)
            ranges.append(13)
    for key,i,kind,w,bridge,p,z in paths:
        if not (kind=='cycleway' or any(i==j[0] for j in tiles.get(key,((),(),()))[1])):
            continue
        queries.append(np.reshape(p,(-1,2))/10)
        keys.append(key)
        ranges.append((w or 27)/10+4)
    shapes = geo.linestrings(np.vstack(queries), indices=np.repeat(np.arange(len(queries)),
                                                               [len(q) for q in queries]))
    src,dst = index.query(shapes, predicate='dwithin', distance=ranges)
    for i,j in zip(src,dst):
        nearby[keys[i]].add(j)
    for key, ids in nearby.items():
        tiles[key][2] = [strips[i] for i in sorted(ids)]


def packed(rows):
    return base64.b64encode(zlib.compress(json.dumps(rows, separators=(',',':')).encode(),9)).decode()


def main():
    blob = FILE.read_bytes()
    data = verify(json.loads(blob))
    lines, records = municipal(data)
    osm, hints, mapped = osm_data()
    print('OSM',len(osm),'street axes',len(mapped),'cycle and shared paths',flush=True)
    rows, paths, rails = network()
    grid = np.load(GEO/'ground-2m.npy',mmap_mode='r')
    counts = Counter()
    tiles = defaultdict(lambda: [[],[],[]])
    for key,item in assemble_roads(rows,lines,records,osm,hints,grid,counts):
        tiles[key][0].append(item)
    for key,item in assemble_paths(paths,lines,records,mapped,counts):
        tiles[key][1].append(item)
    print(counts,flush=True)
    ids = {r[3] for roads,_,_ in tiles.values() for r in roads}
    ids.update(r[2] for _,paths,_ in tiles.values() for r in paths)
    print('WFS IDs matched',len(ids))
    rail_masks(tiles,paths,rails,grid)
    for tile in tiles.values():
        tile[0] = pack_runs(tile[0])
    output = {key:packed(value) for key,value in sorted(tiles.items())}
    text = ('// Generated by scripts/geo/cycle_survey.py. Métropole de Lyon (Licence Ouverte 2.0), OSM contributors.\n'
            '// pvoamenagementcyclable '+data['timeStamp']+' SHA-256 '+hashlib.sha256(blob).hexdigest()+'\n'
            'export default '+json.dumps(output,separators=(',\n',':'))+'\n')
    print(len(output),'tiles',len(text),'bytes')
    (ROOT/'src/map/cycle-survey.js').write_text(text,encoding='utf8')


if __name__ == '__main__':
    main()
