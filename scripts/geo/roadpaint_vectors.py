"""Join matching COG components into game-coordinate survey candidates."""
import argparse
import json
import math
from roadpaint_masks import Masks
from roadpaint_scan import ROOT, np
from scipy.spatial import cKDTree


def yields(boxes):
    """Three or more 50 x 50 cm marks at 1 m pitch (IISR 117-4).

    Fit one transverse row, leaving direction to the facing traffic sign.
    """
    if len(boxes)<3:
        return
    xy = np.array([b[:2] for b in boxes])
    near = cKDTree(xy)
    chains=[]
    for i,adjacent in enumerate(near.query_ball_point(xy,1.14)):
        for j in adjacent:
            if j<=i: continue
            axis=xy[j]-xy[i]
            length=np.linalg.norm(axis)
            if length<.84: continue
            axis/=length
            normal=np.array([-axis[1],axis[0]])
            pool=near.query_ball_point(xy[i],12)
            shift=xy[pool]-xy[i]
            t=shift@axis
            gap=np.abs(shift@normal)
            keep=(gap<.16+.025*np.abs(t))&(np.abs(t-np.round(t))<.21)
            hits=sorted((d,k) for k,d,ok in zip(pool,t,keep) if ok)
            if len(hits)<3:continue
            u=v=next(k for k,(_,index) in enumerate(hits) if index==i)
            while u>0 and .81<hits[u][0]-hits[u-1][0]<1.19:u-=1
            while v+1<len(hits) and .81<hits[v+1][0]-hits[v][0]<1.19:v+=1
            if v-u<2:continue
            ids=[p for _,p in hits[u:v+1]]
            line=xy[ids[-1]]-xy[ids[0]]
            pitch=np.linalg.norm(line)/(v-u)
            error=max(np.linalg.norm(xy[k]-xy[ids[0]]-line*r/(v-u)) for r,k in enumerate(ids))
            if error>.157 or not .9<pitch<1.125:continue
            width=np.median([w for k in ids for w in boxes[k][2:4]])
            bright=np.mean([boxes[k][4] for k in ids])
            if not .41<=width<=.619 or bright<.60:continue
            score=min(.99,.52+.31*bright+.055*len(ids)-error*.65-abs(pitch-1))
            chains.append((len(ids),score,ids,xy[ids].mean(axis=0),math.atan2(line[1],line[0]),pitch,width))
    used=set()
    for n,score,ids,center,angle,pitch,width in sorted(chains,key=lambda p:(-p[0],-p[1])):
        if used.intersection(ids):continue
        used.update(ids)
        yield [0,*center,angle,n,pitch,width,score]


def vectors(overview=False):
    g=Masks(overview)
    arrows,boxes=[],[]
    rows=[]
    for file in sorted(ROOT.glob(f"glyphs-{g.scale}-*.json")):
        n=int(file.stem.split("-")[-1])
        rows.extend([n,n+1,n+2])
        a,b=json.loads(file.read_text())
        arrows.extend(a)
        boxes.extend(b)
    result=[]
    if arrows:
        x,y,a,k,r,score,strong=np.array(arrows).T
        X,Z=g.unproject(x,y)
        U,V=g.unproject(x+g.scale*np.sin(a),y-g.scale*np.cos(a))
        for t in range(len(k)):
            if (score[t]<(.902 if k[t]==1 else .846) or strong[t]<.5):continue
            angle=math.atan2(V[t]-Z[t],U[t]-X[t])
            result.append([int(k[t]),X[t],Z[t],angle,r[t],0,0,score[t]])
    total=len(result)
    if boxes:
        x,y,a,w,h,b=np.array(boxes).T
        X,Z=g.unproject(x,y)
        result.extend(yields(list(zip(X,Z,w,h,b))))
    print(f"{len(rows)} rows, {len(arrows)} candidates, {total} arrow stencils, {len(result)-total} T'2 rows")
    data=dict(rows=rows,scale=g.scale,detections=result)
    (ROOT/f"candidates-{g.scale}.json").write_text(json.dumps(data,separators=(',',':')))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--overview",action="store_true")
    vectors(p.parse_args().overview)
