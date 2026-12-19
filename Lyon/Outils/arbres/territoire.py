"""Produce 500 m tree tiles outside the immutable pilot. All source reads are local."""
import os
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','GDAL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import argparse,json,math,time,hashlib
from collections import Counter
import numpy as np
import cv2,rasterio,shapely
from sources import ROOT,CACHE,save_json,load
from territoire_sources import OUT,LAYERS
from territoire_contexte import Context,tile_name,in_pilot
from territoire_images import Images,cosia
from territoire_detection import reconstruct,NAMES,DIM
cv2.setNumThreads(1)
DEST=CACHE/'metropole'
WORK=CACHE/'metropole_calcul'
INDEX=CACHE/'metropole.json'
COLLECTION=('alignement+pcrs','alignement','pcrs+mns','cosia+mns','ortho+mns')
SIZE=2000
BORDER=44

def compact(path,values):
    path.parent.mkdir(exist_ok=True,parents=True)
    raw=json.dumps(values,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
    tmp=path.with_suffix('.tmp')
    tmp.write_bytes(raw)
    tmp.replace(path)
    return len(raw)

def export(out,ctx,tiles,folder):
    """Only real survey records carry a botanical determination or a public ID."""
    groups={t:[] for t in tiles}
    if out:
        xy=out['xy'];attr=out['attr']
        m=NAMES[out['m']].tolist()
        s=out['scale'].round(5).tolist()
        ht=np.asarray(out['h'],float).round(2).tolist()
        z=np.asarray(out['z'],float).round(3).tolist()
        rx=out['radius'].round(2).tolist()
        yaws=out['yaw'].round(2).tolist()
        categories=out['cat'].tolist()
        parks=out['park'].tolist()
        aid=attr['aid'].tolist();pid=attr['pid'].tolist()
        genres=attr['genre'].tolist();species=attr['essence'].tolist()
        towns=ctx.names[out['district']].tolist()
        hobs=np.asarray(out['mns'],float).round(2).tolist()
        for i,(x,y) in enumerate(xy.tolist()):
            t=(int(x//500)*500,int(y//500)*500)
            category=categories[i]
            row=dict(id=m[i],e=x,n=y,h=z[i],scale=s[i],yaw=yaws[i]%360,rayon=rx[i],hauteur=ht[i],
                     origine=COLLECTION[category],genre=genres[i])
            if category<=2:
                if aid[i]:
                    row['source_id']='A'+str(aid[i])
                    row['essence']=species[i]
                    if pid[i]:row['pcrs']=pid[i]
                else:row['source_id']='P'+str(pid[i])
                row['hauteur_mns']=hobs[i] if hobs[i]>1.8 else None
            if parks[i]:row['parc']=True
            groups[t].append(row)
    summaries=[]
    for (x,y),rows in sorted(groups.items()):
        key=tile_name(x,y)
        length=compact(folder/(key+'.json'),rows)
        summaries.append(dict(id=key,bbox=[x,y,x+500,y+500],count=len(rows),bytes=length,
              measured=sum(int(t['origine'] in COLLECTION[:3]) for t in rows),
              in_park=sum(int(t.get('parc',False)) for t in rows)))
    return summaries

def review(out,ctx,bounds,core,land,H):
    """Compare modelled horizontal ellipses with source canopy support."""
    x0,y0,xm,ym=bounds
    stats={'districts':{},'origines':{},'modeles':{},'genres':{}}
    if not out:return stats
    xy=out['xy']
    stats['origines']=dict(Counter(COLLECTION[i] for i in out['cat']))
    stats['modeles']=dict(Counter(NAMES[out['m']].tolist()))
    stats['genres']=dict(Counter(str(k) for k in out['attr']['genre'] if k is not None))
    stats['dans_parcs']=int(out['park'].sum())
    for k in np.unique(out['district']):
        group=out['district']==k
        stats['districts'][str(ctx.names[k])]=dict(total=int(group.sum()),inventaire=int((group&(out['cat']<=1)).sum()),
             axes_pcrs=int((group&(out['attr']['pid']>0)).sum()),parcs=int((group&out['park']).sum()),
             derives=int((group&(out['cat']>=3)).sum()))
    modelmask=np.zeros(land.shape,dtype='uint8')
    radii=(out['scale'][:,:2]*(DIM[out['m'],1:2]*.5)*16).round().astype(int)
    pixels=((xy-[x0,ym])*[16,-16]-8).round().astype(int)
    for (x,y),(rx,ry),yaw in zip(pixels.tolist(),radii.tolist(),out['yaw'].tolist()):
        cv2.ellipse(modelmask,(x,y),(rx,ry),-yaw,0.,360.,1,-1,shift=4)
    reference=(land!=0)&(H>3.5)&(H<46)
    modelmask=modelmask.astype(bool)
    # Exclude an 8 m strip along processing seams so the displayed overlap
    # never depends on missing crowns from a neighbouring processing block.
    sl=slice(BORDER+8,-BORDER-8)
    exclude=np.zeros(land.shape,bool)
    bx0,by0,bx1,by1=core
    if bx0<843650 and bx1>842350 and by0<6519550 and by1>6518650:
        exclude[max(0,ym-6519550):min(ym-y0,ym-6518650),max(0,842350-x0):min(xm-x0,843650-x0)]=True
    region=rasterio.features.rasterize([shapely.clip_by_rect(ctx.boundary,*bounds)],land.shape,
            transform=rasterio.transform.from_origin(x0,ym,1.,1.),dtype='uint8').astype(bool)
    domain=region[sl,sl]&~exclude[sl,sl]
    ref=reference[sl,sl]&domain
    got=modelmask[sl,sl]&domain
    stats['score_m2']=dict(reference=int(ref.sum()),empreintes=int(got.sum()),commun=int((ref&got).sum()),
                            domaine=int(domain.sum()))
    return stats

def save_measures(path,out):
    if not out:
        arrays={'xy':np.empty((0,2))}
    else:
        arrays={k:out[k] for k in ('xy','cat','park','m','district','z','h','radius','yaw','scale','mns','cosia')}
        for k in ('h','radius','yaw','scale','z','mns'):arrays[k]=arrays[k].astype(np.float32)
        arrays['aid']=out['attr']['aid']
        arrays['pid']=out['attr']['pid']
    tmp=path.with_suffix('.tmp.npz')
    np.savez(tmp,**arrays)
    tmp.replace(path)

def groups(ctx):
    blocks={}
    for x,y in ctx.domain_tiles():
        blocks.setdefault((x//SIZE*SIZE,y//SIZE*SIZE),[]).append((x,y))
    def rank(b):
        x,y=b
        return math.hypot(x+SIZE/2-843000,y+SIZE/2-6519300)
    return [(b,blocks[b]) for b in sorted(blocks,key=rank)]

def fingerprint(ctx,bounds):
    x,y,xm,ym=bounds
    stats=[]
    for e in range((x//500)*500,xm,500):
        for n in range((y//500)*500,ym,500):
            path=ctx.roads/(tile_name(e,n)+'.geojson')
            if path.exists():
                row=path.stat()
                stats.append((path.name,row.st_size,row.st_mtime_ns))
    return hashlib.sha256(repr(stats).encode('ascii')).hexdigest()

def overview(ctx,records,expected,final):
    sub=[r for k in sorted(records) for r in records[k]['tiles']]
    diag=Counter();classes=Counter();models=Counter();coverage=Counter();districts={};genres=Counter()
    for rec in records.values():
        diag.update(rec['exclusions'])
        score=rec['review']
        classes.update(score.get('origines',{}));models.update(score.get('modeles',{}))
        genres.update(score.get('genres',{}));coverage.update(score.get('score_m2',{}))
        for city,numbers in score.get('districts',{}).items():
            districts.setdefault(city,Counter()).update(numbers)
    count=sum(t['count'] for t in sub)
    assert count==sum(classes.values())==sum(models.values())==sum(r['total'] for r in districts.values())
    volumes={k:load(OUT/(k+'.json'))['transferred_bytes'] for k in [*LAYERS,'mns_2m','mns_1m_centre'] if (OUT/(k+'.json')).exists()}
    data=dict(schema='lyon.arbres.metropole.v1',crs='EPSG:2154',vertical='NGF IGN69',step_m=500,
       excluded_pilot=[842350,6518650,843650,6519550],complete=bool(final and len(records)==expected),
       blocks=len(records),expected_blocks=expected,tiles_count=len(sub),count=count,park_count=sum(t['in_park'] for t in sub),
       bytes=sum(t['bytes'] for t in sub),districts=dict(sorted(districts.items())),
       inputs=dict(ctx.inventory.counts),download_bytes=volumes,model_counts=dict(models.most_common()),
       origins=dict(classes.most_common()),genera=dict(genres.most_common()),selection=dict(diag),
       comparison_m2=dict(coverage),tiles=sub)
    save_json(INDEX,data)

def build(limit=0,refresh=False,review_only=False):
    start=time.monotonic()
    DEST.mkdir(exist_ok=True,parents=True);WORK.mkdir(exist_ok=True,parents=True)
    ctx=Context(); images=Images()
    jobs=groups(ctx)
    sections={}
    with rasterio.Env(GDAL_CACHEMAX=134217728,GDAL_NUM_THREADS='1'):
        for index,(corner,tiles) in enumerate(jobs,1):
            if limit and index>limit:break
            key=tile_name(*corner)
            core=(min(x for x,y in tiles),min(y for x,y in tiles),max(x for x,y in tiles)+500,max(y for x,y in tiles)+500)
            bounds=tuple(v+delta for v,delta in zip(core,[-BORDER,-BORDER,BORDER,BORDER]))
            hash_roads=fingerprint(ctx,bounds)
            summary=WORK/(key+'.json')
            poses=WORK/(key+'.npz')
            if not refresh and summary.exists() and poses.exists():
                record=load(summary)
                if record['roads']==hash_roads and all((DEST/(t['id']+'.json')).exists() for t in record['tiles']):
                    sections[corner]=record
                    continue
            if review_only:raise ValueError(f'Block missing or stale {key}')
            a=time.monotonic()
            blocks=ctx.blockers(bounds)
            h,rgb,_=images.read_all(bounds)
            land=cosia(bounds)
            out,diag=reconstruct(ctx,(h,rgb,land),bounds,core,blocks)
            stats=review(out,ctx,bounds,core,land,h)
            stems=export(out,ctx,tiles,DEST)
            save_measures(poses,out)
            record=dict(id=key,bounds=bounds,core=core,roads=hash_roads,exclusions=diag,review=stats,tiles=stems)
            save_json(summary,record)
            sections[corner]=record
            if index%5==0 or index==1:
                overview(ctx,sections,len(jobs),False)
            print(index,'/',len(jobs),key,diag.get('poses',0),'poses',round(time.monotonic()-a,2),'s',
                  round(time.monotonic()-start,1),'s total',flush=True)
            del h,rgb,land,blocks,out
    images.close()
    # Do not mark the index complete until the supplying road masks have
    # finished and the files used for every processed block remain current.
    stale=[row['id'] for row in sections.values() if fingerprint(ctx,row['bounds'])!=row['roads']]
    axis_meta=ROOT/'Cache'/'axes'/'index.json'
    ready=load(axis_meta).get('complete',False) if axis_meta.exists() else False
    overview(ctx,sections,len(jobs),not stale and ready)
    print('stale blocks',len(stale),'roads ready',ready,'summary',INDEX,flush=True)
    if stale:print(stale[:16])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--limit',type=int,default=0,help='Process only the first N regional blocks.')
    p.add_argument('--refresh',action='store_true',help='Regenerate even if the cached block exists.')
    p.add_argument('--review-only',action='store_true')
    a=p.parse_args()
    build(a.limit,a.refresh,a.review_only)

