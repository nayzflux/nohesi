"""Sample independent bare-earth and potential deck returns at the road edge."""
from pathlib import Path
import hashlib
import sys
import warnings

sys.path.insert(0, '.geo/lib')
from lyon_profiles import np, metric, shared

source = Path('.geo/bank-probes.f32')
points = np.fromfile(source, '<f4').reshape(-1,4)
e,n = metric(*points[:,:2].T)
left,top = int(e.min())-12,int(n.max())+12
# All touching 500 m blocks share one grid. The filter can see both sides
# of a LAS boundary, even when a retaining wall follows that boundary.
layers = np.zeros((2,top-int(n.min())+12,int(e.max())-left+12),dtype='<u2')
_,height,width = layers.shape
count = 0
for file in sorted((shared/'survey-1m').glob('*.npz')):
    a,b = map(int,file.stem.split('-'))
    x,z = a*100-left,top-b*100
    l,r = max(0,x),min(width,x+500)
    t,u = max(0,z),min(height,z+500)
    if r<=l or u<=t:
        continue
    with np.load(file) as data:
        layers[:,t:u,l:r] = data['layers'][:2,t-z:u-z,l-x:r-x]
    count += 1
if not count:
    raise RuntimeError('No laser returns. Run lyon_survey.py --offline first.')
print(count,'laser blocks',flush=True)
rows = np.zeros((len(points),5),dtype='<u2')
for start in range(0,len(points),40000):
    x,z,nx,nz = points[start:start+40000].T
    # Return stable levels, never interpolate through a vertical discontinuity.
    for k,d in enumerate([-1.5, .65, 2.5, 4.5]):
        east,north = metric(x+nx*d,z+nz*d)
        i,j = top-1-north.astype(int),east.astype(int)-left
        for layer in ([0,1] if k==1 else [0]):
            patch = np.stack([layers[layer,i+b,j+a] for a,b in
                              [(0,0),(-1,0),(1,0),(0,1),(0,-1)]],axis=1).astype('f4')
            patch[patch==0] = np.nan
            with warnings.catch_warnings():
                warnings.filterwarnings('ignore','All-NaN slice encountered')
                centre = np.nanmedian(patch,axis=1)
            stable = np.sum(np.abs(patch-centre[:,None])<=37,axis=1)>=3
            rows[start:start+len(x),4 if layer else k] = np.where(stable,centre,0)
print('coherent samples per band',np.count_nonzero(rows,axis=0))
Path('.geo/bank-levels.bin').write_bytes(hashlib.sha256(source.read_bytes()).digest()+rows.tobytes())
