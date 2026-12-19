"""Choix de vue, rectification et planches de contrôle des façades.""" 
import argparse, json, cv2
import numpy as np
from batie import index, planes, ORIGIN, CACHE, LineString
from panoramas import catalogue, photo, depth_plane
from façades_data import FACES

def wallset(data=None,faces=FACES):
    if data is None:data=index()
    out={}
    for tag,(typ,ws,pref) in faces.items():
        b=data['6938'+typ]
        if isinstance(ws,int):ws=[ws]
        walls=[w for w in planes(b) if w['index'] in ws]
        assert len(walls)==len(ws),tag
        w=walls[0].copy()
        if len(ws)>1:
            xy=np.vstack([q['vertices'][:,:2] for q in walls])
            left=xy[((xy-w['left'])@w['u']).argmin()]
            right=xy[((xy-w['left'])@w['u']).argmax()]
            l=np.linalg.norm(right-left)
            u=(right-left)/l
            w.update(left=left,right=right,mid=(left+right)*.5,u=u,normal=np.array([u[1],-u[0]]),
                     length=l,edge=LineString([left,right]),top=max(q['top'] for q in walls),
                     base=min(q['base'] for q in walls))
        w.update(tag=tag,indices=ws,seq=pref,pieces=walls)
        out[tag]=w
    return out

def candidates(w,rows,pref=None,maxdist=60):
    matches=[]
    for r in rows.values():
        if pref and not r['seq'].startswith(pref):continue
        rel=r['pos']-w['mid']; dx=rel@w['u']; d=rel@w['normal']
        if d<3. or d>maxdist: continue
        if abs(dx)>maxdist:continue
        score=np.hypot(dx,(d-max(14, w['length']*.54))*.74)
        matches.append((score,dx,d,r['id'],r))
    return sorted(matches)

def assigned(walls,rows,choices=None):
    out={}
    for tag,w in walls.items():
        if choices and choices.get(tag):
            key,= [key for key in rows if key.startswith(choices[tag])]
            r=rows[key]
        else:
            r=candidates(w,rows,w['seq'])[0][-1]
        out[tag]=r
    return out

def text(img,s,pt,color=(215,226,250),size=.52):
    cv2.putText(img,s,pt,cv2.FONT_HERSHEY_SIMPLEX,size,color,1,cv2.LINE_AA)

def planche(walls,picked,name,quality='sd',fetch=False, margin=6,ppm=12, cols=3,nrows=2,auto=False):
    for i,tag in enumerate(walls):
        w,r=walls[tag],picked[tag]
        index=i%(cols*nrows)
        a,b=index%cols,index//cols
        if index==0:sheet=np.full((nrows*545,cols*497,3),28,np.uint8)
        target=sheet[b*545:(b+1)*545,a*497:(a+1)*497]
        try:pixels=photo(r['id'],quality,fetch)
        except Exception as e:
            print(tag,str(e),flush=True)
            pixels=None
        h=w['top']-w['base']; l=w['length']
        scale=min(ppm,475/(l+2*margin),487/(h+2*margin))
        if pixels is not None:
            img=depth_plane(w,pixels,r,margin=margin,ppm=scale)
            x=(497-img.shape[1])//2
            y=34+(490-img.shape[0])//2
            target[y:y+len(img),x:x+img.shape[1]]=img
            for u in (0,l):
                for v in (0,h):
                    cx=round(x+scale*(margin+u)); cy=round(y+scale*(margin+v))
                    cv2.drawMarker(target,(cx,cy),(64,240,255),cv2.MARKER_CROSS,12)
        rel=r['pos']-w['mid']; dx=rel@w['u']; d=rel@w['normal']
        text(target,f"{tag}  {r['id'][:7]}   {l:.1f} x {h:.1f} m   {r['date'][:10]}",(12,21))
        text(target,f"seq {r['seq'][:7]}   camera {dx:+.1f} / {d:.1f}  ppm {scale:.1f}",(12,538))
        if index==cols*nrows-1 or i==len(walls)-1:
            path=CACHE/f'{name}_{i//(cols*nrows):02}.jpg';cv2.imwrite(str(path),sheet,[1,92]);print(path,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fetch',action='store_true')
    p.add_argument('--quality',default='sd',choices=['sd','hd'])
    p.add_argument('tags',nargs='*')
    args=p.parse_args()
    walls=wallset()
    if args.tags:walls={t:walls[t] for t in args.tags}
    picked=assigned(walls,catalogue())
    (CACHE/'choix.json').write_text(json.dumps({tag:r['id'] for tag,r in picked.items()},indent=2))
    planche(walls,picked,'choix',args.quality,args.fetch)
