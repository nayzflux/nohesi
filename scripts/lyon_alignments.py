"""Local engineering corrections for places where axes do not follow the kerbs.

Coordinates are local metres. Keep IGN endpoints that connect with other streets;
the extra plan controls come from OSM and the surveyed easting/northing grid.
"""
import math
import numpy as np


def perrache(x,z):
    return .9103*(x+647)+.4139*(z-863), -.4139*(x+647)+.9103*(z-863)


# On the M6 the linework converges at the eastern mouth of the interchange,
# to less than the combined width of the two carriageways. Align each bore
# to its own axis. Taper along both approaches, retaining identical coordinates
# at the ends of the ways. Never apply the offset to a crossing surface street.
def straight_bores(ways):
    axis={}
    for pts,_,t in ways:
        if int(t['POS_SOL'])>=0:continue
        u,v=perrache(*pts[0])
        U,V=perrache(*pts[-1])
        if min(u,U)<-6 or max(u,U)>255 or abs(u-U)<175 or max(abs(v),abs(V))>42:continue
        rows=[(-28.45,-27.9),(-18.05,-18.45),(-8.1,-8.6),(.2,.52),
              (9.75,9.43),(19.52,20.),(37.56,38.38)]
        left,right=min(rows,key=lambda a:abs(sum(a)-v-V))
        for x,z in pts:
            s,d=perrache(x,z)
            delta=left+(right-left)*s/250.-d
            axis[(x,z)]=(-.4139*delta,.9103*delta)
    if not axis:return
    for pts,_,_ in ways:
        if not (pts[0] in axis or pts[-1] in axis):continue
        offset=np.array([axis.get(p,(0,0)) for p in pts])
        if not all(p in axis for p in pts):
            d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
            if d[-1]<.01:continue
            u=np.clip(d/min(31.,d[-1]),0.,1.)
            v=np.clip((d[-1]-d)/min(31.,d[-1]),0.,1.)
            offset=(1-u[:,None])*offset[0]+(1-v[:,None])*offset[-1]
        pts[:]=[(float(x),float(z)) for x,z in np.array(pts)+offset]


def switchback(pts, heights, name):
    """Minimes / Farges. The IGN hairpin cuts across the retaining wall.

    The lower and upper streets are connected around the foot of the stairs,
    not midway along the wall. Controls follow OSM 35016657, 280834359 and
    4298020. Fillet the end between the two kerbs, clear of the steps of 4298019.
    Preserve the junction with the street above, not the stairway.
    """
    if name!='Rue des Farges':return
    lower=math.dist(pts[-1],(-913.4,20.3))<.2
    upper=math.dist(pts[0],(-913.4,20.3))<.2
    if not (lower or upper):return
    pivot=(-924.9,29.52)
    if lower:
        control=[pts[0],(-896.72,10.06),(-900.95,11.35),(-904.95,13.56),
                 (-907.73,15.17),(-912.6,18.96),(-919.78,25.64),
                 (-922.54,29.15),(-923.37,29.69),(-924.14,29.79),pivot]
        end_y=heights[0],231.13
    else:
        control=[pivot,(-925.64,28.83),(-925.85,27.85),(-925.51,26.8),
                 (-922.66,23.29),(-910.55,9.60),(-908.37,4.90),
                 (-906.89,.69),(-902.4,-25.0),(-902.,-32.4),pts[-1]]
        end_y=231.13,heights[-1]
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(control,axis=0),axis=1))]
    pts[:]=control
    heights[:]=np.interp(d,[0,d[-1]],end_y).tolist()
    # Service access to a pedestrian street, one narrow lane and a paved
    # edge alongside the houses. Retain the protected pedestrian side.
    return [8,4,10,0,0,31] if lower else [5,8,10,0,0,31]
