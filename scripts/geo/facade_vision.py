"""Offline native-scale detector, trained only with the Lyon survey.

Rectified walls have a physical scale: a half-resolution cell spans 16.7 cm.
Do not squeeze narrow and wide fronts to the same square. Return proposals
in the original frame for surface, occlusion and architectural checks.
"""
from pathlib import Path
import pickle
import sys
import time
import argparse
from hashlib import sha256
from collections import defaultdict

from facade_labels import VISION, OUTPUT, LABELS
from facade_frames import CORRECTED, images
from facade_images import CACHE, MESH, WORK, read_png, write_cache
import cv2
import numpy as np

# PyTorch is only a build tool, installed separately on the data volume.
sys.path[:0] = [str(VISION/'lib'), str(VISION/'deps')]
import torch
from torch import nn
from torch.nn.functional import interpolate, max_pool2d
from safetensors.torch import load_file


def layer(n, m, stride=1):
    return nn.Sequential(nn.Conv2d(n,m,3,padding=1,stride=stride,bias=False),
                         nn.BatchNorm2d(m),nn.SiLU())


class Block(nn.Module):
    def __init__(self,n):
        super().__init__()
        self.body=nn.Sequential(layer(n,n),nn.Conv2d(n,n,3,padding=1,bias=False),nn.BatchNorm2d(n))

    def forward(self,x):
        return torch.nn.functional.silu(x+self.body(x))


class Detector(nn.Module):
    """Fuse the street rhythm (1/8 scale) and individual openings (1/2)."""
    def __init__(self):
        super().__init__()
        self.fine = nn.Sequential(layer(3,24,2),layer(24,32),Block(32))
        self.middle = nn.Sequential(layer(32,48,2),Block(48))
        self.coarse = nn.Sequential(layer(48,80,2),Block(80),Block(80))
        self.merge = nn.Sequential(layer(80+48,48),Block(48))
        self.head = nn.Sequential(layer(48+32,32),Block(32),nn.Conv2d(32,9,1))
        with torch.no_grad():
            self.head[-1].bias[:1].fill_(-3.9)

    def forward(self,pixels):
        # OpenCV BGR, all three channels also carry luminance.
        x = self.fine((pixels.permute(0,3,1,2).float()-128)/64)
        y = self.middle(x)
        z = self.coarse(y)
        band = self.merge(torch.cat((interpolate(z,scale_factor=2.),y),dim=1))
        return self.head(torch.cat((interpolate(band,scale_factor=2.),x),dim=1))


def unpack(scores,out):
    centre = torch.sigmoid(scores[:,0:1])
    maxima = (centre >= max_pool2d(centre,5,1,2)) & (centre>.115)
    n,_,y,x = maxima.nonzero(as_tuple=True)
    pixels = scores.permute(0,2,3,1)[n,y,x]
    xy = (torch.stack((x,y),dim=1) + .5 + pixels[:,1:3])*2
    wh = torch.exp(pixels[:,3:5].clamp(-1.65,2.4))*pixels.new_tensor([15,23])
    tag = pixels[:,5:8].softmax(dim=1)
    item = torch.cat((n.float()[:,None],xy,wh,centre[n,0,y,x,None],tag),dim=1)
    values = item.cpu().numpy()
    for i, (key,_,w,h) in enumerate(out):
        part = values[values[:,0]==i,1:]
        yield key, part[(part[:,0]<w)&(part[:,1]<h)].astype(np.float16)


class Vision:
    def __init__(self,path,device,mirror=False):
        self.mirror=mirror
        torch.set_num_threads(2)
        self.device = device if device!='auto' else ('cuda' if torch.cuda.is_available() else 'cpu')
        self.model = Detector()
        self.model.load_state_dict(load_file(str(path)))
        self.model.to(self.device, memory_format=torch.channels_last).eval()

    @torch.inference_mode()
    def __call__(self,items,size):
        pixels = np.full((len(items),*size,3),128,np.uint8)
        for i, (_,image,w,h) in enumerate(items):
            pixels[i,:h,:w] = image
        data = torch.from_numpy(pixels).to(self.device)
        with torch.autocast('cuda', enabled=self.device=='cuda'):
            scores = self.model(data)
            if self.mirror:
                # The input bucket is padded to the encoder stride. Match
                # heatmap cells in reflected pairs, negate just the signed
                # horizontal offset of the regressed centre.
                dual = self.model(data.flip((2,))).flip((3,))
                dual[:,1].neg_()
                scores = (scores+dual)*.5
        return dict(unpack(scores.float(),items))


def detect(views,vision,batch):
    waiting = defaultdict(list)
    output = {}
    for key, entry in views.items():
        image, mask = read_png(entry)
        h,w = mask.shape
        if w < 24 or h < 30 or cv2.countNonZero(mask) < 910:
            continue
        if cv2.meanStdDev(cv2.cvtColor(image,cv2.COLOR_BGR2GRAY),mask=mask)[1][0,0]<4:
            continue
        image[mask<128] = 128
        # Bucket by shape to minimise zero padding on the GPU. Native size
        # also preserves the aspect ratios of storefronts and glazed towers.
        size = ((h+95)//96*96, (w+95)//96*96)
        items = waiting[size]
        items.append((key,image,w,h))
        if len(items)>=batch or len(items)*size[0]*size[1] >= 800000:
            output.update(vision(items,size))
            items.clear()
    for size,items in waiting.items():
        if items:
            output.update(vision(items,size))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mirror',action='store_true',help='Average both horizontal views')
    parser.add_argument('--ready',action='store_true',help='Only completed realignment tiles')
    parser.add_argument('--mesh', action='store_true')
    parser.add_argument('--regional',action='store_true',help='Only supplementary municipal frames')
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--weights',type=Path,default=LABELS/'lyon.safetensors')
    parser.add_argument('--tiles',nargs='+',type=int)
    parser.add_argument('--batch',type=int,default=24)
    parser.add_argument('--device',choices=('auto','cpu','cuda'),default='auto')
    args=parser.parse_args()
    cv2.setNumThreads(1)
    origin = MESH if args.mesh else CACHE
    if args.regional:
        origin=WORK.parent/'municipal'/('mesh' if args.mesh else 'rectified')
    dest = OUTPUT/(('proposals-23' if args.mesh else 'proposals-18')+('-regional' if args.regional else ''))
    dest.mkdir(exist_ok=True,parents=True)
    paths = sorted(origin.glob('*.pkl'),key=lambda p:(abs(int(p.stem)),p.name))
    if args.tiles:
        paths = [origin/f'{key}.pkl' for key in args.tiles]
    if not paths:
        raise SystemExit('Missing rectified images')
    stamp=sha256(args.weights.read_bytes()).digest()[:12]
    if args.mirror:
        stamp+=b'm'
    vision = Vision(args.weights,args.device,args.mirror)
    print(f'{vision.device=} {args.batch=} {stamp.hex()}',flush=True)
    start, count, size = time.monotonic(), 0, 0
    for i,path in enumerate(paths,1):
        if args.ready and not args.regional and not args.mesh and not (CORRECTED/path.name).exists():
            continue
        output=dest/path.name
        mtime=path.stat().st_mtime
        if not args.regional and not args.mesh and (CORRECTED/path.name).exists():
            mtime=max(mtime,(CORRECTED/path.name).stat().st_mtime)
        if args.resume and output.is_file() and output.stat().st_mtime >= mtime:
            if pickle.loads(output.read_bytes())[0]==stamp:
                continue
        views=pickle.loads(path.read_bytes()) if args.mesh or args.regional else images(path)[0]
        data=detect(views,vision,args.batch)
        write_cache(output,(stamp,data))
        count+=len(data)
        size+=output.stat().st_size
        if i in (1,3,10) or not i%25 or i==len(paths):
            print(f'{i}/{len(paths)} tiles, {count} observations, {size/1e6:.1f} MB, '
                  f'{time.monotonic()-start:.1f} s',flush=True)


if __name__ == '__main__':
    main()
