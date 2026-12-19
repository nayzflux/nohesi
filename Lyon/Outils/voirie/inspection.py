"""Coupes en plan du couloir mesuré. Les cotes portées sont en mètres."""
from emprises import *
import cv2 as cv
import rasterio, rasterio.windows

class Repere:
    def __init__(self,a,b):
        self.p=np.array(a,dtype=float)
        self.u=np.array(b,dtype=float)-self.p
        self.u/=np.linalg.norm(self.u)
        self.v=np.array([-self.u[1],self.u[0]])
        self.r=np.stack([self.u,self.v])
    def xy(self,st):
        return self.p+np.asarray(st)@self.r
    def st(self,xy):
        return (np.asarray(xy)-self.p)@self.r.T
    def ligne(self,*st):
        return LineString(self.xy(st))
    def vues(self,nom,s0,s1,t0=-16,t1=16,r=6,step=20,profil=None,geom=None):
        xy=self.xy([(s0,t0),(s1,t0),(s0,t1),(s1,t1)])+O
        with rasterio.open(ROOT/'Cache/releves/ortho.tif') as ds:
            w=rasterio.windows.from_bounds(*(xy.min(axis=0)-2),*(xy.max(axis=0)+2),ds.transform).round_offsets().round_lengths()
            rgb=ds.read([3,2,1],window=w,boundless=True)
            trans=ds.window_transform(w)
        s,t=np.meshgrid(np.arange(s0,s1,1./r),np.arange(t1,t0,-1./r))
        p=self.xy(np.stack([s,t],axis=-1))+O
        x=(p[:,:,0]-trans.c)/trans.a-.5
        y=(p[:,:,1]-trans.f)/trans.e-.5
        img=cv.remap(rgb.transpose(1,2,0),x.astype(np.float32),y.astype(np.float32),cv.INTER_LINEAR)
        m=Map((s0,t0,s1,t1),r)
        m.image=img
        if geom is not None:
            m.draw(sh.transform(geom,self.st),(233,151,38),1)
        if profil is not None:
            m.draw(LineString(self.st(profil)),(48,249,153),1)
        for s in np.arange(s0,s1,step):
            for t in range(int(t0//2*2),int(t1),2):
                m.dot([s,t],(70,154,225),1)
            m.text([s,t1-2.5],str(int(s)),(230,232,245),.36)
            m.text([s,t0+1],str(int(s)),(230,232,245),.36)
        for t in range(-12,13,2):
            for s in [s0+1,s1-4]:
                m.text([s,t],str(int(t)),(70,154,225),.33)
        m.save(nom+'.jpg')

GAMB=Repere((254.11,-28.92),(644.14,-209.85))
BARRE=Repere(OUEST[17,:2],OUEST[17,:2]+U)
JUTARD=Repere(EST[17,:2],EST[17,:2]+U)
COURMONT=Repere((-225,216),(-201,300))
GAILLETON=Repere((-287,50),(-244,153))

def atlas(profil=None):
    a=wc('chaussees')
    for nom,r,min_s,max_s in [('Gamb1',GAMB,220,440),('Gamb2',GAMB,0,220),('Gamb3',GAMB,-240,0),
                              ('Jutard',JUTARD,-20,120),('Barre1',BARRE,-260,20),('Barre2',BARRE,-480,-260)]:
        r.vues(nom,min_s,max_s,r=5,profil=profil,geom=a)

if __name__=='__main__':atlas()

