"""Evaluate detections against hand annotations excluded from all training.

Only complete visible regions are annotated. Associate boxes one-to-one
inside each annotated crop. No score here claims accuracy for occluded
buildings, whole addresses or the unobserved side of a street.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import pickle
import math

from facade_images import MESH
from facade_labels import HOLDOUT, RESERVED, CLASSES, EXCLUDED, EXCLUDED_2018, EXCLUDED_MESH, WORK, ROOT, SCALE, hand
import numpy as np
TEST = ROOT/'test/fixtures/facade-validation.json'
MESH_TEST = ROOT/'test/fixtures/facade-validation-2023.json'
GROUND_2018 = ROOT/'test/fixtures/facade-ground-2018.json'
GROUND_2023 = ROOT/'test/fixtures/facade-ground-2023.json'


def grid(wall, profile):
    r = wall.get('record')
    if not r or not r.get('n'):
        return []
    width, height = wall['width'], wall['top']-wall['base']
    first,pitch = round(r['first']*10)*.1,round(r['pitch']*20)*.05
    sill,step = round(r['sill']*10)*.1,round(r['storey']*50)*.02
    n,m = r['n'],r['m']
    delta = None
    if profile:
        from facade_openings import measurements
        delta = measurements(wall,profile)
    def axis(k, i, size):
        if not delta or not delta[k][2*i+1]:
            return 0,round(size*20)*.05
        q = delta[k][2*i]
        return (q-256 if q>=128 else q)*.05,delta[k][2*i+1]*.05
    boxes=[]
    for j in range(m):
        dy,h=axis(1,j,r['wh'])
        y=height-sill-j*step-dy
        h=max(.35,min(h,step-.48-dy))
        if y<h+.07:
            continue
        for i in range(n):
            dx,w=axis(0,i,r['ww'])
            x=first+i*pitch+dx
            w=min(w,pitch-2*abs(dx)-.12 if n>1 else math.inf,
                  2*(min(x,width-x)-.1))
            if w>.3:
                boxes.append(((x-w*.5)*SCALE,(y-h)*SCALE,(x+w*.5)*SCALE,y*SCALE,0))
    return boxes


def iou(a,b):
    common=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    area=lambda c:(c[2]-c[0])*(c[3]-c[1])
    return common/(area(a)+area(b)-common)


class Compare:
    def __init__(self):
        self.true = self.drawn = self.hit = self.distinct = self.blank = 0
        self.delta=[]
        self.kind=Counter()
        self.actual=Counter()
        self.drawn_kind=Counter()
        self.confusion=Counter()
    def feed(self,roi,truth,pred):
        l,t,r,b=roi
        pred=[p for p in pred if l<=(p[0]+p[2])*.5<r and t<=(p[1]+p[3])*.5<b]
        self.true+=len(truth)
        self.drawn+=len(pred)
        self.actual.update(CLASSES[a[4]] for a in truth)
        self.drawn_kind.update(CLASSES[p[4]] for p in pred)
        self.blank+=int(not truth and bool(pred))
        candidates=sorted([(iou(a,p),i,j) for i,a in enumerate(truth)
                            for j,p in enumerate(pred)],reverse=True)
        used=set()
        found=set()
        for score,i,j in candidates:
            if score<.5:
                break
            if i in used or j in found:
                continue
            used.add(i)
            found.add(j)
            a,p=truth[i],pred[j]
            self.delta.append(math.hypot(a[0]+a[2]-p[0]-p[2],a[1]+a[3]-p[1]-p[3])/(2*SCALE))
            self.hit+=1
            self.distinct+=int(a[4]==p[4])
            self.kind[CLASSES[a[4]]]+=1
            self.confusion[CLASSES[a[4]],CLASSES[p[4]]]+=1
    def report(self, detail=False):
        result=dict(total=self.true, detected=self.drawn, hits=self.hit,
                    precision=round(self.hit/max(1,self.drawn),3),recall=round(self.hit/max(1,self.true),3),
                    f1=round(2*self.hit/max(1,self.true+self.drawn),3),
                    median_cm=round(100*float(np.median(self.delta)),1) if self.delta else None,
                    blind_errors=self.blank,type_matches=self.distinct,matched_by_kind=self.kind)
        if detail:
            # One geometric assignment for all classes, so a misplaced
            # door cannot earn a second match as a neighbouring window.
            classes={}
            for k in CLASSES:
                n=self.actual[k]
                p=self.drawn_kind[k]
                tp=self.confusion[k,k]
                classes[k]=dict(total=n, drawn=p, localized=self.kind[k],
                                predicted_as={kind:self.confusion[k,kind] for kind in CLASSES},
                                precision=round(tp/max(1,p),3),recall=round(tp/max(1,n),3),
                                f1=round(2*tp/max(1,p+n),3))
            result['classes']=classes
        return result


def as_box(row):
    x,y,w,h,score,*tags=map(float,row)
    return (x-w/2,y-h/2,x+w/2,y+h/2,int(np.argmax(tags)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--weights',type=Path)
    parser.add_argument('--mirror',action='store_true')
    parser.add_argument('--compiled',type=Path,help='Output of scripts/check-apertures.mjs')
    split=parser.add_mutually_exclusive_group()
    split.add_argument('--mesh',action='store_true',help='Use the independent 2023 photomesh sample')
    split.add_argument('--ground',action='store_true',help='Street-level crops from both years and typed scores')
    parser.add_argument('--holdout',action='store_true',help='Use the final, unseen streets. Add --mesh for 2023.')
    args=parser.parse_args()
    if args.holdout and args.ground:
        parser.error('Choose the final check or the separate ground-floor benchmark')
    clinical=Compare()
    views={}
    records={}
    if args.holdout:
        labels=list(hand([HOLDOUT[2023]],cache=MESH) if args.mesh else hand([HOLDOUT[2018]]))
    elif args.ground:
        labels=list(hand([GROUND_2018]))
        labels.extend(hand([GROUND_2023],cache=MESH))
        labels.sort(key=lambda row:row[0])
    else:
        labels=list(hand([MESH_TEST],cache=MESH) if args.mesh else hand([TEST]))
    tiles={x[0] for x in labels}
    if args.holdout:
        if not (labels and tiles<=RESERVED):
            raise ValueError('Missing final street validation split')
    elif args.ground:
        if not (labels and tiles<=EXCLUDED):
            raise ValueError('Unexpected street-level validation split')
    elif args.mesh:
        if not (len(tiles)>15 and tiles<=EXCLUDED_MESH):
            raise ValueError('Unexpected photomesh validation split')
    elif tiles!=EXCLUDED_2018:
        raise ValueError('Unexpected validation split')
    for tile in sorted(tiles):
        with (WORK/'survey'/f'{tile}.pkl').open('rb') as f:
            from facade_images import walls
            current = {k:w for k,_,w in walls(pickle.load(f))}
        path=ROOT/'.geo/facade-profiles'/f'{tile}.pkl'
        profiles=pickle.loads(path.read_bytes()) if path.exists() else {}
        for k,w in current.items():
            records[tile,k]=(w,profiles.get(k))
    result={}
    if args.weights:
        from facade_vision import Vision, detect
        import cv2
        vision=Vision(args.weights,'auto',args.mirror)
        views=detect({index:(cv2.imencode('.png',cv2.cvtColor(pic,cv2.COLOR_BGR2BGRA))[1].tobytes(),)
                      for index,(_,_,pic,_,_) in enumerate(labels)},vision,16)
        for threshold in (.25,.32,.4,.48,.55):
            compare=Compare()
            for index,(_,_,pic,roi,boxes) in enumerate(labels):
                compare.feed(roi,boxes,[as_box(row) for row in views.get(index,[]) if row[4]>=threshold])
            result[str(threshold)]=compare.report(detail=args.ground)
    if args.compiled:
        cards=json.loads(args.compiled.read_bytes())
        assert len(cards)==len(labels)
        for mode in ('before','after'):
            ev=Compare()
            for sample,card in zip(labels,cards):
                tile,key,pic,roi,boxes=sample
                assert [tile,*key]==card['id']
                ev.feed(roi,boxes,card[mode])
            result[mode]=ev.report(detail=args.ground)
    for tile,key,pic,roi,boxes in labels:
        clinical.feed(roi,boxes,grid(*records[tile,key]))
    print('Previous survey grid, without ground floors or geometry checks',clinical.report())
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    main()
