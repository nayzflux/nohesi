"""Fit sign locations to multiple independent 360° sight lines.

No inferred traffic rules here. The next stage matches observations with
road approaches, OSM directions and measured poles from the PCRS.
"""
import math
import json
from collections import Counter,defaultdict
from statistics import median
from signposts_panoramax import WORK,read


class Ray:
    def __init__(self,row):
        code,self.year,self.x,self.z,az,a,b,el,certainty,det,accuracy=row
        self.tag=code
        self.dx=math.sin(math.radians(az))
        self.dz=-math.cos(math.radians(az))
        self.size=math.radians(b)/math.cos(math.radians(el))**2
        self.ratio=a*math.cos(math.radians(el))/b
        self.score=certainty
        self.usable=(abs(el)<28 and .28<self.ratio<1.43 and accuracy<=6 and
                     .009<self.size<.52 and certainty>=.90 and det>=.30)
        if code=='signal':
            self.usable=.14<self.ratio<.92 and .012<self.size<.6 and accuracy<=6
        self.high=1.5 if code=='signal' else 1.18
        self.low=.48 if code=='signal' else .34

    def error(self,x,z):
        dx,dz=x-self.x,z-self.z
        dist=self.dx*dx+self.dz*dz
        if not (1.7<dist<38 and self.low<self.size*dist<self.high):
            return None
        return abs(dx*self.dz-dz*self.dx),dist*self.size


def cross(a,b):
    dx,dz=b.x-a.x,b.z-a.z
    det=a.dx*b.dz-a.dz*b.dx
    if abs(det)<.24 or a.dx*b.dx+a.dz*b.dz<.12 or dx*dx+dz*dz<6.25:
        return
    t=(dx*b.dz-dz*b.dx)/det
    if not 1.7<t<38:
        return
    x,z=a.x+a.dx*t,a.z+a.dz*t
    aa,bb=a.error(x,z),b.error(x,z)
    if aa and bb and abs(math.log(aa[1]/bb[1]))<.31:
        return x,z


def refine(group):
    # Least squares intersection of the perpendiculars to each sight line.
    a=b=c=d=e=0
    for ray in group:
        nx,nz=ray.dz,-ray.dx
        q=nx*ray.x+nz*ray.z
        a+=nx*nx
        b+=nx*nz
        c+=nz*nz
        d+=nx*q
        e+=nz*q
    det=a*c-b*b
    if det<.1:
        return
    x,z=(d*c-b*e)/det,(a*e-d*b)/det
    checks=[r.error(x,z) for r in group]
    if None in checks:
        return
    residuals,sizes=zip(*checks)
    err=math.sqrt(sum(v*v for v in residuals)/len(group))
    if err>.55 or max(sizes)>min(sizes)*1.58 or max(residuals)>1.05:
        return
    # Wider-looking signs are normally viewed closer to their normal.
    # The road matcher still needs to disambiguate the road and direction.
    dx=sum(r.dx*min(1,r.ratio)**2 for r in group)
    dz=sum(r.dz*min(1,r.ratio)**2 for r in group)
    heading=math.atan2(dx,-dz)
    if any(r.dx*math.sin(heading)-r.dz*math.cos(heading)<.41 for r in group):
        return
    n=len(group)
    if n<3 and group[0].tag!='signal':
        return
    cert=median(r.score for r in group)
    if cert<.97 and group[0].tag!='signal':
        return
    code=group[0].tag
    if code.startswith('B1') and any(r.tag=='B1,M9v2' for r in group):
        if sum(r.tag=='B1,M9v2' for r in group)>=2:
            code='B1,M9v2'
        elif code=='B1,M9v2':
            code='B1'
    return [code,round(x,2),round(z,2),round(heading,4),n,round(err,3),
            round(cert,3),max(r.year for r in group),round(median(sizes),3)]


def fit(rows):
    rays=[]
    cells=defaultdict(list)
    for row in rows:
        r=Ray(row)
        if not r.usable:
            continue
        cells[int(r.x//30),int(r.z//30)].append(r)
        rays.append(r)
    # Work in neighbourhoods by code. A pair proposes a location, but
    # all cameras within range can vote for it, even across search boxes.
    proposals=[]
    for i,a in enumerate(rays):
        around=[b for k in range(int(a.x//30)-2,int(a.x//30)+3)
                for j in range(int(a.z//30)-2,int(a.z//30)+3)
                for b in cells.get((k,j),()) if abs(a.x-b.x)<56 and abs(a.z-b.z)<56]
        for b in around:
            if a.x>=b.x:
                continue
            hit=cross(a,b)
            if not hit:
                continue
            x,z=hit
            size=(a.error(x,z)[1]+b.error(x,z)[1])/2
            group=[a,b]
            queue=[]
            for other in around:
                ok=other.error(x,z)
                if ok and ok[0]<.8 and abs(math.log(ok[1]/size))<.24:
                    queue.append((ok[0],other))
            for _,r in sorted(queue,key=lambda p:p[0]):
                if all((t.x-r.x)**2+(t.z-r.z)**2>1 for t in group):
                    group.append(r)
            result=refine(group)
            if result:
                proposals.append((result,group))
    taken=set()
    for result,group in sorted(proposals,key=lambda p:(-p[0][4],p[0][5],p[0][1])):
        if not taken.isdisjoint(group):
            continue
        taken.update(group)
        yield result


def main():
    groups=defaultdict(set)
    for source in ['ign','signal']:
        for row in read(source):
            groups[row[0].split(',')[0]].add(tuple(row))
    print('Sight lines',sum(len(g) for g in groups.values()),flush=True)
    fits=[]
    for code,rays in sorted(groups.items()):
        group=list(fit(sorted(rays)))
        print(code,len(rays),len(group),flush=True)
        fits.extend(group)
    fits.sort(key=lambda r:(-r[4],r[5],r[0],r[1]))
    (WORK/'triangulated.json').write_text(json.dumps(fits,separators=(',',':')))
    print('Triangulated',len(fits),Counter(r[0] for r in fits))


if __name__=='__main__':
    main()
