"""Additional measured wings for residual OSM blocks, after roof-level.py.

Separate real steps from ridges using discontinuities, spatial support on
each side of the break, and comparison against single pitched roof families.
Use whole 1 m cells, same three training folds, decision fold and sealed
audit fold as roof_calibration.py. No scan or photograph is sent to the game.
"""
import argparse
import base64
from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path
import pickle
import sys
import zlib

from facade_common import ROOT
sys.path.insert(0,str(ROOT/'scripts'))
from roof_source import Patch, WORK, block, cv, footprint_key, np, source
from roof_geometry import fit, fitted_height, orientation
from roof_calibration import shape
from roof_level import checksum, roof_levels
from volumes import polygon, tier, patch_mask
import shapely as geo

OUTPUT = ROOT/'src/map/terraces.js'


def plateaus(heights):
    """Peaks of a 1.1 m histogram window, separated by a true valley.

    This wider range tolerates flat roofs with a small drainage slope,
    vents or a parapet. The fine-plane solver in volumes.py runs first.
    """
    hist = np.bincount(np.rint(heights*10).astype(int))
    kernel = np.ones(11)
    density = np.convolve(hist,kernel,'same')
    remaining = density.copy()
    result = []
    for _ in range(6):
        i = int(remaining.argmax())
        if remaining[i] < max(62,len(heights)*.063):
            break
        remaining[max(0,i-26):i+27] = 0
        local = heights[abs(heights-i*.1)<=.60]
        level = int(round(10*float(np.median(local))))
        if any(abs(h-level)<26 or density[min(h,level):max(h,level)].min() >
               .64*min(density[h],density[level]) for h in result):
            continue
        result.append(level)
        if len(result)==4:
            break
    return sorted(h/10 for h in result)


def jumps(y,train,lo,hi):
    """Look for a near-vertical boundary in more than a few isolated cells.

    A pair straddling a whole reserved metre may still be up to 1.5 m
    apart. A ramp changes continuously, so require a large *local* rise.
    """
    edge = (lo+hi)*.5
    support = np.zeros(train.shape,'B')
    for axis in (0,1):
        for gap in (2,4,6):
            a,b = (slice(gap,None),slice(None,-gap))
            if axis:
                a,b = (slice(None),a),(slice(None),b)
            high,low = np.maximum(y[a],y[b]),np.minimum(y[a],y[b])
            step = train[a] & train[b] & (high>edge) & (low<edge)
            step &= (high-low>=max(1.95,(hi-lo)*.62)) & (high>=hi-.9) & (low<=lo+.9)
            support[a] |= step
            support[b] |= step
    return int(np.count_nonzero(support))


def terrain_folds(patch,arr,laser):
    mask = cv.erode(patch.region(arr),np.ones((5,5),'B'))>0
    z,x = np.ogrid[:patch.h,:patch.w]
    fold = (np.floor(x*patch.step+patch.x)+2*np.floor(z*patch.step+patch.z))%5
    valid = mask & (laser>0)
    return valid & (fold>=2), valid & (fold==1), valid & (fold==0)


def propose(patch,arr,laser,base,train,check,existing,reason):
    """Return a packed, nested footprint and its predicted height raster."""
    parent = geo.Polygon(arr[0],arr[1:])
    y = laser.astype('f')*.01
    ok = train & (y>=base+2.35) & (y<=base+115)
    if ok.sum()<max(285,train.sum()*.86) or check.sum()<65:
        reason['support']+=1
        return
    modes = plateaus(y[ok])
    if len(modes)<2 or modes[0]-base<2.6:
        reason['peaks']+=1
        return
    # Ignore tiny appendages where a third level has no abrupt transition.
    candidates = []
    for i,lo in enumerate(modes[:-1]):
        for hi in modes[i+1:]:
            count = jumps(y,ok,lo,hi)
            if count>=max(24,int(np.sqrt(ok.sum())*.44)):
                candidates.append((lo,hi))
    if not candidates:
        reason['slope']+=1
        return
    angle = orientation(arr[0])
    fitted = fit(patch,arr,laser,ok,angle)
    xyz = patch.start + patch.step*np.column_stack(np.nonzero(check))[:,::-1]
    reference = [existing(xyz), np.median(y[ok])]
    if fitted:
        reference.append(fitted_height(xyz,arr,angle,fitted))
    errors = [abs(y[check]-q) for q in reference]
    prior = min(float(np.mean(e.clip(0,9))) for e in errors)
    if prior<.45:
        reason['unchanged']+=1
        return
    # Compare one, two or three setbacks where justified. The validation
    # points never participate in the boundary extraction.
    chains = [pair for pair in candidates]
    for n in (2,3):
        for chain in list(chains):
            if len(chain)==n:
                chains.extend((*chain,hi) for lo,hi in candidates if lo==chain[-1])
    best = None
    cache = {}
    trial = None
    for chain in sorted(chains,key=len,reverse=True):
        envelope = parent
        record = []
        estimate = np.full(y.shape,chain[0],'f')
        for n,(low,high) in enumerate(zip(chain,chain[1:]),2):
            subset = chain[:n]
            if subset not in cache:
                cache[subset] = tier(patch,y,ok,high,envelope,angle,(high-low)*.48,refine=True)
            level = cache[subset]
            if level is None:
                break
            parts, envelope = level
            if envelope.area/parent.area<.045:
                break
            for part in geo.get_parts(envelope):
                estimate[patch_mask(patch,part)] = high
            record.append([round(high*10),parts])
        if len(record)!=len(chain)-1:
            continue
        trial='noisy'
        error = abs(y[check]-estimate[check])
        if np.median(error)>.84 or np.mean(error<1.46)<.71:
            continue
        trial='partial'
        for h in chain:
            chosen = check & (abs(estimate-h)<.05)
            if (chosen.sum()<max(20,check.sum()*.037)
                    or np.mean(abs(y[chosen]-h)<1.50)<.62
                    or np.median(abs(y[chosen]-h))>1.10):
                break
        else:
            trial='weak'
            weighted = float(error.clip(0,9).mean())
            if (weighted>prior*.64 or prior-weighted<.38 or
                    error.mean()>.72*min(e.mean() for e in errors)):
                continue
            cost = weighted + .046*len(record)
            if best is None or cost < best[0]:
                best = (cost,chain[0],record,estimate)
    if best is None:
        reason[trial or 'contour']+=1
        return
    _,lo,record,estimate = best
    return [round(lo*10),None,record],estimate


def signature(rings):
    h = 2166136261
    for ring in rings:
        for i in [len(ring),*ring]:
            h = ((h ^ (i&65535))*16777619)&0xffffffff
    return h


def scan(row,footprint,records,levels,reasons):
    k,uid = int(row['tile']),int(row['handle'])
    height,_,pitched,rings,label,*extra = footprint
    assert (not label and not(extra and extra[0]) and uid==footprint_key(rings)
            and height==round(10*float(row['height'])) and checksum(rings)==int(row['stamp']))
    base = float(row['base'])
    old_level = levels.get(k,{}).get(uid,base+height/10)
    arr = [np.asarray(c).reshape(-1,2)/10 for c in rings]
    patch = Patch(arr[0],.25,pad=1.)
    laser = patch.get(True)
    train,check,test = terrain_folds(patch,arr,laser)
    shell,wings,offset = records
    kind,depth,relative = shape(arr,pitched,shell.get(uid),wings.get(uid),offset.get(uid))
    def existing(xz):
        return old_level+relative(xz)
    found = propose(patch,arr,laser,base,train,check,existing,reasons)
    if found is None:
        return
    record,estimate = found
    # Independent evaluation of the quantised levels and rings. Use exact
    # containment in x,z instead of the 25 cm mask used during fitting.
    xz = patch.start + patch.step*np.column_stack(np.nonzero(test))[:,::-1]
    result = np.full(len(xz),record[0]*.1)
    for h,parts in record[2]:
        for part in parts:
            result[geo.intersects_xy(polygon(part),*xz.T)] = h*.1
    left = abs(laser[test]*.01-existing(xz))
    right = abs(laser[test]*.01-result)
    stats=dict(tile=k,handle=uid,area=row['area'],kind=kind,held=len(xz),first=record[0],
               last=record[2][-1][0],steps=len(record[2]),before=float(left.sum()),after=float(right.sum()),
               above_before=int((left>2.5).sum()),above_after=int((right>2.5).sum()))
    return [signature(rings),height,round(base*10),*record],stats

def collect(pilot):
    with open(WORK/'levels'/'steps.csv',encoding='utf-8-sig') as file:
        rows = list(csv.DictReader(file))
    by_key = defaultdict(list)
    reasons = Counter()
    for row in rows:
        k = int(row['tile'])
        if pilot and not (7<=round(k/1000)<=18 and -16<=k-round(k/1000)*1000<=-9):
            continue
        if (float(row['area'])<80 or float(row['smooth'])<.69 or
                float(row['upper'])-float(row['lower'])<2.48):
            reasons['thin']+=1
            continue
        by_key[k].append(row)
    tiles,levels = source('tiles'),roof_levels()
    output,results = {},[]
    for n,(k,items) in enumerate(sorted(by_key.items()),1):
        def read(group):
            return pickle.loads(gzip.decompress((WORK/group/f'{k}.pkl.gz').read_bytes()))
        records = read('blocks')[1],*read('wings')
        footprints = block(tiles,k)[3]
        entries = {}
        for row in items:
            r = scan(row,footprints[int(row['index'])],records,levels,reasons)
            if r is not None:
                record,stats = r
                entries[stats['handle']] = record
                results.append(stats)
            if pilot and float(row['area'])>1200:
                print(row['tile'],row['handle'],row['kind'],r[1] if r else '-',flush=True)
        if entries:
            raw = json.dumps(entries,sort_keys=True,separators=(',',':')).encode()
            output[k] = base64.b64encode(zlib.compress(raw,9)).decode()
        if n%250==0:
            print(n,'/',len(by_key),len(results),'wings',dict(reasons),flush=True)
    total = sum(r['held'] for r in results)
    print('Skipped',dict(reasons))
    print(len(results),'footprints',len(output),'tiles',sum(len(g) for g in output.values()),'bytes')
    if total:
        print(total,'independent laser samples')
        for q in ('before','after'):
            print(q,'MAE',sum(r[q] for r in results)/total,'above 2.5 m',sum(r['above_'+q] for r in results))
        print('regressions',sum(r['before']<r['after'] for r in results))
    return 'export default '+json.dumps(output,separators=(',',':'))+'\n',results


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--pilot',action='store_true',help='Campus, never write game data')
    mode.add_argument('--check',action='store_true')
    args = parser.parse_args()
    output,results = collect(args.pilot)
    if not results:
        raise SystemExit('No supported terrace profile, refusing to publish')
    if args.check:
        assert output==OUTPUT.read_text('ascii'), 'Stale terraces.js'
    elif not args.pilot:
        with open(ROOT/'.geo'/'terraces.csv','w',encoding='utf8',newline='') as f:
            w = csv.DictWriter(f,fieldnames=results[0])
            w.writeheader()
            w.writerows(results)
        OUTPUT.write_text(output,encoding='ascii',newline='\n')
