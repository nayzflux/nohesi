"""Pull every feature the game needs out of the OSM extract, clipped to the
playable area and projected to world metres. Result: .geo/work/osm.pkl
"""
import pickle
import time

import numpy as np

from common import GEO, WORK, X0, X1, Z0, Z1, E0, N0, transformer

import osmium

MARGIN = 400
DRIVABLE = {
    'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street',
    'motorway_link', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link'
}
PATHS = {'footway', 'cycleway', 'path', 'steps', 'pedestrian', 'service', 'track', 'busway', 'bridleway'}
RAILS = {'tram', 'rail', 'subway', 'funicular', 'light_rail'}
BARRIERS = {'wall', 'retaining_wall', 'city_wall', 'hedge', 'fence', 'guard_rail'}
NODE_KEYS = {
    'highway': {'street_lamp', 'traffic_signals', 'crossing', 'bus_stop', 'stop', 'give_way', 'mini_roundabout',
                'speed_camera', 'turning_circle'},
    'amenity': {'bench', 'waste_basket', 'fountain', 'bicycle_rental', 'post_box', 'recycling', 'toilets', 'clock',
                'bicycle_parking', 'drinking_water', 'taxi', 'restaurant', 'cafe', 'bar', 'pub', 'pharmacy', 'bank',
                'fast_food', 'vending_machine', 'telephone', 'charging_station', 'parking_entrance', 'cinema',
                'theatre', 'post_office', 'fuel'},
    'natural': {'tree'},
    'barrier': {'bollard', 'gate', 'lift_gate'},
    'railway': {'tram_stop', 'subway_entrance', 'station', 'halt', 'level_crossing', 'crossing'},
    'man_made': {'advertising', 'surveillance', 'flagpole', 'tower', 'mast', 'chimney', 'crane', 'water_tower'},
    'tourism': {'artwork', 'information', 'viewpoint', 'hotel', 'museum', 'attraction'},
    'historic': {'memorial', 'monument', 'fountain'},
    'emergency': {'fire_hydrant'},
    'public_transport': {'platform', 'station'},
    'leisure': {'playground', 'picnic_table'},
    'power': {'tower', 'pole'},
    'advertising': {'column', 'billboard', 'poster_box', 'board', 'totem'}
}
AREA_KEYS = {
    'natural': {'water', 'wood', 'scrub', 'grassland', 'sand', 'beach', 'bare_rock', 'heath', 'shingle', 'tree_row'},
    'waterway': {'riverbank', 'dock', 'canal'},
    'landuse': {'grass', 'forest', 'meadow', 'village_green', 'recreation_ground', 'cemetery', 'allotments',
                'vineyard', 'orchard', 'railway', 'construction', 'brownfield', 'industrial', 'commercial', 'retail',
                'basin', 'reservoir', 'flowerbed', 'farmland', 'greenfield', 'plant_nursery', 'religious'},
    'leisure': {'park', 'garden', 'pitch', 'playground', 'track', 'stadium', 'swimming_pool', 'marina',
                'sports_centre', 'dog_park', 'golf_course', 'nature_reserve'},
    'amenity': {'parking', 'fountain', 'school', 'university', 'hospital', 'marketplace', 'bicycle_parking'},
    'highway': {'pedestrian', 'footway', 'service', 'platform'},
    'place': {'square', 'islet', 'island'},
    'man_made': {'bridge', 'pier', 'breakwater', 'embankment', 'groyne'},
    'railway': {'platform', 'station'},
    'public_transport': {'platform'},
    'tourism': {'zoo', 'theme_park'},
    'historic': {'archaeological_site', 'castle', 'ruins'}
}


def main():
    tr = transformer()
    w, s = tr.transform(*np.array([[4.6, 45.6]]).T)  # warm up
    lon0, lat0 = tr.transform(E0 + X0 - MARGIN, N0 - Z1 - MARGIN, direction='INVERSE')
    lon1, lat1 = tr.transform(E0 + X1 + MARGIN, N0 - Z0 + MARGIN, direction='INVERSE')
    # Lambert rotation: pad the geographic window a little.
    lon0 -= 0.004; lon1 += 0.004; lat0 -= 0.003; lat1 += 0.003

    def inside(lon, lat):
        return lon0 <= lon <= lon1 and lat0 <= lat <= lat1

    lines = []    # (layer, id, tags, node ids, lonlat)
    areas = []    # (kinds, id, from_way, tags, outers, inners)
    points = []   # (id, tags, lon, lat)
    routes = []   # (tags, member way ids)
    started = time.time()
    fp = osmium.FileProcessor(str(GEO / 'lyon.osm.pbf')).with_locations().with_areas() \
        .with_filter(osmium.filter.EmptyTagFilter())
    for o in fp:
        if o.is_node():
            if not inside(o.lon, o.lat):
                continue
            tags = o.tags
            keep = 'shop' in tags or 'office' in tags or 'craft' in tags
            if not keep:
                for key, values in NODE_KEYS.items():
                    v = tags.get(key)
                    if v is not None and v in values:
                        keep = True
                        break
            if keep:
                points.append((o.id, dict(tags), o.lon, o.lat))
        elif o.is_way():
            tags = o.tags
            layer = None
            hw = tags.get('highway')
            if hw in DRIVABLE:
                layer = 'road'
            elif hw in PATHS:
                layer = 'path'
            elif tags.get('railway') in RAILS:
                layer = 'rail'
            elif tags.get('barrier') in BARRIERS:
                layer = 'barrier'
            elif tags.get('waterway') in ('stream', 'river', 'canal', 'ditch'):
                layer = 'waterway'
            elif tags.get('natural') in ('tree_row', 'cliff') or tags.get('man_made') == 'embankment':
                layer = 'natural'
            elif tags.get('aerialway') or tags.get('power') == 'line':
                layer = 'cable'
            if layer is None:
                continue
            try:
                coords = [(n.lon, n.lat) for n in o.nodes]
            except osmium.InvalidLocationError:
                continue
            if not any(inside(*c) for c in coords):
                continue
            lines.append((layer, o.id, dict(tags), [n.ref for n in o.nodes], coords))
        elif o.is_relation():
            tags = o.tags
            if tags.get('type') == 'route' and tags.get('route') in ('tram', 'bus', 'subway', 'funicular', 'trolleybus'):
                routes.append((dict(tags), [m.ref for m in o.members if m.type == 'w']))
        elif o.is_area():
            tags = o.tags
            kinds = []
            b = tags.get('building')
            if b and b != 'no':
                kinds.append('building')
            if tags.get('building:part') not in (None, 'no'):
                kinds.append('part')
            for key, values in AREA_KEYS.items():
                v = tags.get(key)
                if v is not None and v in values:
                    if key == 'highway' and tags.get('area') != 'yes' and o.from_way():
                        continue
                    kinds.append(key + '=' + v)
            if tags.get('water'):
                kinds.append('natural=water')
            if not kinds:
                continue
            try:
                outers, inners = [], []
                hit = False
                for outer in o.outer_rings():
                    ring = [(n.lon, n.lat) for n in outer]
                    hit = hit or any(inside(*c) for c in ring)
                    outers.append(ring)
                    inners.append([[(n.lon, n.lat) for n in inner] for inner in o.inner_rings(outer)])
            except osmium.InvalidLocationError:
                continue
            if hit:
                areas.append((kinds, o.orig_id(), o.from_way(), dict(tags), outers, inners))
    print(f'read {len(lines)} lines, {len(areas)} areas, {len(points)} points, {len(routes)} routes '
          f'in {time.time() - started:.0f} s')

    def project(coords):
        a = np.asarray(coords, dtype=np.float64)
        e, n = tr.transform(a[:, 0], a[:, 1])
        return np.stack([e - E0, N0 - n], axis=1)

    out = {'lines': [], 'areas': [], 'points': [], 'routes': routes}
    for layer, id_, tags, nodes, coords in lines:
        out['lines'].append({'layer': layer, 'id': id_, 'tags': tags, 'nodes': nodes, 'xz': project(coords)})
    for kinds, id_, from_way, tags, outers, inners in areas:
        polys = []
        for outer, holes in zip(outers, inners):
            polys.append((project(outer), [project(h) for h in holes]))
        out['areas'].append({'kinds': kinds, 'id': id_, 'way': from_way, 'tags': tags, 'polys': polys})
    if points:
        xz = project([(p[2], p[3]) for p in points])
        for (id_, tags, _, _), (x, z) in zip(points, xz):
            out['points'].append({'id': id_, 'tags': tags, 'x': float(x), 'z': float(z)})
    WORK.mkdir(parents=True, exist_ok=True)
    with open(WORK / 'osm.pkl', 'wb') as f:
        pickle.dump(out, f, protocol=pickle.HIGHEST_PROTOCOL)
    from collections import Counter
    print(Counter(l['layer'] for l in out['lines']))
    print(Counter(k for a in out['areas'] for k in a['kinds']).most_common(40))


if __name__ == '__main__':
    main()
