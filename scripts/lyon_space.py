"""Spatial reconciliation with the actual road surface, before packing the map."""
from collections import Counter
import math
import subprocess
from pathlib import Path
import numpy as np
import shapely as geo
from lyon_profiles import measure
from lyon_sources import root


class Carriageways:
    def __init__(self):
        # Re-evaluate the road solver after every change of profile. Without
        # this step an old footprint cache can resurrect yesterday's overlaps.
        subprocess.run(['node','scripts/road-reserve.mjs'],check=True)
        a = np.fromfile(root/'road-reserve.f32', '<f4').reshape(-1,14).astype(float)
        self.data = a
        start = a[:,0:2]
        end = a[:,3:5]
        lr = a[:,8:10]*(a[:,6:7]+.24)
        rr = a[:,10:12]*(a[:,7:8]+.24)
        rings = np.stack([start-lr,start+lr,end+rr,end-rr],axis=1)
        self.corridors = geo.polygons(rings)
        bad = ~geo.is_valid(self.corridors)
        self.corridors[bad] = geo.convex_hull(self.corridors[bad])
        self.index = geo.STRtree(self.corridors)
        self.stats = Counter()

    def footprints(self, polygon, base, height, clearance):
        """Keep upper galleries and porte-cochères. Trim only a conflicting
        ground footprint. Return the fragments plus the original upper outline
        when a road actually goes through a building."""
        nearby = self.index.query(polygon,predicate='intersects')
        if not len(nearby):
            return [(polygon,clearance,None)]
        rows = self.data[nearby]
        ymin = np.minimum(rows[:,2],rows[:,5])
        ymax = np.maximum(rows[:,2],rows[:,5])
        # Do not cut buildings above an underground bore or below a flyover.
        keep = (base+height > ymin) & (base+clearance < ymax+4.15)
        keep &= ((rows[:,13].astype(int)&2)==0)|(base < ymax+3.1)
        if not np.any(keep):
            return [(polygon,clearance,None)]
        obstruction = geo.union_all(self.corridors[nearby[keep]])
        safe = polygon.difference(obstruction)
        if polygon.area-safe.area < .1:
            return [(polygon,clearance,None)]
        self.stats['adjusted']+=1
        parts = [p.simplify(.075) for p in geo.get_parts(safe) if p.geom_type=='Polygon' and p.area>4]
        # If the axis crosses a block or passage, retain its complete roof
        # and upper facade, resting on the two remaining ground floor parts.
        arcade = min(height-.8,max(4.5,max(ymax[keep])-base+4.45))
        if (len(parts)>1 or safe.area < polygon.area*.80) and height>=6.5 and safe.area>22 and arcade>=4.2:
            self.stats['passages']+=1
            return [(polygon,arcade,parts)]
        if not parts:
            self.stats['removed']+=1
        return [(p,clearance,None) for p in parts]

    def spans(self, paths, ground):
        """Assign a continuous profile to an entire bridged OSM way before
        tile splitting. Ground samples under the middle of a bridge belong
        to its lower level, often a river. Never use them for the top deck."""
        coords=[]
        limits={}
        for i,(k,path,w,bridge,name) in enumerate(paths):
            if not bridge:
                continue
            start=len(coords)
            coords.extend(path.segmentize(4).coords)
            limits[i]=(start,len(coords))
        pts = np.array(coords)
        floor,deck = measure(*pts.T)
        result = {}
        joints = {}
        for i,(a,b) in limits.items():
            for v in (a,b-1):
                key=tuple(pts[v])
                height = ground(*key)
                if math.isfinite(floor[v]):
                    height=floor[v]
                if math.isfinite(deck[v]) and height-.6<deck[v]<height+12:
                    height=deck[v]
                joints[key]=height
        for i,(a,b) in limits.items():
            idx = np.arange(a,b)
            h = deck[a:b].copy()
            points = pts[a:b]
            d = np.r_[0,np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))]
            if d[-1]<.05:
                continue
            h[0]=joints[tuple(points[0])]
            h[-1]=joints[tuple(points[-1])]
            line = h[0]+(h[-1]-h[0])*d/d[-1]
            keep = np.isfinite(h)&(h>line-.75)&(h<line+min(6.,d[-1]*.08))
            h = np.interp(d,d[keep],h[keep])
            # A metal parapet or a tram roof can be a coherent set of returns.
            # Discard peaks that require impossible grades on the track.
            slope=.085 if paths[i][0] in ('tram','rail') else .18
            for _ in range(3):
                for j in range(1,len(idx)-1):
                    h[j]=min(h[j],h[j-1]+slope*(d[j]-d[j-1]))
                for j in range(len(idx)-2,0,-1):
                    h[j]=min(h[j],h[j+1]+slope*(d[j+1]-d[j]))
            result[i]=(points.tolist(),np.rint(h*10).astype(int).tolist())
        return result
