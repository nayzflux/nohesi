"""Diagnostic planimétrique des objets vecteurs autour de la Guillotière."""
from maillage import *
from argparse import ArgumentParser
import cv2


def show(bbox,scale=3.0):
    x0,y0,x1,y1=bbox
    a,b,c,d=x0+O[0],y0+O[1],x1+O[0],y1+O[1]
    roi=sh.box(a-10.,b-10.,c+10.,d+10.)
    image=np.full((int((d-b)*scale),int((c-a)*scale),3),(42,39,35),np.uint8)
    def screen(points):
        return np.rint((points[:,:2]-[a,d])*[scale,-scale]).astype('int32')
    def paint(g,color,line=False,w=1):
        for part in sh.get_parts(g):
            if not roi.intersects(part):
                continue
            if line:
                cv2.polylines(image,[screen(sh.get_coordinates(part))],False,color,w,cv2.LINE_AA)
            elif part.geom_type=='Polygon':
                cv2.fillPoly(image,[screen(sh.get_coordinates(ring)) for ring in [part.exterior,*part.interiors]],color)
    def local(layer):
        p=ROOT/'Donnees'/'voirie'/(layer+'.geojson')
        return sh.get_parts(sh.from_geojson(p.read_bytes()))
    for g in local('fpcilot'):
        paint(g,(61,56,53))
    for g in local('fpcplandeau'):
        paint(g,(77,48,32))
    for row in json.loads((CACHE/'etude.json').read_bytes())['roads']:
        line=sh.LineString(np.asarray(row['points'])[:,:2])
        if roi.intersects(line):
            paint(sh.buffer(line,row['width']/2),(95,93,91))
    for g in local('limitevoiriepcrs'):
        for p in sh.get_parts(g):
            if p.length<5000:
                paint(p,(133,191,66),True)
    for g in local('fpcbordchaussee'):
        paint(g,(63,128,244),True)
    for g in local('fpcilotdirection'):
        paint(g,(63,120,255),True,2)
    for g in local('pvochausseetrottoir'):
        paint(g,(182,91,201),True)
    cv2.imwrite(str(CACHE/'diagnostic-releve.png'),image)


if __name__=='__main__':
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('--box',nargs=4,type=int,default=[120,-230,520,170])
    ap.add_argument('--scale',type=float,default=3.)
    args=ap.parse_args()
    show(args.box,args.scale)

