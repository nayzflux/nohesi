"""Follow the OSM bank on the 4m game TIN, including islands and canal locks.

Only the mixed cells require additional polygons. The game rasterizes open
water itself. Integer decimetres keep both sides of each 240m seam identical.
"""
import numpy as np
import shapely as geo
from lyon_sources import extent


def water_levels(p, grid):
    # A single level for a lake, lock or port. On the Rhône use a smoothed
    # quantile of surface heights along its course, shared at tile edges.
    x0,z0,x1,z1=p.bounds
    step=4 if p.area<150000 else 10
    z,x=np.mgrid[z0:z1:step,x0:x1:step].reshape(2,-1)
    keep=geo.contains_xy(p,x,z)
    x,z=x[keep],z[keep]
    if not len(x):
        point=p.representative_point()
        x,z=np.array([point.x]),np.array([point.y])
    levels=grid[np.rint((z+5760)/2).astype(int).clip(0,6720),
                np.rint((x+5760)/2).astype(int).clip(0,6480)]
    value=np.quantile(levels,.3)
    if p.area<600000 or np.ptp(levels)<.15:
        return lambda z: round((value+.04)*10)
    ids=np.arange(-5760,7681,240)
    zs=[]
    ys=[]
    for mid in ids:
        mask=np.abs(z-mid)<300
        if np.sum(mask)<8:
            continue
        zs.append(mid)
        ys.append(np.quantile(levels[mask],.25))
    # Local artefacts (a bridge or a boat) should not create a ridge of water.
    if len(ys)<2:
        return lambda z: round((value+.04)*10)
    levels=np.minimum.accumulate(ys)
    return lambda z: round((np.interp(z,zs,levels)+.04)*10)


def coastline(tiles, size, rings):
    # Mark the exact complement, not a series of independent ribbons whose
    # normals disagree as the shoreline bends. Use the already packed outline.
    result={}
    for key,contents in tiles.items():
        water=[geo.Polygon(np.reshape(parts[0],(-1,2))/10,
                           [np.reshape(r,(-1,2))/10 for r in parts[1:]]).buffer(0)
               for k,parts,*_ in contents[0] if k=='water']
        if not water: continue
        surface=geo.union_all(water)
        x0=round(key/1000)*size
        z0=(key-round(key/1000)*1000)*size
        z,x=np.mgrid[z0:z0+size:4,x0:x0+size:4].reshape(2,-1)
        cells=geo.box(x,z,x+4,z+4)
        geo.prepare(surface)
        border=geo.intersects(surface,cells)&~geo.covers(surface,cells)
        pos=np.flatnonzero(border)
        cut=geo.difference(cells[pos],surface,grid_size=.1)
        fragments=[]
        for i,patch in zip(pos,cut):
            if patch.area>15.99:
                continue
            parts=[]
            for piece in geo.get_parts(patch):
                if piece.geom_type=='Polygon' and piece.area>.004:
                    parts.append(rings(piece))
            fragments.append([int(i),parts])
        if fragments:
            result[key]=fragments
    print('Shoreline',len(result),'tiles',sum(len(v) for v in result.values()),'mixed cells',flush=True)
    return result
