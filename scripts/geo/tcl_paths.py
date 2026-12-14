"""Clip SYTRAL's published vector routes to the game bounds for the 2D plan.

The map prioritises official paths and validates OSM backups against GTFS. A route may have
several valid paths. No line between stop coordinates is ever synthesised.
"""
from argparse import ArgumentParser
import json
from base64 import b64decode
import zlib
from pathlib import Path
import sys
from tcl_schedule import CACHE, ROOT, javascript, local, pack, read_source

sys.path.insert(0,str(ROOT/'.geo/lib'))
from shapely import LineString, box

BOUNDS = box(-5760,-5760,7200,7680)
TOLERANCE = .90
BASE = 'https://www.data.gouv.fr/datasets/'
DATASETS = {
    'metro':'lignes-de-metro-et-funiculaire-du-reseau-transports-en-commun-lyonnais',
    'tram':'lignes-de-tramway-du-reseau-transports-en-commun-lyonnais',
    'river':'ligne-de-transport-fluvial-navigone-du-reseau-transports-en-commun-lyonnais',
    'express':'ligne-du-service-rhonexpress-de-la-metropole-de-lyon-et-du-departement-du-rhone',
    'bus':'lignes-de-bus-du-reseau-transports-en-commun-lyonnais'
}


def fragments(geometry):
    # Intersect a LineString at a time. Never stitch separate pieces across a
    # river, outside the playable boundary, or between two journey variants.
    if geometry.is_empty:
        return
    if geometry.geom_type == 'LineString':
        if geometry.length >= 1:
            yield geometry.simplify(TOLERANCE,preserve_topology=True)
    elif hasattr(geometry,'geoms'):
        for part in geometry.geoms:
            yield from fragments(part)


def encode(line):
    prior = (0,0)
    delta = []
    for x,z in line.coords:
        pt = (round(2*x),round(2*z))
        if delta and pt == prior:
            continue
        delta.extend([pt[0]-prior[0],pt[1]-prior[1]])
        prior = pt
    return delta


def paths(geo):
    if geo.get('type') not in ('LineString','MultiLineString'):
        raise ValueError('Expected line geometry')
    paths = geo['coordinates']
    if geo['type']=='LineString':
        paths = [paths]
    for path in paths:
        if len(path)<2:
            continue
        line = LineString([local(p[0],p[1]) for p in path])
        yield from project_path(line)


def project_path(line):
    for piece in fragments(line.intersection(BOUNDS)):
        points = encode(piece)
        if len(points)>=4:
            yield points


def compile_traces(work, target, check=False, pbf=ROOT/'.geo/lyon.osm.pbf', schedule=ROOT/'src/map/timetable.js'):
    data = {}
    meta = {}
    for mode,catalogue in DATASETS.items():
        file = work/(mode+'.json')
        source = read_source(file,work/(mode+'.json.source'))
        shapes = json.loads(file.read_bytes())['features']
        stamp = source['fetched'][:10].replace('-','')
        versions = set()
        status = {'inBounds':0, 'notCurrent':0,'unidentified':0}
        for f in shapes:
            p = f['properties']
            if p.get('last_update'):
                versions.add(p['last_update'][:10])
            if ((p.get('date_fin') and p['date_fin']<stamp) or
                    (p.get('date_debut') and p['date_debut']>stamp)):
                status['notCurrent'] += 1
                continue
            rid = p.get('code_ligne')
            if not rid:
                status['unidentified'] += 1
                continue
            runs = list(paths(f['geometry']))
            if not runs:
                continue
            status['inBounds'] += 1
            sense = {'Aller':0,'Retour':1}.get(p.get('sens'),-1)
            data.setdefault(str(rid),[]).append([p['code_trace'],sense,p.get('type_trace') or '',runs])
        source.update(status)
        source.update({'versions':sorted(versions),'catalogue':BASE+catalogue})
        meta[mode] = source
        print(mode, status)
    from tcl_osm import alternatives
    # The OGC extent may include lines that never stop in this GTFS extract.
    # Only pack lines that can actually be selected on the plan.
    text = schedule.read_text('utf8')
    metadata, payload = text.split('export const directory = ')
    src = json.loads(metadata.split('export const source = ')[1])
    encoded = json.loads(payload.splitlines()[0])
    active = {r[0] for r in json.loads(zlib.decompress(b64decode(encoded)))[0]}
    data = {k:v for k,v in data.items() if k in active}
    official = len(data)
    backup = alternatives(work,data,project_path,pbf,active)
    if src['sha256']!=backup['gtfs']:
        raise ValueError('Rebuild the timetable from the same GTFS first')
    print('GTFS-validated OSM:',backup['relations'])
    summary = {'official':official,'fallback':backup,'publisher':'SYTRAL Mobilités','licence':'Licence Ouverte 2.0',
               'terms':'https://www.data.gouv.fr/pages/legal/licences/etalab-2-0',
               'sources':meta,'lines':len(data), 'simplifiedMetres':TOLERANCE, 'gridMetres':.5}
    groups = {k:pack(v) for k,v in sorted(data.items())}
    javascript(target, 'SYTRAL Mobilités · Licence Ouverte 2.0, © OpenStreetMap contributors · ODbL 1.0 · scripts/geo/tcl_paths.py',
               summary,{'traces':groups},check)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--cache',type=Path,default=CACHE)
    parser.add_argument('--output',type=Path,default=ROOT/'src/map/timetable-paths.js')
    parser.add_argument('--osm',type=Path,default=ROOT/'.geo/lyon.osm.pbf')
    parser.add_argument('--schedule',type=Path,default=ROOT/'src/map/timetable.js')
    args=parser.parse_args()
    compile_traces(args.cache,args.output,args.check,args.osm,args.schedule)
