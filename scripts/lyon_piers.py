"""Compact the PCRS footprints of bridge piers. Deck assignment uses the final axes."""
import json
from lyon_breaklines import local_coords, sample, root, np, Path
from lyon_sources import geo, extent


def compile_piers():
    with np.load(root/'pcrs-piers.npz') as data:
        pts = local_coords(data['coords'])
        starts, rings, ids = data['offsets'], data['polygon_offsets'], data['ids']
    grid = np.load(root/'ground-2m.npy', mmap_mode='r')
    records = []
    for i, oid in enumerate(ids):
        # Do not silently fill open interiors or bridge unrelated supports.
        if rings[i+1]-rings[i] != 1:
            continue
        coords = pts[starts[rings[i]]:starts[rings[i]+1]]
        footprint = geo.Polygon(coords[:,:2])
        if not footprint.is_valid or footprint.area < .12 or not extent.covers(footprint):
            continue
        poly = footprint.simplify(.025)
        x,z = poly.centroid.coords[0]
        ground = sample(grid,np.array([x]),np.array([z]))[0]
        heights = coords[:,2]
        heights = heights[np.abs(heights-ground)<1.4]
        bed = float(np.median(heights)) if len(heights)>=3 else float(ground)
        ring = np.rint(np.array(poly.exterior.coords)[:-1]*100).astype(int)
        if len(ring)<3 or not geo.is_valid(geo.Polygon(ring)):
            continue
        records.append([int(oid), round(x*100), round(z*100), round(bed*100), *ring.ravel().tolist()])
    dst=Path('src/map/piers.js')
    dst.write_text('// Métropole de Lyon · scripts/lyon_piers.py\nexport default '
                   +json.dumps(records,separators=(',',':')).replace('],[','],\n[')+'\n', encoding='utf8')
    print(len(records),'footprints',dst.stat().st_size,'bytes')


if __name__ == '__main__':
    compile_piers()
