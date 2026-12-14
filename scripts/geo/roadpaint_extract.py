"""Resume a native street-marking pass on complete rows of the local survey."""
import argparse
import json
import math
import time
from roadpaint_masks import Masks
from roadpaint_scan import ROOT, cv, np, WIDTH
from roadpaint_glyphs import Detector


def extract(g, first):
    end = first+2
    if not all(g.own(r).exists() for r in range(first-1, end+2)):
        return
    path = ROOT/f"glyphs-{g.scale}-{first}.json"
    if path.exists():
        return
    detector = Detector(g.scale)
    arrows,boxes = [], []
    for x,y,raster in g.pieces(first, end):
        a,b = detector.detect(raster,x,y,120)
        arrows.extend(a)
        boxes.extend(b)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps([arrows,boxes]))
    temp.replace(path)
    return len(arrows),len(boxes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overview",action="store_true")
    parser.add_argument("--rows",type=int)
    args = parser.parse_args()
    cv.setNumThreads(1)
    g=Masks(args.overview)
    rows=sorted(int(p.stem) for p in g.folder.glob("*.mask"))
    middle = g.project(0.,0.)[1]//512
    todo = sorted((r for r in rows if r%3==0), key=lambda r:abs(r-middle))
    start=time.monotonic()
    n=a=b=0
    for r in todo:
        result=extract(g,r)
        if result is None:continue
        n+=3
        a+=result[0]
        b+=result[1]
        print(n,r,a,b,round(time.monotonic()-start,1),flush=True)
        if args.rows and n>=args.rows:break


if __name__=="__main__":
    main()
