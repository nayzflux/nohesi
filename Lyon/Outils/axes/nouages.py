"""Cohérence des voies d'altitude distincte à l'entrée d'un ouvrage."""
from __future__ import annotations
from maillage import *


def retablir(layers,grouped,gates):
    # La découpe de raccord d'un ouvrage a priorité sur la chaussée qui le
    # prolonge exactement à la même altitude. Une bretelle indépendante qui
    # passe en dessous ou au-dessus conserve toute sa largeur projetée.
    corrected=defaultdict(list)
    for level,sections in gates.items():
        if level not in layers:
            continue
        additions=[]
        zones=[]
        for gate in sections:
            if gate.a!=level or gate.b not in layers:
                continue
            footprint=gate.region(-.15,min(8.,gate.width+1.6),.5).intersection(layers[gate.b])
            if footprint.area<.001:
                continue
            point=sh.Point(gate.xyz[:2])
            for r in grouped[level]:
                if r.line.distance(footprint)>r.h+.005:
                    continue
                s=r.line.project(point)
                z=np.interp(s,r.s,r.p[:,2])
                if abs(z-gate.xyz[2])<.80:
                    continue
                if point.distance(r.line)<.04:
                    continue
                part=r.planar().intersection(footprint)
                if part.area>.002:
                    additions.append(part)
                    zones.append((r,part.buffer(4.5),float(gate.xyz[2])))
        if additions:
            layers[level]=union([layers[level],*additions])
            corrected[level]=zones
    return corrected


def protege(xy,z,zones):
    for road,patch,alt in zones:
        sh.prepare(patch)
        k=np.flatnonzero(sh.intersects_xy(patch,xy[:,0],xy[:,1]))
        if not len(k):
            continue
        points=sh.points(xy[k])
        distance=sh.distance(road.line,points)
        chain=sh.line_locate_point(road.line,points)
        h=np.interp(chain,road.s,road.p[:,2])-.013*(np.sqrt(distance**2+.09)-.30)
        keep=(distance<road.h+.16)&(abs(h-alt)>.60)
        z[k[keep]]=h[keep]
    return z

