"""Sample lateral road profiles to recover narrow marking runs and modulation.

An observed white blob is insufficient evidence of a lane stripe. Enforce
longitudinal continuity and a robust cross-section. Shorter strokes require
a measured neighbouring stroke at the same offset and a supported spacing.
"""
import json
import argparse
import time
from roadpaint_scan import cv, np, ROOT, WIDTH, corridors
from roadpaint_masks import Masks


def measure(mask, center, path):
    # Track parallel separators within 85 cm of the nominal lane limit.
    axis=np.arange(-21,22,dtype="f")
    X=center[:,0,None]+path[:,0,None]*axis
    Y=center[:,1,None]+path[:,1,None]*axis
    strip=cv.remap(mask,X.astype("f"),Y.astype("f"),cv.INTER_NEAREST)
    active=strip>0
    start=active[:,1:] & ~active[:,:-1]
    row,k=np.nonzero(start)
    if not len(row): return np.empty((0,3))
    k=k+1
    safe=(k>=1)&(k<len(axis)-1)
    row,k=row[safe],k[safe]
    a=np.minimum(k[:,None]+np.arange(7),len(axis)-1)
    section=strip[row[:,None],a]
    # candidate 10..30 cm wide with dark on either side
    n=(section==0).argmax(axis=1)
    delta=axis[k]+.5*(n-1)
    quality=(section*(np.arange(7)<n[:,None])).sum(axis=1)
    ok=(n>=2)&(n<=6)&(np.abs(delta)<=17)&(quality>=n*1.49)
    row,delta,n=row[ok],delta[ok],n[ok]
    # Prefer the nearest of two plausible traces.
    order=np.lexsort((np.abs(delta),row))
    take=order[np.r_[True,np.diff(row[order])>0]] if len(order) else []
    return np.column_stack((row[take],delta[take],n[take]))


def samples(grid, data, rows, part=0, parts=1):
    A = data[:,:2].astype("d")
    B = data[:,2:4].astype("d")
    u,v=grid.project(*A.T)
    U,V=grid.project(*B.T)
    pixel=np.column_stack((u,v))
    travel=np.column_stack((U-u,V-v))
    length=np.linalg.norm(B-A,axis=1)
    right=travel[:,::-1]*[-1,1]/np.linalg.norm(travel,axis=1)[:,None]
    count=data[:,10].astype("i")
    i0=((u+U)*.5//WIDTH).astype("i")
    j0=((v+V)*.5//512).astype("i")
    valid=np.isin(j0,list(rows))&(count>1)&(length>.04)
    ix=np.flatnonzero(valid)
    blocks=i0[ix]*10000+(j0[ix]//3)*3
    keys=ix[np.argsort(blocks)]
    ids,n=np.unique(blocks,return_counts=True)
    offsets=np.r_[0,np.cumsum(n)]
    found=[]
    radius=465
    t=time.monotonic()
    for num in range(len(ids)*part//parts, len(ids)*(part+1)//parts):
        key=ids[num]
        indexes=keys[offsets[num]:offsets[num+1]]
        col,row=divmod(key,10000)
        if not len(indexes):continue
        origin=np.array([col*WIDTH-radius,row*512-radius])
        mask=grid.crop(*origin,WIDTH+2*radius,3*512+2*radius)
        for lane in range(1,int(count[indexes].max())):
            q=indexes[count[indexes]>lane]
            s=data[q,9].astype("d")
            start=np.ceil(s*8-1e-4).astype("i")
            end=np.ceil((s+length[q])*8-1e-4).astype("i")
            points=end-start
            idsq=np.repeat(q,points)
            if not len(idsq):continue
            tick=np.arange(len(idsq))+np.repeat(start-np.cumsum(points)+points,points)
            t0=(tick/8-data[idsq,9])/length[idsq]
            unit=right[idsq]
            half=data[idsq,4]*(1-t0)+data[idsq,5]*t0
            offset=(2*lane/count[idsq]-1)*half
            center=pixel[idsq]+travel[idsq]*t0[:,None]+unit*offset[:,None]*20-origin-.5
            hits=measure(mask,center,unit)
            if not len(hits):continue
            ii=hits[:,0].astype("i")
            sel=idsq[ii]
            found.append(np.column_stack((data[sel,8],count[sel],np.full(len(ii),lane),tick[ii],hits[:,1:])))
        if num%500==0:print("profile blocks",num,len(ids),round(time.monotonic()-t,1),flush=True)
    return np.vstack(found) if found else np.empty((0,6))


def sample_part(job):
    part,parts,rows=job
    cv.setNumThreads(1)
    return samples(Masks(),corridors(),rows,part,parts)


def traces(hits):
    # The longest qualifying gaps for the different modulations are 10 m,
    # 5 m, 3.5 m and 1.33 m. Keep their measured lengths, including gaps.
    key=hits[:,0]*100+hits[:,1]*10+hits[:,2]
    order=np.lexsort((hits[:,3],key))
    p,k=hits[order],key[order]
    cut=(np.diff(k)!=0)|(np.diff(p[:,3])>3)|(np.abs(np.diff(p[:,4]))>3.1)
    indexes=np.r_[0,np.flatnonzero(cut)+1,len(p)]
    raw=[]
    for i,j in zip(indexes[:-1],indexes[1:]):
        if j-i<9:continue
        run=p[i:j]
        size=run[-1,3]-run[0,3]+1
        if j-i<size*.79:continue
        d=np.median(run[:,4])
        w=np.median(run[:,5])
        if w>5.5 or np.mean(np.abs(run[:,4]-d))>1.82 or np.mean(np.abs(run[:,5]-w))>1.22:
            continue
        if np.max(np.abs(run[:,4]-d))>5:continue
        start=max(0,run[0,3]-.5)/8
        end=(run[-1,3]+.5)/8
        raw.append((int(k[i]),start,end,float(d)*.05,float(w)*.05,(j-i)/size))
    accepted=[]
    for i,row in enumerate(raw):
        key,start,end,offset,w,confidence=row
        period=0
        for other in raw[max(0,i-2):i]+raw[i+1:i+3]:
            if key!=other[0] or abs(other[3]-offset)>.21:continue
            delta=abs(other[1]-start)
            for span,length in [(4.33,3),(6.5,3),(13,3),(6.5,1.5),(3.5,1.5)]:
                if (abs(delta-span)<.64 and abs(end-start-length)<.53 and
                        abs(other[2]-other[1]-length)<.53):
                    period=span
        if period==0 and (end-start<7.5 or confidence<.865):continue
        accepted.append([key//100,(key//10)%10,key%10,round(start*100),round(end*100),
                         round(offset*100),round(min(w,.22)*100),round(confidence*100),round(period*100)])
    return accepted


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows",type=int)
    parser.add_argument("--workers",type=int,default=1,choices=range(1,17))
    args=parser.parse_args()
    cv.setNumThreads(1)
    grid=Masks()
    rows=sorted(int(p.stem) for p in grid.folder.glob("*.mask"))
    rows=sorted([r for r in rows if r-1 in rows and r+1 in rows],
                key=lambda r:abs(r-grid.project(0.,0.)[1]//512))
    if args.workers==1:
        hits=samples(grid,corridors(),rows[:args.rows])
    else:
        from concurrent.futures import ProcessPoolExecutor
        # Keep the original spatial order, including for tied detections.
        jobs=[(i,args.workers,rows[:args.rows]) for i in range(args.workers)]
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            hits=np.vstack(list(pool.map(sample_part,jobs)))
    if not len(hits): raise ValueError("No line evidence")
    strokes=traces(hits)
    print("ink samples",len(hits),"strokes",len(strokes),"continuous",sum(not row[-1] for row in strokes))
    target=ROOT/"traces.json"
    target.with_suffix(".tmp").write_text(json.dumps(strokes))
    target.with_suffix(".tmp").replace(target)
