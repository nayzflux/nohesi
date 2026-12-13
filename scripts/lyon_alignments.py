"""Local engineering corrections for places where axes do not follow the kerbs.

Coordinates are local metres. Keep IGN endpoints that connect with other streets;
the extra plan controls come from OSM and the surveyed easting/northing grid.
"""
import math
import json
from pathlib import Path
import numpy as np


overrides = json.loads(Path(__file__).with_name('road-overrides.json').read_text(encoding='utf-8'))


def local_frame(spec,x,z):
    x0,z0=spec['origin']
    dx,dz=spec['direction']
    return dx*(x-x0)+dz*(z-z0), -dz*(x-x0)+dx*(z-z0)


def straight_bores(ways):
    for spec in overrides['bores']:
        align_bores(ways,spec)


def align_bores(ways,spec):
    dx,dz=spec['direction']
    start,end,margin=spec['extent']
    axis={}
    for pts,_,t in ways:
        if int(t['POS_SOL'])>=0:continue
        u,v=local_frame(spec,*pts[0])
        U,V=local_frame(spec,*pts[-1])
        if min(u,U)<start or max(u,U)>end or abs(u-U)<spec['minSpan'] or max(abs(v),abs(V))>margin:continue
        left,right=min(spec['axes'],key=lambda a:abs(sum(a)-v-V))
        for x,z in pts:
            s,d=local_frame(spec,x,z)
            delta=left+(right-left)*s/spec['length']-d
            axis[(x,z)]=(-dz*delta,dx*delta)
    if not axis:return
    for pts,_,_ in ways:
        if not (pts[0] in axis or pts[-1] in axis):continue
        offset=np.array([axis.get(p,(0,0)) for p in pts])
        if not all(p in axis for p in pts):
            d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
            if d[-1]<.01:continue
            u=np.clip(d/min(spec['taper'],d[-1]),0.,1.)
            v=np.clip((d[-1]-d)/min(spec['taper'],d[-1]),0.,1.)
            offset=(1-u[:,None])*offset[0]+(1-v[:,None])*offset[-1]
        pts[:]=[(float(x),float(z)) for x,z in np.array(pts)+offset]


def switchback(pts, heights, name):
    for spec in overrides['switchbacks']:
        if name!=spec['name']:continue
        lower=math.dist(pts[-1],spec['match'])<.2
        upper=math.dist(pts[0],spec['match'])<.2
        if not (lower or upper):continue
        pivot=tuple(spec['pivot'])
        if lower:
            control=[pts[0],*map(tuple,spec['lower']),pivot]
            end_y=heights[0],spec['pivotY']
        else:
            control=[pivot,*map(tuple,spec['upper']),pts[-1]]
            end_y=spec['pivotY'],heights[-1]
        d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(control,axis=0),axis=1))]
        pts[:]=control
        heights[:]=np.interp(d,[0,d[-1]],end_y).tolist()
        return list(spec['sections'][0 if lower else 1])
