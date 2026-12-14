"""Reproduce the measured upper volumes of selected blocks at La Doua.

Coordinates in the site sketches are metres along the campus grid from
the minimum of each game outline. Elevations use the game's NGF datum.
Use --plates to inspect the local 2023 orthophoto and laser surveys and
--mesh to project the corresponding photomesh elevations offline.
"""
import argparse
import base64
import csv
import json
import zlib

from campus_survey import CACHE, M, MeshCity, plans, mesh2023, np, source, block, footprint_key
from facade_common import ROOT
from volumes import datum_lookup, polygon, quantise
from terraces import signature
import shapely as geo

OUTPUT = ROOT / 'src/map/campus-volumes.js'
SITES = {
    'sapin': (8989, 9795923),
    'pasteur': (11988, 6200592),
    'berthollet': (11989, 4204204),
    'grignard': (10988, 3368225),
    'astree': (10988, 2459131),
    'lippmann': (10988, 10946229),
    'pascal': (11988, 6477335),
    'verne': (12988, 2172443),
    'braconnier': (9989, 3059684),
    'enssib': (8989, 7124554),
    'cetiat': (12987, 7405789),
    'darwin': (9989, 14587450),
    'lederer': (10987, 5030647),
    'dubois': (10989, 15998899),
    'jacquard': (12988, 9061926),
    'cnrs': (12989, 15892300),
    'cei': (14986, 7322491),
    'garages': (14987, 1753401),
    'omega': (11989, 9942679),
    'germain': (12988, 8481320),
    'ferrand': (12988, 1566282),
    'lissmann': (10989, 8451989),
    'polytech': (10990, 16163621),
    'workshop': (11987, 4476933),
    'west': (8989, 996677),
    'shed': (8989, 2223131),
    'lissmann_return': (10989, 11483058),
    'pascal_return': (11988, 4508568),
    'dirac_return': (9988, 13266797),
    'small_shed': (10989, 5673837),
}

# Surveyed single-storey annexes. The original 23 m and 30 m estimates
# under the western trees correspond to service rooms barely 3 m tall.
LOW_ROOFS = dict(workshop=172.2, west=170.4, shed=169.3, lissmann_return=175.5,
                 pascal_return=171.6, dirac_return=173.5, small_shed=169.9)


def sites(names):
    tiles = source('tiles')
    datum = datum_lookup(tiles)
    for name in names:
        key, uid = SITES[name]
        row, = [r for r in block(tiles, key)[3] if footprint_key(r[3]) == uid]
        h, _, _, rings, label, *extra = row
        assert not label and not (extra and extra[0])
        outline = np.asarray(rings[0]).reshape(-1, 2) / 10 @ M.T
        start = outline.min(0) @ M
        yield name, start, rings, h, datum(rings[0])


def inspect(names, elevations):
    (CACHE/'volumes').mkdir(parents=True, exist_ok=True)
    mesh = MeshCity(fetch=False) if elevations else None
    for name, start, rings, h, base in sites(names):
        footprint = {i: (np.asarray(r).reshape(-1, 2)/10-start) @ M.T for i, r in enumerate(rings)}
        limits = np.array([[-4., -4.], np.ceil(footprint[0].max(0)+4)])
        data = (start, limits, footprint)
        if elevations:
            mesh2023('volumes/'+name, data, mesh, 6)
        else:
            plans('volumes/'+name, data, 6)


def outline(shape):
    return geo.box(*shape) if isinstance(shape, tuple) else geo.Polygon(shape)


class Crown:
    """Triangulate roof facets, welding adjoining folds before adding eaves.

    The runtime draws the walls down to the last level only on the free
    boundary of this mesh. All clipping happens in the local metre grid.
    """
    def __init__(self, start, envelope, level, colour):
        self.start = start
        self.clip = envelope.buffer(-.03, join_style=2)
        self.level = level
        self.colour = colour
        self.points = {}
        self.indices = []
        self.edges = set()

    def facet(self, plan, height):
        patch = self.clip.intersection(outline(plan))
        for part in geo.get_parts(patch):
            if part.geom_type != 'Polygon' or part.area < .004:
                continue
            for triangle in geo.get_parts(geo.constrained_delaunay_triangles(part)):
                if triangle.area < .0001:
                    continue
                ids = []
                for u, v in triangle.exterior.coords[:3]:
                    x, z = [u, v] @ M + self.start
                    y = height(u, v) if callable(height) else height
                    assert y > self.level + .01, (u, v, y, self.level)
                    key = (round(x*10000), round(y*100), round(z*10000))
                    ids.append(self.points.setdefault(key, len(self.points)))
                assert len(set(ids)) == 3
                self.indices.extend(ids)
                for a, b in zip(ids, ids[1:]+ids[:1]):
                    edge = tuple(sorted((a, b)))
                    if edge in self.edges:
                        self.edges.remove(edge)
                    else:
                        self.edges.add(edge)

    def folded(self, x, z, right, bottom, n, low, rise, *, along_x=False,
               peak=.5, gradient=0, crossfall=0):
        """Parallel sheds with an optional overall slope in either axis."""
        origin, end = (x, right) if along_x else (z, bottom)
        period = (end-origin)/n
        for i in range(n):
            for a, b, step, delta in [(0, peak, 0, rise), (peak, 1, rise, -rise)]:
                left, stop = origin + (i+a)*period, origin + (i+b)*period
                rect = (left,z,stop,bottom) if along_x else (x,left,right,stop)

                def altitude(u, v):
                    frac = ((u if along_x else v)-left)/(stop-left)
                    return low + step + delta*frac + (u-x)*gradient + (v-z)*crossfall

                self.facet(rect, altitude)
        return self

    def plant(self, *rows):
        """Rows of recessed plant housings and duct runs, in metres NGF."""
        for x, z, right, bottom, y in rows:
            self.facet((x,z,right,bottom), y)

    def pack(self):
        assert self.edges
        # No mast, no tower-wide surface. The individual roof facets occupy
        # only parts of a tier, so retain their own collision footprints.
        return [list(self.points), self.indices, sorted(self.edges), None, None, self.colour]


class Profile:
    """Each step retains the surveyed ground plan and all its courtyards."""
    def __init__(self, start, rings, first):
        self.start = start
        self.parent = polygon(rings)
        self.first = round(first*10)
        self.levels = []
        self.level = first

    def tier(self, y, *parts):
        assert y > self.level
        raw = geo.union_all([outline(p) for p in parts])
        world = geo.transform(raw, lambda xz: xz @ M + self.start)
        clip = self.parent.buffer(-.095, join_style=2)
        contours, shapes = [], []
        for poly in geo.get_parts(world.intersection(clip)):
            if poly.geom_type != 'Polygon' or poly.area < 1:
                continue
            q, rings = quantise(poly.simplify(.035))
            assert self.parent.contains(q) and all(q.disjoint(o) for o in shapes)
            shapes.append(q)
            contours.append(rings)
        assert shapes
        self.parent = geo.union_all(shapes)
        self.levels.append([round(y*10), contours])
        self.level = y
        return self

    def crown(self, colour=0x9ca6aa):
        if not self.levels:
            self.levels.append([self.first, []])
        record = self.levels[-1]
        assert len(record) == 2
        local = geo.transform(self.parent, lambda xz: (xz-self.start) @ M.T)
        cap = Crown(self.start, local, self.level, colour)
        record.extend([None, cap])
        return cap

    def pack(self, rings, h, base):
        for step in self.levels:
            if len(step)>3:
                step[3] = step[3].pack()
        return [signature(rings), h, round(base*10), self.first, None, self.levels]


def sapin(start, rings):
    # Two separate sports halls with a lower changing block between them.
    # The western strip along the southern hall is only one storey high.
    west = (-1,-1,65.9,34.1)
    east = (82.3,12,105,43.4)
    south = (67.1,55.8,101,101)
    p = Profile(start, rings, 170.4)
    p.tier(172.1, west, (82.3,12,105,56), (49,55.8,101,101))
    p.tier(174.5, west, east, south)
    p.tier(177.7, west, south)
    return p


def lippmann(start, rings):
    # The two lecture theatres are reached via single-storey links. Their
    # slope runs along the seats, falling nearly four metres towards the bar.
    bar = (29.7,-1,46,133)
    rooms = [(1.2,z,23.95,z+16) for z in [44,92.3]]
    p = Profile(start, rings, 173.5)
    p.tier(175.5, bar, *rooms)
    roof = p.crown(0xc9c6b9)
    for rect in rooms:
        roof.facet(rect, lambda u,v: 180.06 - .186*u)
    p.tier(182.8, bar)
    p.crown().plant((31.8,21,36,26.8,185.1), (37,21,42.5,23,184.6),
                    (34,30.5,40.5,33.6,184.7), (33.4,73,36.5,81,185.1),
                    (38,72.7,41.5,82,184.3), (33.2,99,36.2,108,185.2))
    return p


def braconnier(start, rings):
    main = (-1,28.8,113,43.7)
    room = (61,1.3,77,22.95)
    p = Profile(start, rings, 173.6)
    p.tier(175.6, main, room, (2.1,23.2,8.7,26.9), (103,23,110,27))
    p.crown(0xd0cec2).facet(room, lambda u,v: 180.03-.186*v)
    p.tier(182.7, main)
    return p


def grignard(start, rings):
    # The southern ribbon gallery is already a separate open arcade.
    # Align to its roof at 182.74 and leave its walkable passage untouched.
    main = (-1,15.1,110.2,32)
    amphi = (91.4,0,106.8,11.8)
    p = Profile(start, rings, 173.6)
    p.tier(176.3, main, amphi)
    p.crown(0xdddbcf).facet(amphi, lambda u,v: 177.94-.122*v)
    p.tier(182.8, main)
    p.crown().plant((4,19.5,17,20.3,184.2), (18.2,22,19.6,28.6,186),
                    (19.8,22,23.6,23.2,185.4), (23.9,22,25.4,28.6,186.1),
                    (19.8,26.8,23.6,28.7,185.7), (28.8,18.1,42.7,21.9,186.6),
                    (29,22.1,31.3,25.2,186.5), (31.7,23.7,42.1,25,186.1),
                    (26.1,27.2,46.6,28.5,184.2), (51.7,23.7,62.4,28.6,185.2),
                    (69,17.4,72.1,22.7,184.4), (84,23,91,24.3,184.5),
                    (85.6,17.1,86.6,21.8,186), (86.1,22.1,94.1,22.8,185.6),
                    (92.8,17.3,94.1,21.8,185.5), (101,21.5,104.7,26.4,185))
    return p


def astree(start, rings):
    # Three banks of nine folded strips, turned through 90 degrees on the
    # eastern wing. The west gallery runs on the low podium at 173.6 m.
    centre = (27,-1,45,77)
    bays = [(3.7,z,27.1,z+21.75) for z in (2,26.9,51.25)]
    p = Profile(start, rings, 173.6)
    p.tier(177.7, centre, *bays)
    c = p.crown(0xe4ddca)
    for x,z,X,Z in bays:
        c.folded(x,z,X-.25,Z,9,179,.69,along_x=True,peak=.16,gradient=.083)
    c.folded(32,0,43.8,75.6,29,177.94,.76,peak=.16,gradient=.03)
    c.plant((27.4,9.5,31.9,16.9,179.1), (27.5,17.4,30.1,22.1,178.8),
            (27.5,28.5,31.6,37.2,180), (27.5,38.2,31.6,44,179.3),
            (27.5,58.4,31.7,66.1,179.6), (27.5,68.6,30,72.4,179.1))
    return p


def pasteur(start, rings):
    # Low stair returns to the west. The elevations show plant standing
    # back from the parapet, with a taller double enclosure at the centre.
    p = Profile(start, rings, 171.5)
    p.tier(186.7, (2.95,-1,19,72))
    p.crown(0xa6acaa).plant(
        (5,1.8,16,5.9,189.3), (4.8,6.1,6.1,34.4,188.8), (9.9,6.1,11.1,34.4,189.2),
        (14.5,6.1,16.1,34.4,188.9), (11.4,7.3,14.2,16.9,188.3),
        (6.6,10.3,9.9,14.5,188.7), (6.7,17,9.8,23.1,188.4),
        (11.45,17.4,14.3,22.4,188.5), (11.3,23.5,14.2,31.8,187.9),
        (6.2,23.6,9.7,26.8,188.8), (6.2,27.1,9.7,31.4,188.7),
        (5,34.8,12.1,39.6,192.5), (12.3,34.8,15.9,39.6,189.8),
        (5.2,39.8,16,50.2,190.1), (5,50.6,16,53.8,189.2),
        (5,54.1,8.3,63.5,188.9), (9.5,54.1,10.8,63.5,189.4),
        (11.5,54.1,15.9,59.8,188.7), (11.6,60.3,15.9,63.5,189),
        (5,63.9,15.9,69.3,189.2))
    return p


def berthollet(start, rings):
    p = Profile(start, rings, 186.5)
    c = p.crown(0xa7adb0)
    c.plant((2,6,6.8,12.9,188.7), (6.9,6.3,8,9.7,188.8),
            (14.7,6.3,16.1,10.2,188), (19.8,13.2,26.6,15,188.1),
            (19.8,10.1,26.6,10.9,187.6), (21.5,5,26.6,6,187.7),
            (26.9,3.8,28.7,15.7,190.5), (29,4.1,40.5,6.7,189.8),
            (30.4,7.1,32.9,11.3,189.1), (30.2,11.7,39.8,14.3,189.2),
            (34.3,7.1,39.5,8.7,188.4), (41,4.8,43.8,14.3,190.3),
            (44.1,10.6,52.7,12.4,189.8), (47.4,3.3,52.4,4.7,189.6),
            (53,1.5,54.7,14.2,190.3), (55.2,8.4,58.4,12.8,189),
            (56.2,4.1,66.9,6,188.4), (58.8,8,68.3,14.6,189.8),
            (55.1,14.8,66.8,15.8,189.8), (68.6,3.8,70.1,15.4,190.4),
            (70.4,5.9,74.9,13.9,188.8))
    # Rows of metal uprights visible along the outer edges of the racks.
    for x in (27,31.8,37.5,42.7,53.7,58.6,64.4,69.3):
        for z in (1,16):
            c.facet((x,z,x+.39,z+.34),190.5)
    return p


def pascal(start, rings):
    # The projecting south stair and the lower landings are much lower
    # than the main laboratory. Only the lift core rises above 202 m.
    main = (-1,3.2,72.7,18.75)
    p = Profile(start, rings, 171.7)
    p.tier(173.1, (-1,-1,85,21))
    p.tier(182.8, main, (4.8,18.6,42.6,21), (72.5,10.4,85,16.4))
    p.tier(197.3, main)
    p.crown(0xa5abb1).plant(
        (.2,12.2,4.9,16.5,199.3), (9.1,13.6,15.9,15.7,199.2),
        (10.2,4.2,24.6,5.2,198.8), (15.8,7.8,24.8,9.3,200.3),
        (16.1,11.2,24.8,12.7,200.6), (25,5.6,26.4,15,200.8),
        (26.7,7.8,38.5,9.4,200.4), (26.7,10.7,38.4,13.1,201.1),
        (38.8,7.8,43.7,14.8,200.9), (44,7.9,46.6,9.3,199.9),
        (47.1,3.5,52.8,9.3,200.4), (47.1,9.6,52.8,17.6,202.9),
        (53.4,7.8,56.9,9.6,199.7), (56,10.1,57,14.7,199.5))
    return p


def verne(start, rings):
    # A low transverse hall separates the laboratory from the return
    # joining the adjacent block. Do not copy the full cornice across it.
    p = Profile(start, rings, 173.5)
    p.tier(174.5, (-1,-1,107.8,9.6), (-1,9.4,89.3,15.6), (102,11.5,118,20))
    p.tier(186.8, (-1,-1,89.5,15.6), (102,11.4,118,20))
    p.crown(0xb1b5b4).plant(
        (1,7,30.6,8.2,189.6), (1.1,8.4,3.3,9.9,189.4), (4.6,9,18.7,9.9,188.5),
        (6.8,2,7.8,6.8,189.6), (8.2,4,14.3,6.4,188.6), (6.8,10.1,7.8,13.6,189.3),
        (13.7,10.1,14.8,13.6,189.3), (14.6,2,15.6,6.8,189.4), (18.9,2,20.8,6.8,189.6),
        (18.9,8.4,24.5,10,189.6), (19.4,10.2,24.1,12.2,188.5), (23.3,2,25.2,6.8,189.4),
        (25.5,2,30.5,5.4,188.9), (24.8,9,30.5,10.3,189.5),
        (30.9,2,33.3,13.6,189.5), (33.6,3.1,40.7,5.3,189.2),
        (33.6,8.1,39.8,10,188.8), (42.6,4.1,47.3,7.7,189.3),
        (44.3,8.2,45.6,13.6,189.5), (48.5,2,53.5,9,189.4),
        (53.9,2,57.5,7,189.1), (57.9,3.4,61.7,5.8,189.3),
        (51.4,9.3,60.9,13.8,189.5), (56,7.2,81.1,9.1,189.6),
        (62,3.1,81.1,5,189.5), (63.2,5.2,68.6,7,189.1),
        (63.7,9.3,68.5,13.7,189.3), (74.4,9.5,81.1,13.6,188.6),
        (81.3,2.1,82.5,13.4,189.6), (82.7,7.2,86.2,9.1,189.7),
        (106,13.4,110.1,19.5,188.4),
        (113.6,12.6,114.6,19.4,189.5))
    return p


def dubois(start, rings):
    p = Profile(start, rings, 188.2)
    p.tier(190.5, (-1,-1,14,43))
    p.crown().plant((1,5,5.6,6.5,193.3), (9.4,3,12.4,8.1,193.7),
                    (.5,7.6,3.3,41.7,193.6), (3.6,10,9.7,11.9,193.8),
                    (3.6,12.4,5.2,32,193.5), (5.6,17.1,9.9,24.7,193.4),
                    (5.6,26.1,9.9,32,193), (3.6,32.6,9.6,34.3,193.7),
                    (6.4,34.8,9.8,39,192.8), (10.2,10.5,12.4,39.8,192.9),
                    (3.6,40.2,12.3,41.8,193.8))
    return p


def enssib(start, rings):
    p = Profile(start, rings, 171.7)
    diagonal = [(-1,23),(37,-2),(48,12.5),(23.9,30.2),(32.2,41.7),
                (41,39),(40,49),(21,56)]
    bar = (29.3,40.5,100.8,56.5)
    p.tier(173.8, diagonal, bar, (95.4,30.2,105,42))
    p.tier(178.1, diagonal, bar)
    p.crown(0xc8c5bd).facet([(9.4,28.6),(17.3,22.7),(24.4,32.4),
                              (17.1,38),(14,33.9),(13.2,34.4)],180.9)
    p.tier(179.6, bar)
    p.crown().plant((30.5,46.6,40.5,51.9,181.6), (29.5,52.4,40.8,55.7,183.2),
                    (41,42.1,77.7,43,180.8), (45.3,45.9,60.9,50.9,181),
                    (76.4,43.3,77.8,54.1,181), (78.6,45.9,84,50.5,181))
    return p


def cetiat(start, rings):
    # Seven sawtooth bays, with the narrow steeper side to the north.
    hall = (-1,19.5,53,71.9)
    p = Profile(start, rings, 172.8)
    p.tier(176.9, hall, (18.7,0,36,16))
    p.tier(180.9, hall)
    p.crown(0xced0c9).folded(-1,19,53,71.9,7,181.03,1.3,peak=.17)
    return p


def darwin(start, rings):
    p = Profile(start, rings, 174.7)
    p.tier(178.7, (-1,3.54,249,19))
    p.tier(182.5, (4.65,3.54,244,19))
    p.crown().plant((73.8,10.8,81.1,15.1,184.6), (127.9,11.9,136,15.8,183.7),
                    (175.4,11.3,178.7,15.9,184.1), (200,8.3,208,10,184.2),
                    (204.8,10.4,209,15.2,183.9))
    return p


def lederer(start, rings):
    p = Profile(start, rings, 182.8)
    p.crown().plant((3.5,3.6,6.1,6.7,184.5), (8.3,3.6,10.9,6.7,184.5),
                    (12,3,16.3,6.9,185))
    p.tier(186.2, (-1,9.9,26,56))
    p.crown().plant((2.7,14.7,16.2,28.1,188.7),
                    (3,38.5,16.2,51.2,188.7), (16.6,10.2,19.5,51.1,188),
                    (20.6,11.2,22,51.8,187.4))
    return p


def jacquard(start, rings):
    # The rooflights have *diamond* bases. The triangular infills between
    # them stay horizontal. Clip the outer rows to the actual auditorium.
    p = Profile(start, rings, 177.1)
    bar = (-1,-1,130,12.3)
    p.tier(183.7, bar, (49,15.65,101.4,38.2))
    c = p.crown(0x899aa3)
    for i in range(10):
        for j in range(4):
            x, z = 52.15+5.25*i, 18.7+5.25*j
            d = 2.56
            corners = [(x-d,z), (x,z+d), (x+d,z), (x,z-d)]
            for a,b in zip(corners,corners[1:]+corners[:1]):
                c.facet([a,b,(x,z)], lambda u,v: 186.44-1.026*(abs(u-x)+abs(v-z)))
    p.tier(185, bar)
    p.crown().plant((9.6,3,13.3,10.2,186.9), (67.5,5.1,79.7,10.8,187.3),
                    (70.8,1.4,78.6,4.4,188), (88.4,1.2,97.7,3.5,188.1),
                    (91.8,3.8,97.6,6.3,188.8), (89.7,7.2,95.3,9.4,186.9))
    return p


def cnrs(start, rings):
    p = Profile(start, rings, 173.8)
    bar = (-1,-1,19,139)
    p.tier(176.9, bar, (13,3,41.8,23))
    p.tier(184.5, [(0,0),(13.6,0),(13.6,68.3),(19,68.3),(19,139),(0,139)])
    p.crown(0xc4c3b9).plant((8,0,13.7,11.4,187.7), (2,48.5,12.6,68.1,187.6),
                            (5.7,68.6,13.4,72.4,188), (11.5,99.8,15.7,104.1,186.9))
    return p


def cei(start, rings):
    # T-shaped glazed atrium at the centre of the three upper wings.
    p = Profile(start, rings, 173.4)
    p.tier(182.4, (9.1,14.3,30,34.9), (29,16.1,40.5,33.3),
           (37.5,-1,59,50), (36.2,12.6,38,36.3))
    c = p.crown(0x546979)
    c.folded(29.3,16,37.6,33.4,1,183,2.77,along_x=True)
    c.folded(37.8,20.1,50.9,29,1,183,2.77)
    c.plant((17.8,21,23,24,185.6), (49,8.9,52,13.9,185.4),
            (49,35.3,52,40.1,185.4))
    return p


def garages(start, rings):
    p = Profile(start, rings, 172.1)
    roof = p.crown(0xcbb1a5)
    # This ridge is on the Lyon street grid instead of the campus grid.
    for sign in (-1,1):
        half = [(8.03 - .327*v + d,v) for d,v in [(0,-1),(4*sign,-1),(4*sign,21),(0,21)]]
        roof.facet(half, lambda u,v: 173.79-.38*abs(u+.327*v-8.03))
    return p


def lissmann(start, rings):
    p = Profile(start, rings, 171.6)
    hall = (-1,-1,78,32.15)
    p.tier(173.1, hall, (1.5,31.6,42.4,34.3))
    p.tier(179.1, hall)
    p.crown(0xbcaca2).folded(0,0,45.55,24,18,179.91,.73,along_x=True,peak=.2)
    p.tier(181.5, (55.55,-1,78,31.4))
    p.crown(0xa9826c).folded(55.55,0,77,31.4,12,181.65,.66,peak=.26,gradient=.066)
    return p


def polytech(start, rings):
    # Round lecture hall in the re-entrant south-west corner. Limit the
    # circular upstand to the old outline rather than widening its podium.
    p = Profile(start, rings, 179.4)
    c = p.crown(0xcfcec6)
    c.clip = c.clip.intersection(geo.box(-1,14.4,27.1,34))
    theta = np.arange(32)*2*np.pi/32
    drum = np.column_stack([16.36+9.58*np.cos(theta),23.48+9.58*np.sin(theta)])
    c.facet(drum,179.81)
    west = (-1,-1,58,14.2)
    east = (27.35,14,52.4,29.9)
    p.tier(182.6, west, east, (27.35,29.7,53,44))
    p.tier(186.3, west, east, (27.35,29.7,48,41), (41.3,40.8,43.2,44),
           (51.05,29.5,53,43.1), (47.8,36.8,52.9,38), (47.8,41.9,52.9,43))
    p.crown().plant((5,8,27,13.3,187.1), (28,10,35.8,11.3,187.8),
                    (28,16,35.8,17.1,187.7), (28,26.8,35.8,28.1,187.7),
                    (36.2,28,51.4,29.5,187.4), (37,29.8,38,38.8,187.4))
    return p


def omega(start, rings):
    p = Profile(start, rings, 173.6)
    p.tier(186.4, (1,5.9,18,99))
    p.crown().plant((5.6,8.1,12.4,12.4,188.4), (3.4,18.1,4.7,66.8,187.5),
                    (5.1,26.5,9.3,27.7,187.4), (9.9,26.4,16.3,28.1,190.3),
                    (10,28.2,10.6,49,190.5), (15.95,28.2,16.5,49,190.5),
                    (13,28.2,15.8,32.8,189.1), (10.8,33,15.5,34.4,189.7),
                    (11.4,34.6,13.7,43.3,190.2), (10.8,43.5,15.8,44.1,190.4),
                    (10.8,44.4,15.8,48.7,189.3), (5,78.6,10.3,82.4,188.7),
                    (9.7,92.6,14.4,95.3,188.4))
    return p


def germain(start, rings):
    p = Profile(start, rings, 177.1)
    p.crown(0xc8beac).facet((4.8,0,7.3,3.35),183.8)
    p.tier(187.6, (-1,3.5,35,41))
    p.crown().plant((2.1,8.1,17,11.8,190.4), (2.1,12,3.1,35.7,190.1),
                    (3.3,12,13.9,19.7,190.5), (12.3,19.8,14,35.8,190),
                    (3.3,19.9,4.9,23.9,190.35), (5,21.9,9.2,23.8,190.3),
                    (8.5,23.9,12.1,25.9,190.4), (6.2,24,8.3,28.1,190.4),
                    (6.2,28.2,12.1,30.1,189.8), (3.3,24.3,5,32.5,189.7),
                    (3.3,35,12.1,36,190.4))
    return p


def ferrand(start, rings):
    p = Profile(start, rings, 177.1)
    p.tier(188.4, (-1,3.62,20,42))
    p.crown().plant((3.2,5.8,14.6,7.3,190.5), (3.2,7.6,5.1,24.8,190.4),
                    (6.1,7.6,8.6,16.9,191.6), (6.1,17.3,11.5,19.7,191.3),
                    (5.3,20,8.6,27.8,191.5), (1.1,25,5,28.6,190.5),
                    (10.1,7.5,11.5,17,190.2), (10.1,20.1,11.7,32.2,189.6))
    return p


BUILDERS = {fn.__name__:fn for fn in (
    sapin, pasteur, berthollet, grignard, astree, lippmann, pascal, verne, braconnier,
    enssib, cetiat, darwin, lederer, dubois, jacquard, cnrs, cei, garages, omega, germain,
    ferrand, lissmann, polytech)}


def build(name, start, rings):
    if name in LOW_ROOFS:
        return Profile(start, rings, LOW_ROOFS[name])
    return BUILDERS[name](start, rings)


def verify(name, rings, steps):
    """Recheck containment on the exact coordinates recovered by the game."""
    parent = polygon(rings)
    below = None
    for level, parts, *extra in steps:
        if parts:
            outlines = geo.union_all([polygon(k) for k in parts])
            assert parent.contains(outlines), name
            if below is not None:
                assert below.intersection(outlines).area < .001, name
            parent = outlines
        below = None
        if extra:
            points, indices = extra[1][:2]
            xyz = np.array(points)/[10000.,100.,10000.]
            assert xyz[:,1].min() > level/10, name
            patches = [geo.Polygon(xyz[tri][:,[0,2]]) for tri in np.array(indices).reshape(-1,3)]
            below = geo.union_all(patches)
            assert min(p.area for p in patches) > .0001, name
            assert sum(p.area for p in patches) - below.area < .001, name
            assert parent.contains(below), name


def generate():
    data = {}
    assert set(SITES)==BUILDERS.keys()|LOW_ROOFS.keys()
    for name, start, rings, h, datum in sites(SITES):
        key, uid = SITES[name]
        profile = build(name, start, rings)
        assert profile.first / 10 > datum + 2
        entry = profile.pack(rings, h, datum)
        verify(name, rings, entry[5])
        data.setdefault(key,{})[uid] = entry
    packed = {}
    for k, entries in sorted(data.items()):
        raw = json.dumps(entries, sort_keys=True, separators=(',',':')).encode('ascii')
        packed[k] = base64.b64encode(zlib.compress(raw, 9)).decode('ascii')
    return 'export default ' + json.dumps(packed, separators=(',',':')) + '\n'


def compare(after):
    """Restrict the two actual roof audits to the same 30 campus outlines."""
    from doua_survey import OUT, study
    _, buildings, _ = study()

    def report(tag):
        with (OUT/(tag+'.csv')).open(encoding='utf-8-sig') as file:
            return {int(r['id']): r for r in csv.DictReader(file)}

    original, revised = report('terraced'), report(after)
    total = np.zeros(3,dtype=int)
    seen = set()
    for name, _, rings, *_ in sites(SITES):
        shape = polygon(rings)
        common, osm = max((shape.intersection(p).area,key) for p,key,*_ in buildings
                          if shape.intersects(p))
        assert common > shape.area*.84 and osm not in seen, name
        seen.add(osm)
        a, b = original[osm], revised[osm]
        assert a['measured']==b['measured']
        row = tuple(map(int,(a['measured'],a['score'],b['score'])))
        print(f'{name:17s} {osm:10d}  measured={row[0]:6d}  errors={row[1]:5d} -> {row[2]:5d}')
        total += row
    print('Measured / missing or >2.5 m before / after:', *total)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--plates', action='store_true')
    mode.add_argument('--mesh', action='store_true')
    mode.add_argument('--dry-run', action='store_true')
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--audit', metavar='TAG')
    parser.add_argument('sites', nargs='*')
    args = parser.parse_args()
    if args.plates or args.mesh:
        inspect(args.sites or SITES, args.mesh)
    elif args.audit:
        compare(args.audit)
    else:
        if args.sites:
            parser.error('site selection only applies to --plates and --mesh')
        data = generate()
        print(len(SITES), 'surveys,', len(data), 'bytes')
        if args.check:
            assert OUTPUT.read_text('ascii') == data, 'Stale campus volumes'
        elif not args.dry_run:
            OUTPUT.write_text(data, encoding='ascii', newline='\n')
