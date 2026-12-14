"""Single-pass photomesh survey of missing street and heritage facades.

Run mesh_inventory.py first to inspect sector coverage. Planning is offline.
Only --fetch enables public requests. Previously cached leaves stay in place.
New leaves are shared in RAM until the last facade that needs them, with a
SHA256 trail and permanent masked colour/depth observations in the same frame
as mesh_survey.py. Raw imagery never becomes part of the game.

python -B scripts/geo/mesh_stream.py --districts 69381 69385 --heritage
python -B scripts/geo/mesh_stream.py --districts 69381 --tiles -1005 --fetch \
    --requests 150 --megabytes 100 --interval .5

Resume by repeating the same command with the same survey frames. Published
colour/depth pairs are skipped. Prior rejections are matched to the exact
source frame through the per-run stream-*.jsonl journal. Only transient
leaves for unfinished or newly selected views may be read again. Use a new
cache if the input geometry, provider survey or rectification rules change.
--megabytes limits additional transfer. --output-mb and --reserve-gb bound
disk use. --memory-mb counts raw response buffers, excluding decoded meshes.
Run mesh_coverage.py after the joint survey to audit source references.
"""
import argparse
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
import math
from pathlib import Path
import pickle
import shutil
import time

from mesh_tiles import CACHE, BudgetExhausted, MeshCity
from mesh_rectify import rectify, encode_observation
from mesh_survey import PHOTO_LIMIT
from mesh_inventory import fronts
from mesh_municipal import MUNICIPAL, changed
from heritage_sources import inventory, suburbs
from facade_images import SCALE, write_cache
import cv2
import shapely


def area(districts, heritage):
    shapes=[]
    if districts:
        bounds=suburbs()
        shapes.extend(bounds[i] for i in districts)
    if heritage:
        shapes.extend(s['geometry'].buffer(18 if s['geometry'].geom_type=='Point' else 6)
                      for s in inventory())
    return shapely.union_all(shapes)


def examined(folder):
    """Avoid repeatedly fetching the same occluded walls after a restart.

    View masks below the acceptance threshold are not saved as observations.
    Already usable photographs are accounted for separately by fronts().
    """
    skipped=set()
    for path in folder.glob('stream-*.jsonl'):
        with path.open(encoding='utf8') as stream:
            for line in stream:
                if not line.endswith('\n'): continue
                entry=json.loads(line)
                if isinstance(entry,dict): continue
                if len(entry) not in (6,7): continue
                tile,key,valid,size,_,stamp,*limits=entry
                if valid<(limits[0] if limits else .12)*size:
                    skipped.add((tile,tuple(key),stamp))
    return skipped


def frame_digest(w):
    values=[w[k] for k in ('origin','direction','width','base','top','facing','reach','center')]
    return sha256(json.dumps(values,default=float).encode()).hexdigest()[:20]


def select_fronts(by_tile, threshold, min_extent):
    """Spend requests on solid walls, then also rectify adjacent fragments.

    The game can describe a shared wall as only the narrow top storey above
    the next roof. Its rectangle extends to the ground, so dense old blocks
    can have many large but mostly hidden proposals.
    """
    selected=set()
    for queue in by_tile.values():
        for _,w,names,score in queue:
            area=w['width']*(w['top']-w['base'])
            if score>=threshold and w.get('covered',area)>=min_extent*area:
                selected.update(names)
    filtered={}
    for tile,queue in by_tile.items():
        candidates=[row for row in queue if row[2]<=selected]
        if candidates: filtered[tile]=candidates
    return filtered


def municipal_fronts(city, shape, known, meta, tiles):
    """Same precise model frame as mesh_municipal, no inherited footprint id."""
    shapely.prepare(shape)
    for tile,(count,_) in sorted(meta.items()):
        if tiles and tile not in tiles: continue
        data=json.loads((MUNICIPAL/'frames'/f'{tile}.json').read_bytes())
        data['footprints']=[]
        models={b['id']:b for b in data['models']}
        path=MUNICIPAL/'mesh'/f'{tile}.pkl'
        views=pickle.loads(path.read_bytes()) if path.exists() else {}
        for key,row in changed(data,count,{}):
            (x,z),(dx,dz),width,base,top,facing,reach=row
            area=width*(top-base)
            if width<2.8 or top-base<3 or area>30000: continue
            if not shapely.contains_xy(shape,x+.5*width*dx,z+.5*width*dz): continue
            covered=models[key[1]]['walls'][key[2]][8]
            w=dict(origin=(x,z),direction=(dx,dz),width=width,base=base,
                   top=top,facing=facing,reach=reach,center=0.,covered=covered)
            if key in views:
                yield tile,key,area,'observed',set(),w
                continue
            try:
                leaves=city.candidates((x,z),(dx,dz),width,base,top,facing,reach+.75)
                absent=set(leaves)-known
            except FileNotFoundError:
                yield tile,key,area,'unknown',set(),w
                continue
            yield tile,key,area,'pending' if absent else 'covered',absent,w


def batch(city, shape, threshold, tiles=None, min_extent=0., include_local=False, municipal=False):
    known={path.relative_to(city.store.path).as_posix()
           for path in city.store.path.glob('Tile-*/*.b3dm')}
    by_tile={}
    status=Counter()
    seen=examined(city.store.path)
    sources=[fronts(city,shape,known,0.,tiles)]
    current=set()
    if municipal:
        # A first corner alone can be shared by unrelated footprints.
        # Test the actual tile, including any moved model owner.
        for path in (MUNICIPAL/'frames').glob('*.json'):
            tile=int(path.stem)
            if tiles and tile not in tiles: continue
            data=json.loads(path.read_bytes())
            current.update((tile,fp['key']) for fp in data['footprints'])
        meta=pickle.loads((MUNICIPAL/'metadata.pkl').read_bytes())
        sources.append(municipal_fronts(city,shape,known,meta,tiles))
    for extra,source in enumerate(sources):
        for tile,key,score,state,needed,w in source:
            if municipal and key[0]=='footprints' and (tile,key[1]) not in current: continue
            if state in ('pending','covered') and (tile,key,frame_digest(w)) in seen:
                state='already_occluded'
            status[('municipal_' if extra else '')+state]+=1
            if state!='pending' and not (include_local and state=='covered'): continue
            by_tile.setdefault((tile,extra),[]).append((key,w,needed,score))
    by_tile=dict(sorted(by_tile.items()))
    by_tile=select_fronts(by_tile,threshold,min_extent)
    status['selected']=sum(map(len,by_tile.values()))
    for queue in by_tile.values():
        queue.sort(key=lambda t:tuple(math.floor(x/32) for x in t[1]['origin']))
    return by_tile,status


def live_set(by_tile):
    uses=Counter(name for queue in by_tile.values() for _,_,keys,_ in queue for name in keys)
    remaining=uses.copy()
    active=set()
    peak=0
    for queue in by_tile.values():
        for _,_,keys,_ in queue:
            active.update(keys)
            peak=max(peak,len(active))
            for name in keys:
                remaining[name]-=1
                if remaining[name]==0:
                    active.remove(name)
    return uses,peak


class SharedLeaves:
    """Fetch once. Drop only the transient buffer after its final reader."""
    def __init__(self, store, uses, log, max_bytes):
        self.store=store
        self.read_cached=store.read
        self.remaining=uses.copy()
        self.log=log
        self.raw={}
        self.size=self.peak=0
        self.max_bytes=max_bytes

    def read(self,name):
        if name not in self.remaining:
            if not (self.store.path/name).is_file():
                raise ValueError(f'Unplanned acquisition: {name}')
            return self.read_cached(name)
        if not self.remaining[name]:
            raise ValueError(f'Unplanned repeated acquisition: {name}')
        if name not in self.raw:
            data=self.read_cached(name,persist=False)
            self.size+=len(data)
            self.peak=max(self.peak,self.size)
            self.log.write(json.dumps([name,len(data),sha256(data).hexdigest()])+'\n')
            if self.size>self.max_bytes:
                raise BudgetExhausted('Live source buffer limit reached')
            self.raw[name]=data
        return self.raw[name]

    def release(self,keys):
        for name in keys:
            self.remaining[name]-=1
            if self.remaining[name]==0 and name in self.raw:
                self.size-=len(self.raw.pop(name))


def project(city, by_tile, uses, log, args):
    store=city.store
    stream=SharedLeaves(store,uses,log,args.memory_mb*1_000_000)
    store.read=stream.read
    store.fetch=True
    store.max_download=args.megabytes*1_000_000
    store.interval=max(.25,args.interval)
    folders=[(CACHE/'walls',CACHE/'depth')]
    if args.municipal: folders.append((MUNICIPAL/'mesh',MUNICIPAL/'depth'))
    for pair in folders:
        for folder in pair: folder.mkdir(exist_ok=True,parents=True)
    total=sum(p.stat().st_size for pair in folders for folder in pair for p in folder.glob('*.pkl'))
    start=time.monotonic()
    count=saved=good=cost=0
    pause=getattr(args,'pause_file',None)
    progress=getattr(args,'progress_file',None)
    limit=getattr(args,'archive_mb',PHOTO_LIMIT/1e6)*1e6
    target=sum(len(queue) for queue in by_tile.values())
    def publish():
        if progress is None: return
        state=dict(planned_walls=target, projected=count, saved=saved, visible55=good,
                   planned_leaves=len(uses), requests=store.calls, transferred=store.downloaded,
                   output=cost, seconds=round(time.monotonic()-start), updated=int(time.time()))
        temp=progress.with_suffix('.partial')
        temp.write_text(json.dumps(state,indent=2),encoding='utf8')
        temp.replace(progress)
    publish()
    for (tile,extra),queue in by_tile.items():
        out,depths=folders[extra]
        minimum=.30 if extra else .12
        path=out/f'{tile}.pkl'
        depth_path=depths/path.name
        views=pickle.loads(path.read_bytes()) if path.exists() else {}
        depth_data=pickle.loads(depth_path.read_bytes()) if depth_path.exists() else {}
        changed=False
        try:
            for key,wall,names,_ in queue:
                # Check between complete observations. The finally block writes
                # both dictionaries even when less than 30 views are pending.
                if pause and pause.is_file():
                    print('Pause requested, publishing completed observations',flush=True)
                    return
                if key in views and key in depth_data:
                    stream.release(names)
                    continue
                if count%20==0 and shutil.disk_usage(CACHE).free<args.reserve_gb*1e9:
                    raise BudgetExhausted('Insufficient free space')
                image,mask,used,depth=rectify(city,wall['origin'],wall['direction'],wall['width'],
                    wall['base'],wall['top'],wall['facing'],wall['reach'],SCALE,with_depth=True,
                    center=wall['center'])
                stream.release(names)
                count+=1
                valid=cv2.countNonZero(mask)
                log.write(json.dumps([tile,key,valid,mask.size,sorted(names),frame_digest(wall),minimum])+'\n')
                if not used or valid<minimum*mask.size: continue
                shot,mm=encode_observation(image,mask,used,depth)
                size=len(shot[0])+len(mm)+sum(len(s)+16 for s in used)+1024
                if cost+size>args.output_mb*1e6 or total+cost+size>limit:
                    raise BudgetExhausted('Output allocation would be exceeded')
                cost+=size
                views[key],depth_data[key]=shot,mm
                saved+=1
                good+=int(valid>=.55*mask.size)
                changed=True
                if saved%30==0:
                    write_cache(depth_path,depth_data)
                    write_cache(path,views)
                    log.flush()
                    publish()
                    changed=False
        finally:
            if changed:
                write_cache(depth_path,depth_data)
                write_cache(path,views)
            log.flush()
            publish()
            label='municipal' if extra else 'original'
            print(f'{tile} {label} total {count} projected, {saved} saved incl. {good} with >=55% visible, '
                  f'{store.calls} requests, {store.downloaded/1e6:.1f} MB, '
                  f'{cost/1e6:.1f} MB output, {stream.peak/1e6:.1f} MB peak source RAM, '
                  f'{time.monotonic()-start:.1f} s',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--districts',nargs='+',default=[])
    parser.add_argument('--heritage',action='store_true')
    parser.add_argument('--municipal',action='store_true',
                        help='Include new municipal models and omit their superseded footprints')
    parser.add_argument('--tiles',type=int,nargs='+')
    parser.add_argument('--threshold',type=float,default=100.)
    parser.add_argument('--min-extent',type=float,default=0.,
                        help='Require this wall/rectangle area ratio to request a new leaf')
    parser.add_argument('--include-local',action='store_true',
                        help='Also inspect unrecorded walls fully covered by existing leaves')
    parser.add_argument('--fetch',action='store_true')
    parser.add_argument('--requests',type=int,default=150)
    parser.add_argument('--megabytes',type=int,default=100)
    parser.add_argument('--output-mb',type=int,default=300)
    parser.add_argument('--archive-mb',type=int,default=int(PHOTO_LIMIT/1e6))
    parser.add_argument('--progress-file',type=Path)
    parser.add_argument('--memory-mb',type=int,default=1200)
    parser.add_argument('--reserve-gb',type=float,default=10)
    parser.add_argument('--pause-file',type=Path,
                        help='Stop at a wall boundary when this file appears')
    parser.add_argument('--interval',type=float,default=.5)
    args=parser.parse_args()
    if not (args.districts or args.heritage): parser.error('Choose --districts or --heritage')
    if args.fetch and args.pause_file and args.pause_file.is_file():
        parser.error('Pause file is already present. Choose a new path when resuming.')
    cv2.setNumThreads(1)
    city=MeshCity(requests_limit=args.requests)
    city.sector=lru_cache(maxsize=384)(city.sector)
    by_tile,status=batch(city,area(args.districts,args.heritage),args.threshold,args.tiles,
                          args.min_extent,args.include_local,args.municipal)
    uses,peak=live_set(by_tile)
    print(dict(status),len(by_tile),'tiles,',len(uses),'missing leaves,',peak,'peak live',flush=True)
    def stats(item):
        tile,queue=item
        count=len(set().union(*(row[2] for row in queue)))
        return tile,count,len(queue),round(sum(row[3] for row in queue)/max(count,1))
    print('Top tiles (id, leaves, fronts, score/leaf):',
          sorted(map(stats,by_tile.items()),key=lambda row:-row[-1])[:20],flush=True)
    if not args.fetch: return
    if len(uses)>args.requests:
        raise BudgetExhausted('Plan exceeds the request budget. Narrow the scope before starting.')
    journal=CACHE/f'stream-{time.time_ns()}.jsonl'
    with journal.open('x',encoding='utf8') as log:
        log.write(json.dumps(dict(version=1,flags=vars(args),pixels_per_metre=SCALE,
                                  source='Métropole de Lyon, photomaillage 3D 2023',
                                  planned_leaves=len(uses),planned_walls=status['selected']),
                             default=str)+'\n')
        project(city,by_tile,uses,log,args)


if __name__=='__main__':
    main()
