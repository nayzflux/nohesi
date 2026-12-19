"""Calibrate inferred crown widths against the unoccupied edge of measured canopy.

Inventory diameters and trunk positions never change. The default runs a
read-only sample on a subset of blocks. --appliquer evaluates all blocks,
keeps only evidence-supported gains and rewrites the affected tile files.
"""
import argparse,math,time
from collections import Counter
import numpy as np
import cv2,shapely
from territoire import Context,groups,tile_name,WORK,DEST,INDEX,load,save_json,compact,overview,BORDER
from territoire_images import Images,cosia
from territoire_detection import DIM
from territoire_controles import validate_models

def cover(out,bounds):
    x,y,xm,ym=bounds
    xy=out['xy']
    canvas=np.zeros((ym-y,xm-x),np.uint8)
    radii=(out['scale'][:,:2]*(DIM[out['m'],1:2]*.5)*16).round().astype(int)
    pixels=((xy-[x,ym])*[16,-16]-8).round().astype(int)
    for (a,b),(rx,ry),yaw in zip(pixels.tolist(),radii.tolist(),out['yaw'].tolist()):
        cv2.ellipse(canvas,(a,b),(rx,ry),-yaw,0.,360.,1,-1,shift=4)
    return canvas.astype(bool)

def proposal(out,H,land,current,bounds,barriers,contact):
    x0,y0,xm,ym=bounds
    # Public inventory and scaled geometry share a single transform.
    # Only unmeasured diameters have the freedom to grow.
    selected=(out['cat']>=2)&(out['cat']<=3)&(out['radius']>1.8)
    idx=np.flatnonzero(selected)
    if not len(idx):return np.zeros(len(selected),bool)
    dims=DIM[out['m'][idx]]
    yaw=np.deg2rad(out['yaw'][idx]).astype(np.float32)
    coords=out['xy'][idx]-[x0,ym]
    x,y=coords.T
    rx,ry=(out['scale'][idx,:2]*dims[:,1:2]*.5).T
    # Probe 24 directions in the local oriented ellipse. Valid support
    # requires a tree-class pixel and realistic relative CHM at the fringe.
    alphas=(np.arange(24)+.5)*np.pi/12
    ca,sa=np.cos(alphas),np.sin(alphas)
    dx=np.cos(yaw[:,None])*rx[:,None]*ca-np.sin(yaw[:,None])*ry[:,None]*sa
    dy=np.sin(yaw[:,None])*rx[:,None]*ca+np.cos(yaw[:,None])*ry[:,None]*sa
    shoulder=np.maximum(3.5,.295*out['h'][idx])[:,None]
    support=[];gaps=[]
    for factor in (1.055,1.165,1.275):
        xi=np.floor(x[:,None]+factor*dx).astype(np.int32)
        yi=np.floor(-y[:,None]-factor*dy).astype(np.int32)
        possible=(land[yi,xi]>0)&(H[yi,xi]>shoulder)&(H[yi,xi]<46.)
        support.append(possible)
        gaps.append(possible&~current[yi,xi])
    sup=np.mean(support,axis=0)
    gap=np.mean(gaps,axis=0)
    growth=np.ones((len(idx),2))
    for j,w in enumerate((ca**2,sa**2)):
        observed=(sup*w).sum(axis=1)/w.sum()
        available=(gap*w).sum(axis=1)/w.sum()
        growth[:,j]+=np.clip((observed-.54)*.59,0,.24)*np.clip(available/.255,0,1)
    # A limited extent is still required for uninterrupted woods, where the
    # projected cover cannot be attributed uniquely to any single tree.
    maxwidth=np.minimum(np.where(out['cosia'][idx]==8,.74,.892)*out['h'][idx]+1.86,23.5)
    limit=np.maximum(1.,np.minimum(maxwidth[:,None]/(out['scale'][idx,:2]*dims[:,1:2]),3.24/out['scale'][idx,:2]))
    growth=np.minimum(limit,growth)
    growth[growth<1.035]=1.
    usable=np.flatnonzero(growth.max(axis=1)>1.)
    idx=idx[usable];growth=growth[usable]
    if not len(idx):return np.zeros(len(selected),bool)
    # Growing a model also grows its trunk. Recheck all obstacles with both
    # a trunk allowance and the measured maximum collar radius of the mesh.
    scale=out['scale'][idx,:2]*growth
    expanded=np.maximum(.8*DIM[out['m'][idx],3],contact[out['m'][idx]])*scale.max(axis=1)
    obstructed=np.zeros(len(idx),bool)
    points=shapely.points(out['xy'][idx])
    for name,tree in barriers.items():
        margin={'chaussee':.095,'bati':.24,'murs':.084,'eau':.115}[name]
        safe=expanded+margin+np.where(out['cat'][idx]>=3,.42,0)
        if len(tree):obstructed[tree.query(points,predicate='dwithin',distance=safe)[0]]=True
    good=idx[~obstructed]
    out['scale'][good,:2]=scale[~obstructed]
    out['radius'][good]=out['scale'][good,:2].max(axis=1)*DIM[out['m'][good],1]*.5
    corrected=np.zeros(len(selected),bool);corrected[good]=True
    return corrected

def evaluation(ctx,imgs,contact,rec,out):
    bounds=rec['bounds']; x0,y0,xm,ym=bounds
    land=cosia(bounds)
    H,_,_=imgs.read_all(bounds,colour=False)
    current=cover(out,bounds)
    blocks=ctx.blockers(bounds)
    changed=proposal(out,H,land,current,bounds,blocks,contact)
    proposed=cover(out,bounds)
    ref=(land>0)&(H>3.5)&(H<46)
    border=BORDER+8
    interior=np.zeros_like(current);interior[border:-border,border:-border]=True
    added=proposed&~current&interior
    removed=current&~proposed&interior
    gain=int((added&ref).sum())-int((removed&ref).sum())
    area=int(added.sum())-int(removed.sum())
    # Accept only when at least 3/4 of additional projected canopy pixels
    # agree with recorded vegetation. Score on the original review domain.
    accepted=area>0 and gain>=.75*area
    record=dict(eligible=int(changed.sum()),added_m2=area,confirmed_m2=gain,accepted=bool(accepted))
    if accepted:
        import rasterio
        region=rasterio.features.rasterize([shapely.clip_by_rect(ctx.boundary,*bounds)],land.shape,
            transform=rasterio.transform.from_origin(x0,ym,1.,1.),dtype='uint8').astype(bool)
        if x0<843650 and xm>842350 and y0<6519550 and ym>6518650:
            region[max(0,ym-6519550):min(ym-y0,ym-6518650),max(0,842350-x0):min(xm-x0,843650-x0)]=False
        region&=interior
        score=rec['review']['score_m2']
        assert int(region.sum())==score['domaine']
        assert int((region&ref).sum())==score['reference']
        rec['review']['before_adjustment_m2']=dict(score)
        score.update(empreintes=int((proposed&region).sum()),commun=int((proposed&ref&region).sum()))
    return record,changed

def update(key,rec,out,changed):
    x,y=out['xy'].T
    for item in rec['tiles']:
        a,b,c,d=item['bbox']
        ii=np.flatnonzero((x>=a)&(x<c)&(y>=b)&(y<d))
        if not changed[ii].any():continue
        path=DEST/(item['id']+'.json')
        rows=load(path)
        assert len(rows)==len(ii)
        for t,j in zip(rows,ii):
            if changed[j]:
                assert t['e']==x[j] and t['n']==y[j] and not out['aid'][j]
                t['scale'][:2]=np.asarray(out['scale'][j,:2],float).round(5).tolist()
                t['rayon']=round(float(out['radius'][j]),2)
        item['bytes']=compact(path,rows)
    tmp=WORK/(key+'.tmp.npz')
    np.savez(tmp,**out)
    tmp.replace(WORK/(key+'.npz'))

def main(apply=False):
    started=time.perf_counter()
    if apply and not load(INDEX)['complete']:raise RuntimeError('Run territoire.py to completion first')
    ctx=Context();jobs=groups(ctx);imgs=Images()
    contact,_,_=validate_models()
    records={};summary=Counter()
    for i,(corner,tiles) in enumerate(jobs):
        if not apply and i not in (0,1,6,12,16,24,46,54,67,86,94,105):continue
        key=tile_name(*corner)
        path=WORK/(key+'.json')
        if not path.exists():
            if apply:raise RuntimeError(key)
            continue
        rec=load(path);records[corner]=rec
        if 'ajustement' in rec:review=rec['ajustement']
        else:
            with np.load(WORK/(key+'.npz'),allow_pickle=False) as z:out=dict(z.items())
            if not len(out['xy']):continue
            review,changed=evaluation(ctx,imgs,contact,rec,out)
            if apply:
                if review['accepted']:update(key,rec,out,changed)
                rec['ajustement']=review
                save_json(path,rec)
        if review['accepted']:summary.update(review)
        else:summary['kept']+=1
        if not apply or i%16==0:print(i,key,review,round(time.perf_counter()-started,1),flush=True)
    imgs.close()
    if apply:
        overview(ctx,records,len(jobs),True)
        save_json(WORK/'ajustement.json',dict(summary),2)
    print(dict(summary))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--appliquer',action='store_true')
    main(p.parse_args().appliquer)

