"""Murs visibles des trémies du quai Jules-Courmont et du quai Gailleton.
Les parois sous le plan roulant et les ouvertures sont gérées par la voirie.
"""
import json,numpy as np,math
from volume import *
from emplacements import V,O

STONE=(173,162,143)
FACE=(179,170,152)
EDGE=(195,185,165)
SEAM=(88,85,80)
def yzprism(node,x0,x1,profile,z0,z1,col,mat='stone',role=None,cap=(True,True),end=None):
    """Prisme de section (Y,Z) CCW, à génératrice suivant une pente."""
    n=len(profile)
    v=np.empty((2,n,3));v[0,:,0]=x0;v[1,:,0]=x1
    v[0,:,1:]=profile;v[1,:,1:]=profile if end is None else end
    v[0,:,2]+=z0;v[1,:,2]+=z1
    node.mesh(v.reshape(-1,3),shell_faces(n,2,*cap),col,mat,role=role)
def panel(site,name,a,b,side,isnorth):
    length=np.linalg.norm(b-a);u=(b-a)/length
    v=np.array([-u[1],u[0]])*side
    front=bool(abs(u[0])>.72)
    if isnorth:
        width=.628 if front else .484
        base_offset=-.112 if front else .0
    else:
        width=1.026 if front else .541
        base_offset=-.166 if front else (.09 if v[0]<0 else -.202)
    def sample(k):
        x,y=a+(b-a)*k
        z=site.land.z(*(a+(b-a)*k+.245*v))
        if front:h=.851 if isnorth else 1.152
        elif isnorth:
            h=.794 if v[0]>.0 else .781
            if v[0]>.0 and y>277:
                h=.335+.459*np.clip((296-y)/19,0,1)
        else:
            h=.873+.151*np.clip((y-55)/105,0,1) if v[0]<0 else 1.075
        return float(z),float(z+h)
    initial,_=sample(.0)
    m=site.place(name,a[0],a[1],angle(u)+90,'muret de trémie','Voirie, LiDAR et vues IGN',role='barrier',z=initial,
        info={'fin':(b+O).tolist(),'largeur':width,'front':front})
    ya,yb=sorted((side*base_offset,side*(base_offset+width)))
    steps=max(1,int(round(length/(1.59 if front else 2.19))))
    rng=np.random.default_rng(round(sum(a)*19))
    for j in range(steps):
        f=j/steps;ff=(j+1)/steps
        z0,t0=sample(f);z1,t1=sample(ff)
        h0,h1=t0-z0,t1-z1
        h=max(h0,h1)
        x0=length*f;x1=length*ff
        t0-=initial;t1-=initial
        def lower(d):return np.array([[ya,-d-.28],[yb,-d-.28],[yb,-.103],[ya,-.103]])
        cut=(j==0,j==steps-1)
        yzprism(m,x0,x1,lower(h0),t0,t1,variation(FACE if front else STONE,rng.uniform(.967,1.017)),
                'concrete',cap=cut,end=lower(h1))
        crown=np.array([[ya-.019,-.108],[yb+.019,-.108],[yb+.019,-.02],[yb-.006,0],[ya+.006,0],[ya-.019,-.02]])
        yzprism(m,x0+.004,x1-.004,crown,t0,t1,variation(EDGE,rng.uniform(.963,1.02)),'stone','decor')
        seal=np.array([[ya-.021,-.131],[yb+.021,-.131],[yb+.021,-.107],[ya-.021,-.107]])
        yzprism(m,x0,x1,seal,t0,t1,(107,103,95),'concrete','decor',cap=cut)
        if j:
            rx=yb+.002 if side>0 else ya-.002
            m.box(x0,rx,t0-h*.56,.009,.009,h*.84,(128,123,111),'concrete',role='decor')
            m.box(x0,(yb+ya)/2,t0-.008,.011,width+.031,.009,SEAM,'stone',role='decor')
def walls(site):
    raw=json.loads((V/'ouvertures.geojson').read_bytes())['features']
    for feat in raw:
        points=np.asarray(feat['geometry']['coordinates'][0],float)[:,:2]-O
        if points[:,1].max()<122:continue
        north=points[:,1].mean()>180
        area=(points[:-1,0]*points[1:,1]-points[1:,0]*points[:-1,1]).sum()
        sign=1 if area<0 else -1
        for i,(a,b)in enumerate(zip(points,points[1:])):
            # L'ouverture continue vers l'extérieur aux deux bouts, garder les extrémités libres.
            if np.linalg.norm(a-b)<.35:continue
            if north and min(a[1],b[1])>295:continue
            if not north and max(a[1],b[1])<52:continue
            panel(site,('Nord' if north else 'Sud')+'-paroi-'+str(i),a,b,sign,north)

