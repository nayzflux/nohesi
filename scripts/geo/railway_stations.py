"""Reproduce the three station plans in game metres, including 2018 CityGML
owners, 2023 orthophoto and 25cm LiDAR grids from the shared roof cache.

Run python scripts/geo/railway_stations.py from the repository root. Add
--owners to update the tiny suppression masks after a CityGML reimport.

The JS models are hand-built against these survey plans. Tile masks only
replace whole components at Perrache and Part-Dieu, never road geometry.
Saint-Paul keeps its original landmark and collision owner. Its front,
south side and rear are projected from the local landmark_scan.py sample,
at 22 pixels/m. Pixel (264,0) is each facade's left datum, height 198 m
IGN69. In the 25 cm grid the south canopy ridge runs from u=-119 to -24,
Y=179.58. Lower returns over the tracks (around Y=177.9) coincide with
trains parked on the orthophoto. Exclude these from stationary geometry.

Run railway_stations_check.py after this script for the raster comparison
and node --test test/railway-stations.test.js for road and gauge checks.
Changes to imported railway centrelines require checking the platform
cross sections manually against the new axes. No script changes a route.

Grand Lyon 2018 CityGML and 2023 orthophoto, Grand Lyon / CRAIG 2023
LiDAR (Licence Ouverte). The game contains no photographic texture.
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys

sys.path.append(str(Path(__file__).resolve().parents[1]))
from roof_source import Patch, block, cv, footprint_key, np, source
from facade_common import CITYGML, local

CACHE = Path(os.environ.get("LYON_STATIONS", "F:/lyon-work/railway-stations"))
SITES = {
    'perrache': ((-716.5, 1006.7), 30.75, (-100, -90, 300, 90), {-2996: [4, 5]}),
    'part-dieu': ((2008, -310), 2.45, (-50, -120, 200, 190), {7998: [0, 1, 2, 3, 4], 7999:[1]}),
    'saint-paul': ((-523.78,-925.43), 42.1, (-190,-30,50,60), {-3004:[42]}),
}


def perrache():
    # The district blocks include surrounding buildings and fill the train
    # shed down to the road. Compare the full-resolution heritage inventory.
    path = CITYGML / 'LYON_2EME_2018/19_GARE_PERRACHE.gml'
    coords = re.findall(r'<gml:posList>(.*?)</gml:posList>',path.read_text("utf8"),re.S)
    points = np.concatenate([np.fromstring(s,sep=' ').reshape(-1,3) for s in coords])
    origin, angle, *_ = SITES['perrache']
    a = np.deg2rad(angle)
    plan = (np.column_stack(local(*points[:,:2].T))-origin) @ np.array([
        [np.cos(a),-np.sin(a)], [np.sin(a),np.cos(a)]])
    print("Gare Perrache CC46",len(coords),"rings",plan.min(0).round(2),
          plan.max(0).round(2),np.percentile(points[:,2],[0,100]).round(2))


def saint_paul():
    # The 2018 CityGML landmark (128) already provides the complicated
    # mansard and dormers. Locate its additional details against the local
    # 2023 photomesh sample collected by landmark_scan.py.
    archive = Path(os.environ.get('LYON_MESH','F:/lyon-work/mesh-2023')).parent/'landmark/128.npz'
    if not archive.exists():
        return
    with np.load(archive) as src:
        tri, rgb = src['tri'],src['rgb']
    for label,A,B in [
        ('front',(-508.408,-906.818),(-509.422,-918.72)),
        ('south',(-542.88,-900.94),(-508.72,-898.80)),
        ('rear',(-523.78,-925.43),(-540.47,-906.96))
    ]:
        d=np.subtract(B,A)
        d/=np.linalg.norm(d)
        n=np.array([-d[1],d[0]])
        projected = (tri[:,:,[0,2]]-A) @ np.array([d,n]).T
        depth=projected[:,:,1].mean(1)
        view=np.zeros((600,1200,3),'uint8')
        xy=np.stack([(projected[:,:,0]+12)*22,(198-tri[:,:,1])*22],axis=2).round().astype('i')
        for i in np.argsort(depth):
            if depth[i]<-4:continue
            cv.fillConvexPoly(view,xy[i],rgb[i,::-1].tolist())
        cv.imwrite(str(CACHE/f"saint-paul-{label}.png"),view)


def masks(models):
    # Each control point is near one vertex of the shell being replaced.
    # Select complete connected components so that unrelated buildings within
    # the same CityGML record retain their original survey and triangle IDs.
    marks = {
        -2996:{4:[(104,19)],5:[(0,0)]},
        7998:{0:[(0,23)],1:[(145,15)],2:[(1,1),(1,-4)],
              3:[(110,-50),(112,24),(122,31),(122,60)]},
    }
    data = {}
    for name,(origin,angle,_,groups) in SITES.items():
        a = np.deg2rad(angle)
        m = np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
        for key in groups.keys() & marks.keys():
            rows = block(models,key)
            data[key] = {}
            for i, controls in marks[key].items():
                bridge,xyz,indices = rows[i]
                assert not bridge
                plan = (np.asarray(xyz).reshape(-1,3)[:,::2]/10-origin) @ m
                components = []
                tri = np.array(indices).reshape(-1,3)
                for t in tri:
                    vertices = set(t)
                    for part in components[:]:
                        if vertices & part:
                            components.remove(part)
                            vertices |= part
                    components.append(vertices)
                chosen = set()
                for point in controls:
                    distance = np.linalg.norm(plan-point,axis=1)
                    seed = distance.argmin()
                    assert distance[seed]<5 and seed not in chosen, (key,i,point,plan[seed])
                    chosen |= next(part for part in components if seed in part)
                removed = np.isin(tri[:,0],list(chosen))
                cuts = np.flatnonzero(np.diff(np.r_[False,removed,False])).tolist()
                digest = 2166136261
                for v in xyz + indices:
                    digest = (digest ^ (v & 65535))*16777619 & 0xffffffff
                data[key][i]=[digest,cuts]
                print("Replace",name,key,i,int(removed.sum()),"of",len(tri),"triangles")
    return data


def grid(view, limits, scale):
    l,t,r,b = limits
    for x in range(l,r,10):
        for z in range(t,b,10):
            cv.circle(view, ((x-l)*scale,(z-t)*scale), 1, (0,150,255), -1)
        cv.putText(view, str(x), ((x-l)*scale,15), 0,.36,(160,255,255))
    for z in range(t,b,10):
        cv.putText(view, str(z), (2,(z-t)*scale), 0,.36,(160,255,255))
    return view


def plans(name, site, models, tiles, scale=4):
    origin, angle, limits, groups = site
    a = np.deg2rad(angle)
    m = np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    l,t,r,b = limits
    bounds = np.array([[l,t],[l,b],[r,b],[r,t]]) @ m + origin
    patch = Patch(bounds, .25, 1)
    shape = ((r-l)*scale, (b-t)*scale)
    matrix = np.column_stack([m.T / (scale * patch.step),(bounds[0]-patch.start)/patch.step])
    def rotate(img):
        return cv.warpAffine(img,matrix,shape,flags=cv.WARP_INVERSE_MAP|cv.INTER_NEAREST)
    photo = rotate(patch.get())
    height = rotate(patch.get(True)) * .01
    topo = cv.applyColorMap(np.clip((height-164)*7,0,255).astype('uint8'),cv.COLORMAP_TURBO)
    topo[height<140]=32
    def write(label,img):
        cv.imwrite(str(CACHE / f"{name}-{label}.png"),grid(img,limits,scale))
    def local(points):
        return (points - origin) @ m.T
    def pixels(plan):
        return np.rint((plan-[l,t])*scale).astype('i')
    write("ortho",photo)
    write("lidar",topo)
    np.save(CACHE / f"{name}-z.npy",height.astype("float32"))
    for k, ids in groups.items():
        rows = block(models,k)
        for i in ids:
            _,xyz,indices = rows[i]
            pts = np.asarray(xyz).reshape(-1,3)/10
            plan = local(pts[:,::2])
            print(k,i,len(xyz),len(indices),xyz[:3],plan.min(0).round(2),plan.max(0).round(2))
            img = np.zeros_like(photo)
            for abc in np.asarray(indices).reshape(-1,3)[np.argsort(pts[indices,1].reshape(-1,3).mean(1))]:
                tri = pixels(plan[abc])
                y = pts[abc,1].mean()
                cv.fillPoly(img,[tri],(90,round((y-162)*6),180))
                cv.polylines(img,[tri],True,(200,220,220),1)
            write(f"city-{k}-{i}",img)
        for h,_,_,rings,*_ in block(tiles,k)[3]:
            plan = local(np.array(rings[0]).reshape(-1,2)/10)
            if not ((plan.min(0)<[r,b]) & (plan.max(0)>[l,t])).all(): continue
            print(k,"OSM",footprint_key(rings),h,plan.min(0).round(2),plan.max(0).round(2))
            cv.polylines(photo,[pixels(plan)],True,(200,255,0),2)
    write("osm",photo)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owners",action="store_true")
    parser.add_argument("--site",choices=SITES)
    args = parser.parse_args()
    CACHE.mkdir(exist_ok=True,parents=True)
    city, osm = source('models'), source('tiles')
    if not args.site or args.site=='perrache': perrache()
    if not args.site or args.site=='saint-paul': saint_paul()
    if args.owners:
        content = json.dumps(masks(city),separators=(',',':'))
        Path('src/map/railway-stations.js').write_text(
            "// scripts/geo/railway_stations.py --owners. Hash, then half-open triangle ranges.\n"
            "export default "+content+"\n",encoding="utf8")
    for key,site in SITES.items():
        if not args.site or key==args.site: plans(key,site,city,osm)
