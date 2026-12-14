"""Learn positions, extents and function of visible openings at 12 pixels/m.

Training is optional. Releases use the accompanying small safetensors model.
The evaluation tiles are never used as examples, even for the bootstrap.
"""
import argparse
import random
import math
import pickle
import time
from pathlib import Path
from queue import Queue
from threading import Thread

from facade_images import MESH
from facade_labels import hand, EXCLUDED, LABELS, VISION
from facade_vision import Detector
import cv2
import numpy as np
import torch
from torch.nn import functional as F
from safetensors.torch import save_file, load_file

SIDE = 160


def crop(source,rng,noise):
    _,_,pic,(l,t,r,b),boxes = source
    # Slight changes in illumination, sensor width and relief displacement.
    sx=rng.uniform(.78,1.22)
    sy=sx*rng.uniform(.9,1.1)
    if rng.random()<.5:
        sx=-sx
    if boxes and rng.random()<.8:
        entrances=[p for p in boxes if p[-1]]
        x,y,u,v,_=rng.choice(entrances if entrances and rng.random()<.54 else boxes)
        cx,cy=(x+u)*.5,(y+v)*.5
    else:
        cx,cy=rng.uniform(l,r),rng.uniform(t,b)
    tx=SIDE*rng.uniform(.22,.78)-cx*sx
    ty=SIDE*rng.uniform(.22,.78)-cy*sy
    matrix=np.array([[sx,0,tx],[0,sy,ty]],np.float32)
    image=cv2.warpAffine(pic,matrix,(SIDE,SIDE),borderValue=(128,128,128))
    if rng.random()<.25:
        image=cv2.GaussianBlur(image,(5,5),rng.uniform(.4,1.25))
    gain=rng.uniform(.69,1.3)
    lift=rng.uniform(-22,22)
    image=cv2.addWeighted(image,gain,noise,rng.random()*.8,lift)
    # Oblique aerial views often cross a neighbour's cast shadow.
    if rng.random()<.22:
        mask=np.zeros(image.shape[:2],np.uint8)
        points=np.array([[0,0],[SIDE,0],[SIDE,rng.randrange(SIDE)],[0,rng.randrange(SIDE)]])
        cv2.fillConvexPoly(mask,points,255)
        cv2.copyTo(cv2.convertScaleAbs(image,alpha=rng.uniform(.51,.83),beta=6.),mask,image)
    n=SIDE//2
    label=np.zeros((n,n,9),np.float32)
    x1,x2=sorted([round((l*sx+tx)/2),round((r*sx+tx)/2)])
    y1,y2=round((t*sy+ty)/2),round((b*sy+ty)/2)
    label[max(0,y1):min(n,max(0,y2)),max(0,x1):min(n,max(0,x2)),8]=1
    for x,y,u,v,k in boxes:
        mx=((x+u)*sx*.5+tx)*.5
        my=((y+v)*sy*.5+ty)*.5
        w,h=(u-x)*abs(sx),(v-y)*sy
        if w<3 or h<4:
            continue
        i,j=math.floor(mx),math.floor(my)
        label[max(0,round(my-h*.23)):max(0,round(my+h*.23)),
              max(0,round(mx-w*.23)):max(0,round(mx+w*.23)),6]=1
        if min(i,j)<1 or max(i,j)>=n-1:
            continue
        label[j,i,:6]=(1,mx-i-.5,my-j-.5,math.log(w/15),math.log(h/23),k)
        label[j,i,8]=1
    label[:,:,7]=cv2.GaussianBlur(label[:,:,0],(9,9),1.25)*9.8
    return image,label


def batches(weak,strong,count,steps,seed,entrances=False):
    rng=random.Random(seed)
    gen=np.random.default_rng(seed)
    noise=gen.integers(0,14,size=(48,SIDE,SIDE,3),dtype=np.uint8)
    for step in range(steps):
        images,labels=[],[]
        for _ in range(count):
            frac=.17+.47*min(1,step/(steps*.75))
            if entrances:
                frac=max(frac,.5)
            pool=strong if strong and (not weak or rng.random()<frac) else weak
            a,b=crop(rng.choice(pool),rng,noise[rng.randrange(len(noise))])
            images.append(a)
            labels.append(b)
        yield torch.from_numpy(np.stack(images)),torch.from_numpy(np.stack(labels))


def loss(pred,label):
    p=pred.float().permute(0,2,3,1)
    valid=label[:,:,:,8]
    near=label[:,:,:,7]
    positive=label[:,:,:,0]
    flat=p[:,:,:,0]
    prob=torch.sigmoid(flat)
    mask=positive
    denom=mask.sum().clamp(min=8)
    centres=F.softplus(-flat)*(1-prob)**2*positive + F.softplus(flat)*prob**2*(1-positive)*(1-near)**4
    centres=(centres*valid).sum()/denom
    xy=F.smooth_l1_loss(p[:,:,:,1:3],label[:,:,:,1:3],reduction='none',beta=.15)
    wh=F.smooth_l1_loss(p[:,:,:,3:5],label[:,:,:,3:5],reduction='none',beta=.12)
    category=F.cross_entropy(pred[:,5:8].float(),label[:,:,:,5].long(),reduction='none')
    category=category*torch.where(label[:,:,:,5]>0,3.,1.)
    size=((xy.sum(3)*.65+wh.sum(3)*2.4+category*.42)*mask).sum()/denom
    seg=F.binary_cross_entropy_with_logits(p[:,:,:,8],label[:,:,:,6],reduction='none')
    aux=(seg*valid).sum()/valid.sum().clamp(min=8)
    return centres+size+aux*.8


def load(only_2018=False,entrances=False):
    weak,strong=[],[]
    path=VISION/'bootstrap.pkl'
    if path.exists():
        for tile,key,png,roi,boxes in pickle.loads(path.read_bytes()):
            assert int(tile) not in EXCLUDED
            weak.append((tile,key,cv2.imdecode(np.frombuffer(png,np.uint8),1),roi,boxes))
    strong.extend(hand([LABELS/'lyon.json']))
    if not only_2018:
        strong.extend(hand([LABELS/'lyon-2023.json'],cache=MESH))
    if entrances:
        strong.extend(hand([LABELS/'entrances-2018.json']))
        if not only_2018:
            strong.extend(hand([LABELS/'entrances-2023.json'],cache=MESH))
    if any(tile in EXCLUDED for tile,*_ in strong):
        raise ValueError('A held-out survey tile appears in the training annotations')
    assert weak or strong
    print(len(weak),'weak,',len(strong),'hand-labelled observations',flush=True)
    return weak,strong


def prefetch(iterable):
    q=Queue(3)
    def feed():
        try:
            for pair in iterable:
                q.put(pair)
        except Exception as error:
            q.put(error)
    Thread(target=feed,daemon=True).start()
    while True:
        item=q.get()
        if isinstance(item,Exception):
            raise item
        yield item


def average(older,newer,out):
    """Stochastic weight averaging across the two labelled fine-tunings.

    They descend from one initial network. Do not mix unrelated models.
    Includes the moving statistics of batch normalization. Counters stay
    at the last checkpoint. The resulting detector has no extra layers.
    """
    a=load_file(str(older))
    b=load_file(str(newer))
    model=Detector()
    for weights in (a,b):
        model.load_state_dict(weights)
    merged={k:torch.lerp(a[k],value,.5) if value.is_floating_point() else value for k,value in b.items()}
    save_file(merged,str(out))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--steps',type=int,default=4800)
    parser.add_argument('--batch',type=int,default=16)
    parser.add_argument('--seed',type=int,default=2023)
    parser.add_argument('--lr',type=float,default=.0025)
    parser.add_argument('--only-2018',action='store_true',help='First stage, historical orthofacades only')
    parser.add_argument('--entrances',action='store_true',help='Third stage, increase coverage of shop windows and portals')
    parser.add_argument('--init',type=Path)
    parser.add_argument('--average',nargs=2,type=Path,metavar=('SURVEY','ENTRANCES'))
    parser.add_argument('--output',type=Path,default=VISION/'detector.safetensors')
    args=parser.parse_args()
    if args.average:
        if args.output in args.average:
            parser.error('Write the average to a separate file')
        return average(*args.average,args.output)
    cv2.setNumThreads(1)
    torch.manual_seed(args.seed)
    torch.set_num_threads(2)
    data=prefetch(batches(*load(args.only_2018,args.entrances),args.batch,args.steps,args.seed,args.entrances))
    dev='cuda' if torch.cuda.is_available() else 'cpu'
    net=Detector()
    if args.init:
        net.load_state_dict(load_file(str(args.init)))
    net.to(dev,memory_format=torch.channels_last).train()
    opt=torch.optim.AdamW(net.parameters(),lr=args.lr,weight_decay=.008)
    scaler=torch.amp.GradScaler('cuda',enabled=dev=='cuda')
    start=time.monotonic()
    metric=0
    for i in range(args.steps):
        a,b=next(data)
        a,b=a.to(dev),b.to(dev)
        opt.zero_grad(set_to_none=True)
        progress=i/args.steps
        rate=min((i+1)/100, .06+.47*(1+math.cos(math.pi*progress)))
        opt.param_groups[0]['lr']=args.lr*rate
        with torch.autocast('cuda',enabled=dev=='cuda'):
            pred=net(a)
        value=loss(pred,b)
        scaler.scale(value).backward()
        scaler.unscale_(opt)
        torch.nn.utils.clip_grad_norm_(net.parameters(),5.)
        scaler.step(opt)
        scaler.update()
        metric+=value.detach()
        if not (i+1)%100 or i+1==args.steps:
            print(f'{i+1}/{args.steps} steps, loss {metric.item() / (i%100+1):.4f}, '
                  f'{time.monotonic()-start:.1f} s',flush=True)
            metric=0
        if not (i+1)%500 or i+1==args.steps:
            if not torch.isfinite(value):
                raise ValueError('Non-finite training loss')
            tmp=args.output.with_suffix('.partial')
            save_file({k:v.cpu().contiguous() for k,v in net.state_dict().items()},str(tmp))
            tmp.replace(args.output)


if __name__=='__main__':
    main()
