"""Residuals on a two-metre grid relative to the shipped DEM. No raw LiDAR in the client."""
import base64, json, warnings, zlib
from lyon_dem import np, shared, root, Path, terrain, rasterio, map_coordinates
from lyon_profiles import cloud_blocks, window, metric

def sample_grid():
    # Keep reliable changes of level (retaining walls), but require support
    # from neighbouring class 2 laser returns before overriding the DTM.
    base = terrain()
    with rasterio.open(shared / 'mnt_1m.tif') as ds:
        box = ds.bounds
    count = 0
    for row in range(0, len(base), 160):
        z, x = np.mgrid[row:min(row+160,len(base)),:6481].reshape(2,-1)
        u, v = x*2-5760, z*2-5760
        for pos, cloud, i, j in cloud_blocks(u, v):
            patch = window(cloud[0], i, j)
            with warnings.catch_warnings():
                warnings.filterwarnings('ignore', 'All-NaN slice encountered')
                median = np.nanmedian(patch,axis=1)
            coherent = np.sum(np.abs(patch - median[:,None]) < .34, axis=1) >= 5
            e, n = metric(u[pos], v[pos])
            coarse = (e<box.left)|(e>box.right)|(n<box.bottom)|(n>box.top)
            diff = median - base[z[pos],x[pos]]
            keep = coherent & (np.abs(diff)<np.where(coarse,5,1.3))
            base[z[pos[keep]],x[pos[keep]]] += diff[keep]*np.where(coarse[keep],.94,.6)
            count += int(keep.sum())
    print('Class 2 support:', count, flush=True)
    if not count:
        raise RuntimeError('Missing survey-1m laser tiles')
    np.save(root/'ground-2m.npy',base)
    return base

def pack():
    from scipy.ndimage import gaussian_filter
    file = root/'ground-2m.npy'
    fine = np.load(file) if file.exists() else sample_grid()
    # Damp sub-cell noise. Samples are shared across tile boundaries.
    fine = gaussian_filter(fine, .57)
    raw = Path('src/map/tiles.js').read_text(encoding='utf8')
    tiles = json.loads(raw.split('export default ')[1])
    out = {}
    u,v = np.mgrid[:121,:121]
    points = 0
    for key, layer in tiles.items():
        i = round(int(key)/1000)
        j = int(key)-i*1000
        x,z = (i+24)*120,(j+24)*120
        step, delta, *_ = json.loads(zlib.decompress(base64.b64decode(layer)))
        old = np.cumsum(delta).reshape((240//step+1,)*2)/10
        original = map_coordinates(old,[u*2/step,v*2/step],order=1)
        diff = fine[z:z+121,x:x+121] - original
        # Coarse interpolation is adequate on flat ground. Retain every
        # shared border to make it independent of either tile's resolution.
        diff[1:-1,1:-1][np.abs(diff[1:-1,1:-1]) < .125] = 0
        correction = np.rint(diff*20).astype('<i2')
        points += np.count_nonzero(correction)
        if correction.any():
            out[key] = base64.b64encode(zlib.compress(correction.tobytes(),7)).decode()
    dst = Path('src/map/relief.js')
    dst.write_text('// Métropole de Lyon · scripts/lyon_refine.py\nexport default '+json.dumps(out,separators=(',\n',':'))+'\n',encoding='utf8')
    print('Residuals:', points, 'size:', dst.stat().st_size)

if __name__ == '__main__':
    pack()
