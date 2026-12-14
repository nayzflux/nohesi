"""Cache rectified 2023 observations next to the 2018 survey (never in the game).

From the repository root, after facade_survey.py:
  python scripts/geo/mesh_survey.py --tiles 7999 --ids 923826 --fetch --requests 200
  python scripts/geo/mesh_survey.py --priorities --fetch --requests 500
  python scripts/geo/mesh_survey.py --priorities --focus 0 0 600 --threshold 350 --plan
  python scripts/geo/mesh_survey.py --priorities --fill-gaps 2 --requests 1500 --plan
With no --fetch, only use complete, already cached wall neighbourhoods.
An additional offline --partials --resume pass visits incomplete
neighbourhoods only, masking every pixel uncertain due to a missing leaf.
--adjacent --resume runs both complete and partial passes locally with
the stricter 30% mask threshold, useful after a sparse acquisition.
Use --precise with facade_frames.py frame exports to centre the search
on the actual game wall. UVs and depths stay in the original survey frame.
After a local --resume pass, --fill-gaps N reuses sectors with 1..N missing
leaves, prioritising leaves shared between many highly ranked facades.
--distributed with --per-tile and --priorities spreads a limited budget
between street fronts and gives a modest preference to complex buildings.
Use --resume only with unchanged survey geometry and mesh source.
Each walls/<tile>.pkl entry maps the 2018 key to (BGRA PNG bytes, leaf names).
Each depth/<tile>.pkl entry maps that same key to a 16-bit grayscale PNG.
0 = unknown, otherwise subtract 32768 and divide by 1000 for outward metres.
"""
import argparse
from collections import Counter, defaultdict
import json
import pickle
import time
import math

from mesh_tiles import CACHE, WORK, BudgetExhausted, MeshCity
from mesh_rectify import corridor, encode_observation, rectify
from facade_images import walls, write_cache, SCALE
from facade_frames import frame, frames
import cv2

PHOTO_LIMIT=10_000_000_000


def frame_signature(w):
    return (tuple(w['origin']),tuple(w['direction']),w['width'],w['base'],w['top'],w['facing'])


def distinct_walls(survey):
    """Some legacy footprint ids encode a shared first corner, not an object.

    Two such faces may be identical; visit them once. Never publish an
    observation when the same slot denotes two distinct projection frames.
    """
    grouped={}
    for key,building,w in walls(survey):
        if key not in grouped:
            grouped[key]=(building,w)
        elif grouped[key] and frame_signature(grouped[key][1])!=frame_signature(w):
            grouped[key]=None
    for key,row in grouped.items():
        if row: yield key,*row


def depth_center(old, current):
    """True wall midpoint projected onto the old unnormalised outward axis."""
    x,z=old['origin']
    dx,dz=old['direction']
    u,v=current['direction']
    a,b=current['origin']
    m=current['width']/2
    return old['facing']*((b-z+m*v)*dx - (a-x+m*u)*dz)


def complexity(building):
    """Prefer sizeable changes of orientation and height over tiny fragments."""
    heights,directions=set(),set()
    count=0
    for wall in building['walls']:
        w,h=wall['width'],wall['top']-wall['base']
        if w<3 or h<3.5 or wall.get('covered',w*h)<.42*w*h: continue
        dx,dz=wall['direction']
        directions.add(round(8*math.atan2(dz,dx)/math.pi)%8)
        heights.add(round(wall['top']/4))
        count+=1
    return 1+.09*min(2,max(0,len(directions)-2))+.04*min(3,len(heights)-1 if heights else 0)+.10*min(1,count/14)


def distribute(queue, limit):
    """Visit several orientations / blocks before repeating nearby fronts."""
    selected=[]
    used=Counter()
    cells=Counter()
    def cell(wall):
        x,z=wall['origin']
        dx,dz=wall['direction']
        radius=wall['width']/2
        return math.floor((x+dx*radius)/60),math.floor((z+dz*radius)/60)
    buckets={ident:cell(wall) for _,ident,wall in queue}
    def adjusted(item):
        score,key,_=item
        return score/(1+.70*used[key[:2]]+.65*cells[buckets[key]])
    remaining=list(queue)
    while remaining and len(selected)<limit:
        k=max(range(len(remaining)),key=lambda i:adjusted(remaining[i]))
        pick=remaining.pop(k)
        key=pick[1]
        used[key[:2]]+=1
        cells[buckets[key]]+=1
        selected.append(pick)
    return selected


def focus_tiles(groups,areas):
    """Interleave local high-priority streets in the caller's areas of interest.
    No per-neighbourhood parameters in the geometry or the projection.
    """
    ranked=[]
    for x,z,radius in areas:
        priority=[]
        for key,weights in groups.items():
            u=round(key/1000)
            v=key-1000*u
            if math.hypot((u+.5)*240-x,(v+.5)*240-z)>radius: continue
            priority.append((-sum(sorted(weights.values(),reverse=True)[:30]),key))
        ranked.append(sorted(priority))
    done=set()
    for i in range(max(map(len,ranked))):
        for area in ranked:
            if i>=len(area):continue
            key=area[i][1]
            if key not in done:
                done.add(key)
                yield key


def candidates(args):
    groups={}
    if args.priorities:
        priorities=json.loads((CACHE/'priorities.json').read_bytes())
        groups={int(k):{(g,int(i),int(slot)):score for g,i,slot,score in entries}
                for k,entries in priorities.items()}
    def importance(i):
        x=round(i/1000)
        z=i-x*1000
        distance=math.hypot((x+.5)*240,(z+.5)*240)
        return (distance>args.centre_first,-sum(sorted(groups[i].values(),reverse=True)[:30]),i)
    keys=args.tiles if args.tiles else sorted(groups,key=importance)
    if args.focus: keys=list(focus_tiles(groups,args.focus))
    if not keys: raise ValueError('Specify --tiles or --priorities')
    for key in keys:
        path=WORK/'survey'/f'{key}.pkl'
        if not path.is_file() and args.priorities: continue
        survey=pickle.loads(path.read_bytes())
        index=frames(survey) if args.precise else {}
        queue=[]
        complexity_scores={}
        for ident,building,wall in distinct_walls(survey):
            if args.ids and ident[1] not in args.ids: continue
            if args.footprints and ident[0]!='footprints': continue
            if args.priorities and ident not in groups.get(key,{}): continue
            width,height=wall['width'],wall['top']-wall['base']
            area=width*height
            if width<args.width or height<args.height or area>30000: continue
            if args.priorities:
                score=groups[key][ident]
            else:
                score=area*(2 if ident[0]=='footprints' else 1)
            if args.prefer_gaps:
                # Favour missing photographs, then readable but unrecognised
                # facades. A complete existing window layout has lower priority.
                record=wall.get('record') or {}
                if record.get('state')=='seen': score*=.52
                elif ident[0]=='footprints' and not record: score*=1.28
            if args.distributed:
                if wall.get('covered',area)<.42*area: continue
                if ident[:2] not in complexity_scores:
                    complexity_scores[ident[:2]]=complexity(building)
                score*=complexity_scores[ident[:2]]
            if score<args.threshold: continue
            if args.precise:
                real=frame(index,ident,wall)
                if real is None: continue
                offset=depth_center(wall,real)
                if abs(offset)<args.min_shift: continue
                wall=dict(wall,center=offset)
            queue.append((score,ident,wall))
        if queue:
            queue.sort(key=lambda r:(-r[0],r[1]))
            yield key,distribute(queue,args.per_tile) if args.distributed else queue[:args.per_tile]


def choose_gaps(gaps, budget):
    """Reserve batches of leaves that complete a whole projection."""
    weight=Counter()
    for tile,entry,names in gaps:
        for name in names:
            weight[name]+=entry[0]/len(names)
    chosen=set()
    # A two-leaf proposal is only as good as the rarer of the two.
    ranked=sorted(gaps,key=lambda row:(-min(weight[n] for n in row[2]),-row[1][0]))
    for _,_,names in ranked:
        if len(chosen)+len(names-chosen)<=budget:
            chosen.update(names)
    batches=defaultdict(list)
    for tile,entry,names in gaps:
        if names<=chosen:
            batches[tile].append(entry)
    return batches,chosen


def fill_gaps(args):
    # Never fetch a sector index to decide if that sector is worthwhile.
    city=MeshCity(fetch=False)
    present={p.relative_to(CACHE).as_posix() for p in CACHE.glob('Tile-*/*.b3dm')}
    gaps=[]
    for tile,queue in candidates(args):
        path=CACHE/'walls'/f'{tile}.pkl'
        known=set(pickle.loads(path.read_bytes())) if path.exists() else set()
        for entry in queue:
            _,ident,w=entry
            if ident in known: continue
            try:
                origin=corridor(w['origin'],w['direction'],w['facing'],w.get('center',0.))
                leaves=city.candidates(origin,w['direction'],w['width'],w['base'],
                                       w['top'],w['facing'],w['reach']+.75)
                absent=set(leaves)-present
            except FileNotFoundError:
                continue
            if 0<len(absent)<=args.fill_gaps:
                gaps.append((tile,entry,absent))
    batches,chosen=choose_gaps(gaps,args.requests)
    print(len(chosen),'additional leaves selected for',sum(map(len,batches.values())),
          'of',len(gaps),'incomplete projections',flush=True)
    return batches.items()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--tiles',type=int,nargs='+')
    parser.add_argument('--ids',type=int,nargs='+')
    parser.add_argument('--footprints',action='store_true')
    parser.add_argument('--width',type=float,default=5)
    parser.add_argument('--height',type=float,default=5)
    parser.add_argument('--priorities',action='store_true')
    parser.add_argument('--threshold',type=float,default=0)
    parser.add_argument('--requests',type=int,default=150)
    parser.add_argument('--megabytes',type=int,help='Limit additional raw source bytes in decimal MB')
    parser.add_argument('--fill-gaps',type=int,metavar='N')
    parser.add_argument('--per-tile',type=int)
    parser.add_argument('--distributed',action='store_true')
    parser.add_argument('--focus',nargs=3,type=float,action='append',metavar=('X','Z','RADIUS'))
    parser.add_argument('--prefer-gaps',action='store_true')
    parser.add_argument('--precise',action='store_true')
    local=parser.add_mutually_exclusive_group()
    local.add_argument('--partials',action='store_true')
    local.add_argument('--adjacent',action='store_true')
    parser.add_argument('--min-shift',type=float,default=0,help='Only revisit shifted corridors, metres')
    parser.add_argument('--plan',action='store_true')
    parser.add_argument('--centre-first',type=float,default=600)
    parser.add_argument('--interval',type=float,default=.25)
    args=parser.parse_args()
    if args.focus and (args.tiles or not args.priorities):
        parser.error('--focus needs --priorities and replaces --tiles')
    if args.min_shift and not args.precise:
        parser.error('--min-shift needs --precise')
    partials=args.partials or args.adjacent
    if partials and (args.fetch or not args.resume):
        parser.error('--partials/--adjacent require --resume and cannot use --fetch')
    if args.distributed and (not args.priorities or not args.per_tile or args.per_tile<1):
        parser.error('--distributed needs --priorities and --per-tile N')
    if args.fill_gaps is not None and (args.fill_gaps<1 or (not args.fetch and not args.plan)):
        parser.error('--fill-gaps needs N >= 1 and --fetch or --plan')
    batches=fill_gaps(args) if args.fill_gaps else candidates(args)
    if args.plan:
        sizes=[(i,len(rows)) for i,rows in batches]
        print(len(sizes),'tiles,',sum(n for _,n in sizes),'candidate walls')
        print(sizes[:50])
        return
    cv2.setNumThreads(1)
    city=MeshCity(fetch=args.fetch,requests_limit=args.requests)
    city.store.interval=max(.25,args.interval)
    if args.megabytes is not None:
        city.store.max_download=min(city.store.max_download,args.megabytes*1_000_000)
    start=time.monotonic()
    out=CACHE/'walls'
    depths=CACHE/'depth'
    depths.mkdir(exist_ok=True,parents=True)
    out.mkdir(exist_ok=True,parents=True)
    total=sum(p.stat().st_size for folder in (out,depths) for p in folder.glob('*.pkl'))
    count=good=missing=saved=covered=pixels=0
    min_fraction=.30 if partials else .12
    complete=True
    for tile,queue in batches:
        path=out/f'{tile}.pkl'
        depth_path=depths/path.name
        depth_data=pickle.loads(depth_path.read_bytes()) if depth_path.exists() else {}
        views=pickle.loads(path.read_bytes()) if path.exists() else {}
        modified=False
        if not args.fetch or args.fill_gaps:
            # Selection is finished. Visit neighbouring walls in order so
            # their b3dm triangles and decoded JPEGs fit in the same LRU.
            queue.sort(key=lambda row:tuple(math.floor(x/32) for x in row[2]['origin']))
        for score,ident,wall in queue:
            if args.resume and ident in views and ident in depth_data: continue
            try:
                image,mask,used,depth=rectify(city,wall['origin'],wall['direction'],wall['width'],
                    wall['base'],wall['top'],wall['facing'],wall['reach'],SCALE,with_depth=True,
                    center=wall.get('center',0.),partials=partials,include_complete=args.adjacent,
                    min_fraction=min_fraction)
            except FileNotFoundError:
                if args.fetch: raise
                missing+=1
                continue
            except BudgetExhausted:
                complete=False
                break
            count+=1
            valid=cv2.countNonZero(mask)
            covered+=valid
            pixels+=mask.size
            if not used or valid<min_fraction*mask.size: continue
            if valid>=.55*mask.size: good+=1
            shot,mm=encode_observation(image,mask,used,depth)
            cost=len(shot[0])+len(mm)+sum(len(s)+16 for s in used)+1024
            if total+cost>PHOTO_LIMIT:
                complete=False
                break
            total+=cost
            views[ident]=shot
            depth_data[ident]=mm
            modified=True
            saved+=1
            if saved%30==0:
                write_cache(depth_path,depth_data)
                write_cache(path,views)
                modified=False
            if saved%25==0 or args.ids:
                print(tile,ident,f'{valid/mask.size:.0%}',len(used),'leaves',
                      city.store.calls,'requests',round(city.store.downloaded/1e6,2),'MB',flush=True)
        if modified:
            write_cache(depth_path,depth_data)
            write_cache(path,views)
        print(f'{tile} total {count} projected, {saved} saved incl. {good} with >=55% visible, '
              f'{covered/max(pixels,1):.1%} area visible, {missing} missing, '
              f'{city.store.calls} requests, {city.store.downloaded/1e6:.1f} MB, '
              f'{time.monotonic()-start:.1f} s',flush=True)
        if not complete:
            print('Budget reached. Saved complete projections only.')
            break


if __name__=='__main__':
    main()
