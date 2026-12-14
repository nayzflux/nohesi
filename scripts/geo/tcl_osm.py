"""Only fill missing timetable overlays from connected, directed OSM ways.

No line is drawn between stops. Both the original GTFS and local OSM extract
are required to verify route, direction and service. OSM is not an official TCL
trace. Only use it on the map, never as a substitute for live vehicle positions.
"""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import median
import sys
from zipfile import ZipFile

from tcl_schedule import ROOT, GTFS, local, rows, read_source
sys.path.insert(0,str(ROOT/'.geo/lib'))
import osmium as osm
from shapely import LineString, Point

# Public line names in the two datasets, not node IDs or map corrections.
ALIASES = {'Rhônexpress':'RX', 'TN190':'TS', 'TN191':'TS', 'TN192':'TS'}
MODE = {'bus':{3,11,702,705,711,713,714}, 'tram':{0}, 'light_rail':{0}}


def schedules(archive, selected):
    trips = {t['trip_id']:(t['route_id'],int(t['direction_id']))
             for t in rows(archive,'trips') if t['route_id'] in selected}
    sequences = defaultdict(list)
    for row in rows(archive,'stop_times'):
        if row['trip_id'] in trips:
            sequences[row['trip_id']].append((int(row['stop_sequence']),row['stop_id']))
    stops = {s['stop_id']:Point(*local(s['stop_lon'],s['stop_lat'])) for s in rows(archive,'stops')
             if s['stop_lon'] and s['stop_lat']}
    patterns = defaultdict(dict)
    for trip,seq in sequences.items():
        rid,sign = trips[trip]
        ids = tuple(s for _,s in sorted(seq))
        if (sign,ids) not in patterns[rid]:
            patterns[rid][sign,ids] = [stops[s] for s in ids]
    return patterns


def connected(ids, ways):
    """Orient the way chain by actual common nodes. Follow only the travelled
    arc of a roundabout. Reject broken or ambiguous relations wholesale."""
    if len(ids)<2 or any(i not in ways for i in ids):
        return
    edges = [ways[i] for i in ids]
    def ends(edge):
        return set(edge[:-1]) if edge[0]==edge[-1] else {edge[0],edge[-1]}
    common = [ends(a)&ends(b) for a,b in zip(edges,edges[1:])]
    if any(len(j)!=1 for j in common):
        return
    join = [None]+[next(iter(j)) for j in common]+[None]
    line = []
    for i,edge in enumerate(edges):
        first,last = join[i:i+2]
        if first==last:
            return
        if edge[0]==edge[-1]:
            if first is None or last is None:
                return
            cycle = edge[:-1]
            k = cycle.index(first)
            curve = cycle[k:]+cycle[:k]
            edge = curve[:curve.index(last)+1]
        elif (first is not None and edge[0]!=first) or (last is not None and edge[-1]!=last):
            edge = edge[::-1]
        if line and line[-1]!=edge[0]:
            return
        line.extend(edge[1:] if line else edge)
    return line


def direction(shape, patterns):
    candidates = []
    for (sign,_),stops in patterns.items():
        if len(stops)<2:
            continue
        start = Point(shape.coords[0]).distance(stops[0])
        end = Point(shape.coords[-1]).distance(stops[-1])
        if max(start,end)>180:
            continue
        errors = [shape.distance(p) for p in stops]
        along = [shape.project(p) for p in stops]
        if (median(errors)>22 or max(errors)>80 or
                any(b+25<a for a,b in zip(along,along[1:])) or
                along[-1]-along[0]<shape.length*.85):
            continue
        candidates.append((start+end+sum(errors)/len(errors),sign))
    return min(candidates)[1] if candidates and len(set(d for _,d in candidates))==1 else None


def alternatives(cache, data, clip, pbf, active):
    file = cache/'GTFS_TCL.zip'
    gtfs = read_source(file,cache/'GTFS_TCL.zip.json',GTFS)
    with ZipFile(file) as archive:
        missing = {r['route_id']:int(r['route_type']) for r in rows(archive,'routes')
                   if r['route_id'] in active and r['route_id'] not in data}
        relations = {}
        for r in osm.FileProcessor(str(pbf),osm.osm.RELATION):
            ref = r.tags.get('ref')
            rid = ALIASES.get(ref,ref)
            if r.tags.get('network') not in ('TCL','Rhônexpress') or missing.get(rid) not in MODE.get(r.tags.get('route'),set()):
                continue
            ids = [m.ref for m in r.members if m.type=='w' and m.role in ('','forward','backward')]
            if len(ids)>1:
                relations[r.id] = (rid,ids)
        plans = schedules(archive,{rid for rid,_ in relations.values()})
    wanted = {k for rid,ids in relations.values() for k in ids}
    ways,xy = {},{}
    processor = (osm.FileProcessor(str(pbf),osm.osm.NODE|osm.osm.WAY).with_locations()
                 .with_filter(osm.filter.EntityFilter(osm.osm.WAY))
                 .with_filter(osm.filter.IdFilter(wanted)))
    for w in processor:
        if len(w.nodes)<2 or any(not n.location.valid() for n in w.nodes):
            continue
        if w.nodes[0].ref==w.nodes[-1].ref and w.tags.get('junction') not in ('roundabout','circular'):
            continue
        nodes = [n.ref for n in w.nodes]
        ways[w.id] = nodes[::-1] if w.tags.get('oneway')=='-1' else nodes
        xy.update((n.ref,local(n.lon,n.lat)) for n in w.nodes)
    records = defaultdict(list)
    for rel,(rid,ids) in sorted(relations.items()):
        chain = connected(ids,ways)
        if not chain:
            continue
        shape = LineString([xy[n] for n in chain])
        sign = direction(shape,plans[rid])
        if sign is None:
            continue
        # A clipped trace is display-only, never joined to another variant.
        parts = list(clip(shape))
        if parts:
            records[rid].append([f'osm:{rel}',sign,'OSM',parts])
    accepted = {k:v for k,v in records.items() if {row[1] for row in v}=={0,1}}
    data.update(accepted)
    return {'publisher':'© OpenStreetMap contributors','licence':'ODbL 1.0',
            'url':'https://www.openstreetmap.org/copyright','sha256':sha256(Path(pbf).read_bytes()).hexdigest(),
            'gtfs':gtfs['sha256'],'relations':{k:[row[0] for row in v] for k,v in accepted.items()}}
