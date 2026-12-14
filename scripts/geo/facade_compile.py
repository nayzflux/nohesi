"""Compile the per-opening survey to small independent blocks.

No satellite pixels or ML weights in the browser. Binary little endian.
Batches use stable model ids or footprint hashes, not a global index.
One row is a vertical band with any number of nonuniform openings.
The dictionary is generated in full; --tiles writes a separate preview.
"""
import argparse
import base64
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import pickle
import json
import struct
import time
import zlib

from facade_images import CACHE, MESH, WORK, ROOT, walls, write_cache
from facade_labels import OUTPUT, LABELS
from facade_frames import CORRECTED, images, frame, frames
from facade_measure import fit
import cv2

REGION=WORK.parent/'municipal'
DEST=OUTPUT/'blocks'
FORMAT=5
PARAMETERS=sha256(b''.join(Path(__file__).with_name(p).read_bytes().replace(b'\r\n',b'\n')
                         for p in ('facade_compile.py','facade_measure.py','facade_members.py','facade_entries.py','facade_joinery.py','facade_balconies.py','facade_frames.py'))).digest()[:12]


def encode_wall(slot,wall,item):
    # flags: building era, façade family, observation date, facing
    flags=item['style'] | item['era']<<3 | int(item['year']==23)<<6 | int(wall['facing']>0)<<7
    rows=item['rows']
    head=struct.pack('<HHhHHHHBB',slot,round(wall['width']*20),round(wall['base']*10),
                     round((wall['top']-wall['base'])*10),item['wall'],item['trim'],item['base'],
                     flags,len(rows))
    records=bytearray(head)
    for row in rows:
        first=round(min(b.y for b in row)*20)
        records.extend(struct.pack('<HB',first,len(row)))
        x=0
        for b in row:
            u=round(b.x*20)
            # Window centres use delta coding along the row. Heights and
            # horizontal sizes are measured to the same 5 cm increment.
            records.extend(struct.pack('<HBBBBBBB',u-x,round(b.y*20)-first,round(b.w*20),
                                       round(b.h*20),b.code,b.relief,b.shape,b.motif))
            x=u
    members=item['members']
    records.append(len(members))
    for kind,u,w,d in members:
        records.extend(struct.pack('<HBB',round(u*20)*2+kind,round(w*100),round(d*100)))
    # A slab is referenced to the same elevation as its doors. Its
    # height never exceeds 95 m, leaving the two high bits for the type.
    slabs=item.get('slabs',[])
    records.append(len(slabs))
    for x,y,w,d,k in slabs:
        records.extend(struct.pack('<HHHB',round(x*20),round(y*20)|(k<<14),round(w*20),round(d*100)))
    return records


def predictions(year,name,stamp):
    path=OUTPUT/f'proposals-{year}'/name
    if not path.exists():
        return {}
    fingerprint,items=pickle.loads(path.read_bytes())
    if fingerprint!=stamp:
        raise ValueError(f'Update stale detections first: {path}')
    return items


def process(task):
    name,stamp,refresh,legacy,pending,regional=task
    root=REGION if regional else WORK
    start=root/'survey'/name
    old=OUTPUT/'proposals-18'/name
    new=OUTPUT/'proposals-23'/name
    dest=(OUTPUT/'blocks-regional' if regional else DEST)/name if not legacy else None
    inputs=[start,CACHE/name,root/'frames'/(Path(name).stem+'.json'),CORRECTED/name,old]
    supplements=[]
    if regional:
        for year,folder in [(18,'rectified'),(23,'mesh')]:
            page=REGION/folder/name
            if (legacy and year==23) or not page.exists():
                continue
            labels=OUTPUT/f'proposals-{year}-regional'/name
            if not labels.is_file() or labels.stat().st_mtime_ns<page.stat().st_mtime_ns:
                if not pending:
                    raise ValueError(f'Update {year} detections for {name} via facade_vision.py --regional')
                dest=None
                continue
            inputs.extend([page,labels])
            if year==23:
                inputs.append(REGION/'depth'/name)
            supplements.append(year)
    survey=MESH/name
    use_mesh=not legacy and survey.exists()
    if use_mesh and (not new.exists() or new.stat().st_mtime_ns<survey.stat().st_mtime_ns):
        if not pending:
            raise ValueError(f'Update 2023 detections for {name} via facade_vision.py --mesh --resume')
        # During incremental acquisition a new view can arrive mid-build.
        # Never populate a reusable block with mismatched observations.
        use_mesh=False
        dest=None
    if use_mesh:
        inputs.extend([new,survey,MESH.parent/'depth'/name])
    if (CACHE/name).is_file() and (not old.exists() or old.stat().st_mtime<max(
            (f.stat().st_mtime for f in inputs[1:4:2] if f.exists()),default=0)):
        raise ValueError(f'Missing or outdated detections for {name}')
    if not refresh and dest and dest.exists() and dest.stat().st_mtime>=max(
            f.stat().st_mtime for f in inputs if f.exists()):
        cached=pickle.loads(dest.read_bytes())
        if cached[0]==stamp+PARAMETERS:
            return cached[1],cached[2]
    items=predictions(18,name,stamp)
    extra=predictions(23,name,stamp) if use_mesh else {}
    additions=predictions('18-regional',name,stamp) if 18 in supplements else {}
    recent=predictions('23-regional',name,stamp) if 23 in supplements else {}
    items.update(additions)
    extra.update(recent)
    stats=Counter()
    out=[]
    if items or extra:
        tile=pickle.loads(start.read_bytes())
        index=frames(tile,root/'frames')
        photos,corrected=images(CACHE/name) if (CACHE/name).exists() else ({},set())
        other=pickle.loads((MESH/name).read_bytes()) if use_mesh and extra else {}
        depth=MESH.parent/'depth'/name
        depths=pickle.loads(depth.read_bytes()) if other and depth.exists() else {}
        if additions:
            photos.update(pickle.loads((REGION/'rectified'/name).read_bytes()))
            corrected.update(additions)
        if recent:
            other.update(pickle.loads((REGION/'mesh'/name).read_bytes()))
            depth=REGION/'depth'/name
            if depth.is_file():
                depths.update(pickle.loads(depth.read_bytes()))
        buildings={}
        for key,b,w in walls(tile):
            if key not in items and key not in extra:
                continue
            current=frame(index,key,w)
            if not current:
                stats['stale']+=1
                continue
            shots={18:(photos.get(key),items.get(key),current if key in corrected else w,None)}
            if key in extra:
                shots[23]=(other.get(key),extra.get(key),current if key in recent else w,depths.get(key))
            measured=fit(w,current,b,shots)
            if not measured:
                continue
            rows=measured['rows']
            origin=key[1] | (int(key[0]=='footprints')<<24)
            if len(rows)>127 or any(len(row)>255 for row in rows):
                stats['oversized']+=1
                continue
            entries=buildings.setdefault((origin,len(b['walls'])),[])
            entries.append(encode_wall(key[2],current,measured))
            stats['walls']+=1
            if key in additions or key in recent:
                stats['regional']+=1
            for *_,kind in measured['slabs']:
                stats[('balconies','canopies','loggias')[kind]]+=1
            for kind,*_ in measured['members']:
                stats['courses' if kind else 'pilasters']+=1
            if (w.get('record') or {}).get('state')!='seen':
                stats['new_readings']+=1
            if key in extra:
                stats['with_2023']+=1
            stats['layout_'+str(measured['year'])]+=1
            for row in rows:
                for q in row:
                    stats[['windows','doors','shops'][q.kind]]+=1
                    if q.motif&15:
                        stats['lacquer']+=1
                    if q.motif&48:
                        stats['sash']+=1
                    if q.motif&192:
                        stats['transom']+=1
                    if q.shape&15:
                        stats['arch']+=1
                    if q.relief:
                        stats['depth']+=1
                    if q.code&128:
                        stats['inferred']+=1
                    elif q.source==23:
                        stats['openings_23']+=1
        for (ident,count),entries in buildings.items():
            out.append(struct.pack('<IHH',ident,count,len(entries))+b''.join(entries))
        stats['buildings']=len(buildings)
    block=struct.pack('<BH',FORMAT,len(out))+b''.join(out)
    encoded=base64.b64encode(zlib.compress(block,9)).decode() if out else ''
    stats['raw']+=len(block)
    stats['base64']+=len(encoded)
    if dest:
        write_cache(dest,(stamp+PARAMETERS,encoded,stats))
    return encoded,stats


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mirror',action='store_true',help='Use proposals made with two horizontal views')
    parser.add_argument('--tiles',type=int,nargs='+')
    parser.add_argument('--regional',action='store_true',help='Compile the extended inventory after municipal_images.py')
    parser.add_argument('--jobs',type=int,default=2)
    parser.add_argument('--weights',type=Path,default=LABELS/'lyon.safetensors')
    parser.add_argument('--resume',action='store_true',help='Reuse unchanged measurements, invalidated on parameter or input changes')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--allow-pending',action='store_true',help='Preview during acquisition using only complete pairs of images and proposals')
    parser.add_argument('--only-2018',action='store_true',help='Independent photo-only validation')
    args=parser.parse_args()
    if args.allow_pending and not args.output:
        parser.error('Write a separate preview during acquisition via --output')
    if args.only_2018 and not args.output:
        parser.error("Use --output with --only-2018")
    DEST.mkdir(parents=True,exist_ok=True)
    stamp=sha256(args.weights.read_bytes()).digest()[:12]
    if args.mirror:
        stamp+=b'm'
    if args.regional:
        (OUTPUT/'blocks-regional').mkdir(exist_ok=True,parents=True)
        keys,_=pickle.loads((REGION/'facts.pkl').read_bytes())
        paths=[REGION/'survey'/f'{key}.pkl' for key in keys]
    else:
        paths=list((WORK/'survey').glob('*.pkl'))
    paths.sort(key=lambda p:(abs(int(p.stem)),p.name))
    if args.tiles:
        paths=[p for p in paths if int(p.stem) in args.tiles]
    if not paths:
        raise ValueError('Missing survey')
    data={}
    totals=Counter()
    start=time.monotonic()
    jobs=[(p.name,stamp,not args.resume,args.only_2018,args.allow_pending,args.regional) for p in paths]
    with ProcessPoolExecutor(args.jobs,initializer=cv2.setNumThreads,initargs=(1,)) as pool:
        for i,(path,(encoded,stats)) in enumerate(zip(paths,pool.map(process,jobs)),1):
            totals.update(stats)
            if encoded:
                data[path.stem]=encoded
            if i in (1,5,20) or i%100==0 or i==len(paths):
                print(f"{i}/{len(paths)} tiles, {totals['walls']} facades, {totals['windows']} windows, "
                      f"{totals['base64']/1e6:.2f} MB, {time.monotonic()-start:.1f}s",flush=True)
    text=('// Métropole de Lyon, 2018 and 2023, Licence Ouverte. Generated by scripts/geo/facade_compile.py.\n'
          'export default '+json.dumps(data,separators=(',\n',':'))+'\n')
    path=args.output or (OUTPUT/'preview.js' if args.tiles else ROOT/'src/map/apertures.js')
    tmp=path.with_suffix('.partial')
    tmp.write_text(text,encoding='utf8',newline='\n')
    tmp.replace(path)
    report=dict(weights=stamp.hex(),tiles=len(data),**dict(totals))
    if not args.tiles and not args.only_2018:
        (OUTPUT/'coverage.json').write_text(json.dumps(report,indent=2))
    print(report)


if __name__=='__main__':
    main()
