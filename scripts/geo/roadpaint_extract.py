"""Resume a native street-marking pass on complete rows of the local survey."""
import argparse
import json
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


def ready_groups(grid, rows, middle, follow, idle=300):
    """Wait for complete 3-row groups and both guards, never half a mask."""
    pending = {r for r in rows if r%3 == 0 and
               all(j in rows for j in range(r-1, r+4)) and
               not (ROOT/f"glyphs-{grid.scale}-{r}.json").exists()}
    start = time.monotonic()
    while pending:
        ready = [r for r in pending if all(grid.own(j).is_file() for j in range(r-1, r+4))]
        if ready:
            for r in sorted(ready, key=lambda x:(abs(x-middle), x)):
                pending.remove(r)
                yield r
            start = time.monotonic()
        elif not follow:
            return
        elif time.monotonic()-start > idle:
            raise TimeoutError(f"Missing masks for {len(pending)} groups. Check the scanner and resume.")
        else:
            time.sleep(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overview",action="store_true")
    parser.add_argument("--rows",type=int)
    parser.add_argument("--follow",action="store_true",
                        help="Consume complete rows as the scanner publishes them")
    args = parser.parse_args()
    cv.setNumThreads(1)
    g=Masks(args.overview)
    rows=set(g.jobs()) if args.follow else {int(p.stem) for p in g.folder.glob("*.mask")}
    middle = g.project(0.,0.)[1]//512
    todo = ready_groups(g,rows,middle,args.follow)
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
