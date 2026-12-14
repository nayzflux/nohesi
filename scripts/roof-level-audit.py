"""Verify elevation reports against the actual game triangle batches.

Run after roof-level.py. Audits a uniform sample and separately replays
every model with increased MAE in the spatially reserved fifth. The latter
diagnostic includes the training returns and is not an independent score.
"""
import csv
import json
import random
import subprocess
from functools import lru_cache

from roof_source import WORK, block, np, source
from roof_calibration import sample


def project(faces,xy):
    values = np.full(len(xy),np.nan)
    for a,b,c in np.asarray(faces):
        x,y,z = a
        dx,dy,dz = b-a
        ux,uy,uz = c-a
        det = dx*uz-ux*dz
        if abs(det)<1.e-10:
            continue
        sx,sz = xy[:,0]-x,xy[:,1]-z
        t,s = (sx*uz-sz*ux)/det,(sz*dx-sx*dz)/det
        use = (t>=-1.e-8)&(s>=-1.e-8)&(t+s<=1.00000001)
        values[use] = np.fmax(values[use],y+dy*t[use]+uy*s[use])
    return values


def verify(rows,tiles):
    def owner(row):
        return int(row['tile']),int(row['index'])
    selected = sorted(rows,key=owner)
    locations = list(map(owner,selected))
    result = subprocess.run(['node','scripts/roof-level-mesh.mjs'],check=True,
                            input=json.dumps(locations),text=True,stdout=subprocess.PIPE)
    @lru_cache(maxsize=1)
    def buildings(key):
        return block(tiles,key)[3]
    full,held = [],[]
    for row,text in zip(selected,result.stdout.splitlines(),strict=True):
        key,index = owner(row)
        rings = [np.asarray(c).reshape(-1,2)/10 for c in buildings(key)[index][3]]
        xy,y,fold,_ = sample(rings)
        faces = json.loads(text)
        before,after = [np.abs(project(batch,xy)-y) for batch in faces]
        if not (np.isfinite(before).all() and np.isfinite(after).all()):
            raise ValueError(f'Unsupported roof in {key}/{index}')
        reserve = fold==0
        check = [before[reserve].mean(),after[reserve].mean()]
        recorded = [float(row['old_mae']),float(row['mae'])]
        if np.max(np.abs(np.asarray(check)-recorded))>.001:
            raise ValueError(f'Profile drift on {key}/{index}: {check} vs {recorded}')
        held.append(check)
        full.append([before.mean(),after.mean()])
    for group,errors in [('reserved',held),('including fit',full)]:
        old,new = np.asarray(errors).T
        print(group,len(old),'MAE',round(old.mean(),4),round(new.mean(),4),
              'increased',np.sum(new>old))


if __name__=='__main__':
    tiles = source('tiles')
    for name in ('levels','fallback'):
        with (WORK/'levels'/(name+'.csv')).open(encoding='utf-8-sig') as file:
            rows = [r for r in csv.DictReader(file) if r['status']=='level']
        print(name,'uniform sample',flush=True)
        verify(random.Random(2023).sample(rows,min(640,len(rows))),tiles)
        worse = [r for r in rows if float(r['mae'])>float(r['old_mae'])]
        if worse:
            print(name,'increased validation MAE only',flush=True)
            verify(worse,tiles)
