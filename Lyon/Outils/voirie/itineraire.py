"""Trajectoire continue de contrôle, en direction de Bellecour."""
from maillages import *
from inspection import GAMB,BARRE,JUTARD,Repere
from scipy.interpolate import CubicSpline

BELLECOUR=Repere((-439.32,248.98),(-650,325))

def interpolation(points,depart=None,fin=None):
    points=np.array(points)
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))]
    limites=[(1,depart) if depart is not None else 'natural',(1,fin) if fin is not None else 'natural']
    courbe=CubicSpline(s,points,axis=0,bc_type=limites)
    return courbe(np.linspace(0,s[-1],1+int(np.ceil(s[-1]/.75))))

def plan():
    tablier=np.array(json.loads((ROOT/'Cache/pont/route_inverse.json').read_bytes()))-[*O,0]
    est=interpolation(np.vstack([
        GAMB.xy([(403,2.52),(362,2.48),(341,2.36),(320,2.),(282,1.87),(225,1.78),
                 (185,1.76),(122,1.70),(64,1.76),(24,2.88),(0,3.97),(-24,4.65),
                 (-60,4.70),(-101,4.64),(-144,4.58),(-185,4.55),(-211,4.52)]),
        JUTARD.xy([(66,4.77),(47,5.08),(31,4.95),(16,4.76),(5,4.54)]),tablier[0,:2]
    ]),fin=-U)
    ouest=interpolation(np.vstack([
        tablier[-1,:2],BARRE.xy([(-5,1.77),(-15,1.22),(-30,-.90),(-49,-3.36),
            (-66,-5.13),(-86,-5.46),(-122,-6.11),(-146,-6.56),(-183,-7.42),(-209,-7.91),(-232,-8.67)]),
        BELLECOUR.xy([(1.,-2.27),(10.,-1.89),(18.,-1.52)])
    ]),depart=-U)
    return est,tablier,ouest

def stats(route,a):
    diff=np.diff(route,axis=0)
    d=np.linalg.norm(diff[:,:2],axis=1)
    grade=diff[:,2]/d
    tang=diff[:,:2]/d[:,None]
    curvature=np.linalg.norm(np.diff(tang,axis=0),axis=1)/((d[:-1]+d[1:])*.5)
    pts=sh.points(route[:,:2])
    clearance=sh.distance(pts,a.boundary)
    clearance[~sh.covers(a,pts)]*=-1
    print('Longueur %.1f m, pente %.1f %%, rayon minimal %.1f m, marge %.2f m'%(d.sum(),100*np.max(np.abs(grade)),1/np.max(curvature),np.min(clearance)))
    for value,idx in [('pente max',np.argmax(np.abs(grade))),('courbe max',np.argmax(curvature)+1),('marge min',np.argmin(clearance))]:
        print(value, route[idx].round(2),GAMB.st(route[idx,:2]).round(2),BARRE.st(route[idx,:2]).round(2))
    return clearance

def trajet(terrain,publier=False):
    est,tablier,ouest=plan()
    route=np.vstack([np.c_[est[:-1],terrain.road(est[:-1])],tablier,np.c_[ouest[1:],terrain.road(ouest[1:])]])
    g=terrain.route.union(PONT_POLY.buffer(.02))
    clearance=stats(route,g)
    if publier:
        save(CACHE/'route.json',json.dumps((route+[*O,0]).round(5).tolist(),separators=(',',':')).encode())
    return route,clearance

if __name__=='__main__':
    terrain=Altitudes(wc('chaussees'),wc('trottoirs'))
    route,clearance=trajet(terrain)
    for i in np.flatnonzero(clearance<1.6)[::8]:
        print(i,route[i].round(2),clearance[i].round(3),GAMB.st(route[i,:2]).round(2))

