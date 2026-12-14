"""Identify direction arrows and 50 cm transverse paint in the street mask.

Object coordinates are still native image pixels, including the half-pixel
shift to the centre of each sample. Association with a particular Lyon deck
and mutual exclusions are performed separately by roadpaint-pack.mjs.
"""
import math
from roadpaint_scan import cv, np

# Origin is the centre of the base. X to the right of the arrow, Y forward.
# The same polygons are used for matching and for the planar game decal.
def polygons(kind):
    straight = bool(kind & 1)
    tip = 2 if straight else 2.25
    out = [[(-.075,0),(.075,0),(.075,tip),(-.075,tip)]]
    if straight:
        out.append([(-.35,2),(.35,2),(0,4)])
    bend = .85 if straight else 2.25
    for bit, side in ((2, -1), (4, 1)):
        if not kind & bit:
            continue
        out.append([(side*x,bend+y) for x,y in (
            (-.075,0),(.50,.89),(.50,.56),(.075,-.18))])
        out.append([(side*x,bend+y) for x,y in (
            (.49,-.25),(.78,.75),(.49,1.75))])
    return out


def moments(binary):
    m = cv.moments(binary, binaryImage=True)
    t = math.atan2(2*m['mu11'], m['mu20']-m['mu02'])/2
    return m['m10']/m['m00'], m['m01']/m['m00'], t


class Prototype:
    def __init__(self, kind, scale):
        self.kind = kind
        self.scale = scale
        w, h = 3*scale, 5*scale
        data = np.zeros((h*4,w*4), "u1")
        self.base = (w/2-.5,h-.5*scale-.5)
        for corners in polygons(kind):
            pts = [(round(4*(w/2+x*scale)),round(4*(h-(.5+y)*scale))) for x,y in corners]
            cv.fillConvexPoly(data, np.array(pts,"i"), 255)
        self.model = cv.resize(data,(w,h),interpolation=cv.INTER_AREA)
        self.hard = np.uint8(self.model>88)
        self.blur = cv.blur(self.model, (3,3)).astype("f")/255
        self.size = int(cv.countNonZero(self.hard))
        self.x, self.y, self.alpha = moments(self.hard)
        self.shape = self.model.shape

    def compare(self, sample, angle, ratio):
        """Map the candidate back to a model using its first two moments.

        Allow sub-decimetre translation to compensate for a worn arrow tip.
        Use normalized soft overlap, penalizing missing AND extraneous paint.
        """
        cx, cy = sample[:2]
        mat = cv.getRotationMatrix2D((cx, cy), math.degrees(angle), 1/ratio)
        pad = 3
        mat[0,2] += self.x-cx+pad
        mat[1,2] += self.y-cy+pad
        h,w = self.shape
        warped = cv.warpAffine(sample[2], mat, (w+2*pad,h+2*pad), flags=cv.INTER_LINEAR)
        warped = cv.blur(warped, (3,3)).astype("f")/255
        # The denominator includes all candidate ink, including excess
        # pixels outside the stencil. Sentinel holes therefore hurt the fit.
        similarity = cv.matchTemplate(warped,self.blur,cv.TM_CCORR_NORMED)
        _,score,_,(x,y) = cv.minMaxLoc(similarity)
        size = sample[3]/(ratio*ratio)
        score *= min(1., (self.size*1.35/size)**.5, (size*1.35/self.size)**.5)
        score *= 1-.45*abs(1-ratio)
        inv = cv.invertAffineTransform(mat)
        bottom = inv @ [self.base[0]+x,self.base[1]+y,1.]
        return score, bottom


class Detector:
    def __init__(self, scale):
        self.s = scale
        self.models = [Prototype(k,scale) for k in (1,2,4,3,5,6,7)]

    def match(self, component):
        s = self.s
        y,x = np.nonzero(component)
        _,(w,h),_ = cv.minAreaRect(np.column_stack((x,y)).astype("f"))
        if w>h:
            w,h = h,w
        if not (3.2*s<=h<=4.64*s and .34*s<=w<=2.15*s):
            return
        cx,cy,angle = moments(component)
        fraction = (w+1)/s
        ratio = np.clip((h+1)/(4*s), .89, 1.09)
        sample = (cx, cy, component*255, len(x))
        choices = []
        for proto in self.models:
            if proto.kind == 1 and fraction>1.17:
                continue
            if proto.kind in (6,7) and fraction<1.09:
                continue
            if not .48 < len(x)/(proto.size*ratio*ratio) < 1.93:
                continue
            for turn in (0, math.pi):
                theta = angle-proto.alpha+turn
                score, base = proto.compare(sample, theta, ratio)
                if score > .62:
                    choices.append((score, proto.kind, theta, ratio, base))
        if not choices:
            return
        choices.sort(reverse=True,key=lambda p:p[0])
        score,kind,theta,ratio,base = choices[0]
        if score < .73 or (len(choices)>1 and choices[1][0]>score-.038):
            return
        return float(base[0]), float(base[1]), theta, kind, ratio, score

    def detect(self, raster, x0, y0, halo):
        s = self.s
        square = s*s
        # Closing restores very short interruptions in a stripe. It does
        # not bridge the much larger gaps between a T'2 sequence of blocks.
        ink = cv.morphologyEx(raster, cv.MORPH_CLOSE, np.ones((3,3),"u1"))
        n,labels,stats,centers = cv.connectedComponentsWithStats(ink)
        x,y,w,h,area = stats.T
        X,Y = centers.T
        valid = (X>=halo)&(Y>=halo)&(X<raster.shape[1]-halo)&(Y<raster.shape[0]-halo)
        valid[0] = False
        arrows,boxes = [], []
        # The diagonal extents permit both cardinal and oblique directions.
        length = np.hypot(w,h)
        shafts = valid & (length>=3.38*s) & (length<=5.7*s)
        shafts &= (area>.43*square)&(area<2.8*square)
        for i in np.flatnonzero(shafts):
            u,v = int(x[i]),int(y[i])
            p = np.uint8(labels[v:v+h[i], u:u+w[i]] == i)
            result = self.match(p)
            if result is None: continue
            bx,by,theta,kind,ratio,score = result
            strong = np.sum((raster[v:v+h[i], u:u+w[i]]==2)*p)/area[i]
            if strong<.38: continue
            # Pixel-centre index to native grid coordinates.
            arrows.append((u+x0+bx+.5,v+y0+by+.5,theta,kind,ratio,score,strong))
        cubes = valid & (w>=.36*s)&(w<=.89*s)&(h>=.36*s)&(h<=.89*s)
        cubes &= (area>.142*square)&(area<.419*square)
        cubes &= (area>.35*w*h)
        for i in np.flatnonzero(cubes):
            u,v = int(x[i]),int(y[i])
            p = labels[v:v+h[i], u:u+w[i]] == i
            j,k = np.nonzero(p)
            (cx,cy),(a,b),alpha = cv.minAreaRect(np.column_stack((k,j)).astype("f"))
            a,b = (a+1)/s, (b+1)/s
            if (min(a,b)<.34 or max(a,b)>.705 or max(a,b)>1.42*min(a,b)
                    or area[i]<.61*a*b*square):
                continue
            strong = np.sum((raster[v:v+h[i], u:u+w[i]]==2)*p)/area[i]
            if strong<.41: continue
            boxes.append((u+x0+cx+.5,v+y0+cy+.5,math.radians(alpha),a,b,strong))
        return arrows,boxes
