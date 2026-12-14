"""Audit exported symbols against native contrast masks without any network."""
import json
import random

from roadpaint_masks import Masks
from roadpaint_scan import np, cv, ROOT


def review():
    grid = Masks()
    report = json.loads((ROOT / "accepted.json").read_text())
    marks = report["accepted"]
    rng = random.Random(420)
    yields = [i for i, a in enumerate(marks) if not a["kind"]]
    arrows = [i for i, a in enumerate(marks) if a["kind"]]
    selected = rng.sample(yields, 19) if len(yields) > 19 else yields
    selected += rng.sample(arrows, min(len(arrows), 48-len(selected)))
    side = 158
    sheet = np.zeros((side*6, side*8, 3), "u1")
    coverage = {"arrow": [], "yield": []}
    for i, mark in sorted(enumerate(marks), key=lambda pair: pair[1]["key"]):
        u, v = grid.project(mark["x"], mark["z"])
        polygons = [np.array([grid.project(*pt) for pt in p]) for p in mark["polys"]]
        radius = max(side//2, int(np.ceil(np.max(np.abs(np.vstack(polygons)-[u,v]))))+2)
        x, y = int(u)-radius, int(v)-radius
        mask = grid.crop(x, y, 2*radius, 2*radius)
        paint = np.zeros_like(mask)
        for points in polygons:
            poly = np.rint(points-[x+.5, y+.5]).astype("i")
            cv.fillConvexPoly(paint, poly, 1)
        coverage["arrow" if mark["kind"] else "yield"].append(
            round(np.count_nonzero(mask * paint) / max(1, cv.countNonZero(paint)), 3))
        if i not in selected:
            continue
        chip = cv.cvtColor(mask*106, cv.COLOR_GRAY2BGR)
        for points in polygons:
            poly = np.rint(points-[x+.5, y+.5]).astype("i")
            cv.polylines(chip, [poly], True, (56,255,170), 1)
        r, c = divmod(selected.index(i), 8)
        sheet[r*side:(r+1)*side, c*side:(c+1)*side] = cv.resize(chip, (side,side))
    for name, scores in coverage.items():
        if scores:
            print(name, len(scores), "paint backed by visible pixels (min, p10, median)",
                  np.percentile(scores, [0,10,50]))
    path = ROOT/"review.png"
    if not cv.imwrite(str(path), sheet):
        raise IOError(path)
    print(path)


if __name__ == "__main__":
    review()
