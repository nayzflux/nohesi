"""Reconcile IGN road axes with Métropole de Lyon cross sections and laser returns.

Distances are in local metres until the last quantization pass. No HTTP or point
cloud decoder in the game. A class 1 return may be a car, vegetation or a roof:
only coherent patches over a *known* structure are accepted as its deck.
"""
from collections import defaultdict
import math
import unicodedata
import json
import warnings

import numpy as np
import shapely as geo
from shapely.geometry import shape
from lyon_dem import root, shared, to_l93


def metric(x, z):
    return to_l93.transform(4.83365 + x/77800, 45.7578 - z/111140)


def cloud_blocks(x, z):
    """Yield the samples in each 500m LAS cell together. At most one NPZ in memory."""
    east, north = metric(x, z)
    left, top = (east//500).astype(int)*5, (north//500).astype(int)*5+5
    key = left * 100000 + top
    order = np.argsort(key, kind='stable')
    directory = shared / 'survey-1m'
    for pos in np.split(order, np.flatnonzero(np.diff(key[order]))+1):
        if not len(pos):
            continue
        a, b = left[pos[0]], top[pos[0]]
        file = directory / f'{a}-{b}.npz'
        if not file.exists():
            continue
        i = b*100-1-north[pos].astype(int)
        j = east[pos].astype(int)-a*100
        with np.load(file) as data:
            yield pos, data['layers'], i, j


def window(raster, i, j, radius=1):
    dy, dx = np.mgrid[-radius:radius+1, -radius:radius+1].reshape(2, -1)
    y = i[:, None]+dy
    x = j[:, None]+dx
    keep = (x>=0) & (x<500) & (y>=0) & (y<500)
    grid = raster[y.clip(0,499), x.clip(0,499)]
    return np.where(keep & (grid > 0), grid*.01, np.nan)


def measure(x, z):
    layers = np.full((len(x), 2), np.nan)
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', 'All-NaN slice encountered')
        for pos, cloud, i, j in cloud_blocks(x, z):
            for layer in (0, 1):
                grid = window(cloud[layer], i, j)
                # Isolated or highly dispersed returns give poor elevations on a bank.
                median = np.nanmedian(grid, axis=1)
                ok = np.sum(np.abs(grid-median[:,None]) < (.36 if layer else .45), axis=1) >= (5 if layer else 3)
                layers[pos[ok], layer] = median[ok]
    return layers.T


def normalized(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', s or '').lower() if c.isalnum())


def widths(ways):
    """Pair sections by tangent, distance and name, flipping the two sidewalks on reversed axes."""
    file = root/'chaussee.json'
    if not file.exists():
        raise FileNotFoundError('Run scripts/fetch-lyon.ps1 to obtain the street inventory first.')
    items = json.loads(file.read_bytes())['features']
    props = [v['properties'] for v in items]
    names = [normalized(v['nomvoie1']) for v in props]
    streets = np.array([shape(v['geometry']) for v in items])
    index = geo.STRtree(streets)
    lines = np.array([way[-1] for way in ways])
    best = [None] * len(ways)
    cache = [normalized(row[0]) for row in ways]

    def project(p):
        return geo.points(*metric(geo.get_x(p), geo.get_y(p)))

    def direction(paths, d, convert=False):
        a = geo.line_interpolate_point(paths, np.maximum(0,d-3))
        b = geo.line_interpolate_point(paths, d+3)
        if convert:
            a, b = project(a), project(b)
        return np.arctan2(geo.get_y(b)-geo.get_y(a), geo.get_x(b)-geo.get_x(a))

    lengths = geo.length(lines)
    for t in (.5, .22, .78):
        d = lengths*t
        p = project(geo.line_interpolate_point(lines, d))
        src, dst = index.query(p, predicate='dwithin', distance=5.0)
        hits = streets[dst]
        v = geo.line_locate_point(hits, p[src])
        cosine = np.cos(direction(lines,d,True)[src] - direction(hits,v))
        distance = geo.distance(p[src],hits)
        for j in np.flatnonzero(np.abs(cosine)>.89):
            a, b = src[j], dst[j]
            same = cache[a] == names[b]
            if not same and (distance[j]>2.0 or abs(cosine[j])<.97):
                continue
            score = distance[j]+12*(1-abs(cosine[j]))+4*abs(t-.5)+(0 if same else 2.4)
            if best[a] is None or score < best[a][0]:
                best[a] = (score, b, cosine[j]<0)

    sections = []
    for way, match in zip(ways,best):
        if match is None:
            sections.append(None)
            continue
        _, i, flip = match
        p = props[i]
        surf = p['revetementchaussee'] or ''
        material = (1 if 'Pavés' in surf or surf=='Dallage' else 2 if surf in ('Béton Désactivé','Béton')
                    else 3 if surf.startswith(('Grave','Sable')) else 0)

        def dm(value):
            return -1 if value is None else round(value*10)

        a = dm(p['largeurtrottoirgauche'])
        b = dm(p['largeurtrottoirdroit'])
        if flip:
            a,b = b,a
        lanes = way[3]
        w = dm(p['largeurcirculeechaussee'])
        # WFS can describe both sides of a median as one record. Do not copy
        # the entire boulevard onto one ramp. Keep IGN on incompatible pairs.
        if (w < max(30,lanes*21) or w>max(52,lanes*43) or abs(w-2*way[1])>32
                or (p['nombrevoies'] and abs(p['nombrevoies']-lanes)>1)):
            w = -1
        sections.append([a,b,int(p['limitationvitesse'] or 0),material,p['nbvoiescouloirbus'] or 0,w])
    print('Inventory matches',sum(bool(v) for v in sections),'road widths',
          sum(bool(v) and v[-1]>0 for v in sections),flush=True)
    return sections


def samples(ways):
    # Keep all IGN bends. Insert probes on long straight links as well: hills
    # routinely change grade in the middle of a single source segment.
    ranges = []
    xy, heights, flags = [], [], []
    for name,w,f,n,pts,ys,line in ways:
        start = len(xy)
        for i in range(len(pts)-1):
            a,b = pts[i],pts[i+1]
            count = 1 if f&8 else math.ceil(math.dist(a,b)/(5 if f&4 else 8))
            for j in range(count):
                t = j/count
                xy.append((a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t))
                heights.append(ys[i]+(ys[i+1]-ys[i])*t if not j or min(ys[i:i+2])>140 else -1000)
        xy.append(pts[-1])
        heights.append(ys[-1])
        flags.extend([f]*(len(xy)-start))
        ranges.append((start,len(xy)))
    return np.array(xy),np.array(heights),np.array(flags),ranges


def profiles(ways, ground):
    xy,raw,flags,ranges = samples(ways)
    bridge = (flags&4)!=0
    tunnel = (flags&8)!=0
    surface = ~(tunnel|bridge)
    terrain = np.array([ground(x,z) for x,z in xy])
    floor,deck = measure(*xy.T)
    ok = (raw>140)&(raw<450)
    bare = np.isfinite(floor)
    top = np.isfinite(deck)
    # A roof plate can be classified as ground directly over a cut-and-cover
    # approach. Prefer the surveyed ramp in this small portal neighbourhood.
    portals = set()
    for a,b in ranges:
        if tunnel[a]:
            portals.update([tuple(xy[a]),tuple(xy[b-1])])
    for (a,b),way in zip(ranges,ways):
        if not surface[a]:
            continue
        if tuple(xy[a]) in portals or tuple(xy[b-1]) in portals:
            bare[a:b] &= ~((floor[a:b]>raw[a:b]+2.) & ok[a:b])
        elif not (flags[a]&2):
            # Use the shared terrain raster when no direct classified sample
            # is available. Preserve IGN ramps below a higher unclassified deck.
            m = ~bare[a:b] & ~top[a:b] & (np.abs(terrain[a:b]-raw[a:b]) > 3.5)
            floor[a:b][m] = terrain[a:b][m]
            bare[a:b][m] = True
    values = np.where(ok,raw,terrain)
    # A viaduct hides the road under it. Where no class 2 sample exists,
    # keep the lower IGN profile instead of snapping both roads to class 1.
    values[surface & bare] = floor[surface & bare]
    on_deck = (bridge & top & (~bare | (deck > floor+1.5) | (np.abs(deck-raw)<.6))
               & (~ok | (deck>=raw-2.8)) & (~ok | (deck<=raw+12)))
    values[on_deck] = deck[on_deck]
    approach = surface & ~bare & top & (np.abs(raw-deck)<1.9)
    values[approach] = deck[approach]
    # At-grade end of a bridge often changes LAS class inside the deck.
    joint = bridge & ~on_deck & bare & (np.abs(raw-floor)<2.)
    values[joint] = floor[joint]
    valid = (surface & (bare | approach | ok)) | on_deck | joint | (tunnel & ok)
    print('Samples',len(raw),'ground',np.sum(surface&bare),'structure',np.sum(on_deck),
          'of',np.sum(bridge),'approach',np.sum(approach),'missing surface',np.sum(surface&~bare&~approach),flush=True)
    # Treat a hill above an unmeasured tube as missing, not a tunnel control point.
    ends = defaultdict(list)
    for (a,b),way in zip(ranges,ways):
        for v in (a,b-1):
            ends[tuple(xy[v])].append(v)
        if tunnel[a]:
            if b-a>3:
                keep = raw[a:b][ok[a:b]]
                if len(keep):
                    valid[a:b] &= np.abs(raw[a:b]-np.median(keep))<max(6,way[-1].length*.07)
            if way[0].lower()=='tunnel de la croix-rousse' and abs(xy[a,0]-xy[b-1,0])<1700:
                # One bore has an IGN point at 259 m on the plateau. The two
                # service tracks further north are distinct, higher passages.
                valid[a:b] &= values[a:b]<180
    for p,idx in ends.items():
        # A service street ends on the hillside directly above a vertex
        # shared by the two halves of the Croix-Rousse tunnel.
        groups = [idx]
        under = [v for v in idx if tunnel[v]]
        above = [v for v in idx if not tunnel[v]]
        if len(under)>1 and above and any(valid[v] and valid[u] and abs(values[v]-values[u])>5
                                         for v in under for u in above):
            groups = [under,above]
        for group in groups:
            controls = [values[v] for v in group if valid[v] and (on_deck[v] or (surface[v] and bare[v]))]
            if not controls:
                controls = [values[v] for v in group if valid[v]]
            if controls:
                values[group] = np.median(controls)
                valid[group] = True
    # Fill unobserved pier / bore joints from the nearest reliable samples
    # on both sides. Repeat across adjacent, fully unobserved source links.
    for _ in range(8):
        updates = defaultdict(list)
        for a,b in ranges:
            for v,step in ((a,1),(b-1,-1)):
                if valid[v]:
                    continue
                for j in range(v+step,b if step>0 else a-1,step):
                    if valid[j]:
                        updates[tuple(xy[v])].append((values[j],max(1.,math.dist(xy[v],xy[j]))))
                        break
        if not updates:
            break
        for key,pairs in updates.items():
            idx = ends[key]
            values[idx] = sum(y/d for y,d in pairs)/sum(1/d for y,d in pairs)
            valid[idx] = True
    # Fill the shadow under each structure by longitudinal interpolation.
    # A 3x3 group of class-1 returns may still be a parked van: reject
    # isolated spikes and keep a continuous centerline through the gap.
    records = []
    for (a,b),(name,w,f,n,_,_,line) in zip(ranges,ways):
        pts = xy[a:b]
        dist = np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
        keep = valid[a:b].copy()
        h = values[a:b].copy()
        if not keep.any():
            h[:] = np.median(raw[a:b][ok[a:b]]) if ok[a:b].any() else np.median(terrain[a:b])
        keep[[0,-1]] = True
        if b-a>2:
            if f&8:
                # Use reliable intermediate IGN samples on long inclines such
                # as the rue Terme tunnel. Exclude ground returns at portals.
                linear = h[0]+(h[-1]-h[0])*dist/dist[-1]
                keep &= np.abs(h-linear) <= max(.55, min(5., dist[-1]*.015))
                if name=='Tunnel de Caluire':
                    keep[1:-1] = False
            if f&4:
                h[~keep] = np.interp(dist[~keep],dist[keep],h[keep])
            middle = np.diff(h)
            slope = np.diff(dist)*(.09 if f&2 else .18)
            spikes = (middle[1:]*middle[:-1]<0)&(np.abs(middle[:-1])>slope[:-1]+.15)&(np.abs(middle[1:])>slope[1:]+.15)
            keep[1:-1] &= ~spikes
        h = np.interp(dist,dist[keep],h[keep])
        flat = []
        # Omit interior probes on straight, level stretches to reduce cost.
        last = 0
        for i,((x,z),y) in enumerate(zip(pts,h)):
            u,v = round(x*10),round(z*10)
            if flat[-3:-1] == [u,v]:
                if i==len(pts)-1:
                    flat[-1]=round(y*10)
                continue
            if 0<i<len(pts)-1 and dist[i+1]-dist[last]<18:
                t = (dist[i]-dist[last])/(dist[i+1]-dist[last])
                if (abs(h[last]+t*(h[i+1]-h[last])-y)<.055 and
                        math.dist(pts[last]+t*(pts[i+1]-pts[last]),pts[i])<.005):
                    continue
            flat.extend((u,v,round(y*10)))
            last = i
        records.append([name,w,f,n,flat])
    return records
