"""Surfaces végétales en mètres. Chaque feuille est une peau à rendu double face."""
from __future__ import annotations

import math
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "Cache" / "botanique"
DOSSIERS = ("modeles", "lod1", "lod2")
HAUT = np.array([0., 0., 1.])
EST = np.array([1., 0., 0.])
NORD = np.array([0., 1., 0.])
TOUR = math.tau
OR = math.pi * (3.-math.sqrt(5.))

def axe(angle):
    return np.array([math.cos(angle),math.sin(angle),0.])

def unitaire(v):
    v=np.asarray(v,dtype='f8')
    return v / np.maximum(1.e-14,np.linalg.norm(v,axis=-1,keepdims=True))

def interpolation(a,b,t):
    return np.asarray(a)*(1.-t)+np.asarray(b)*t

def repere(normal):
    """Repère des fleurs ou des rameaux orientés librement en 3D."""
    normal=unitaire(normal)
    aux=NORD if abs(normal[1])<.9 else EST
    x=unitaire(np.cross(aux,normal))
    return x,np.cross(normal,x)

def couleur(*rgb):
    return np.array(rgb,dtype='f8')

def stade(path,t):
    v=t*(len(path)-1)
    i=min(int(v),len(path)-2)
    return interpolation(path[i],path[i+1],v-i)

class Surface:
    def __init__(self,lod):
        self.lod=lod
        self.v=[]
        self.t=[]
        self.c=[]
        self.u=[]
        self.d=[]
        self.poids=[]

    def point(self,p,col,u=.5,reference=HAUT,lissage=.4):
        k=len(self.v)
        self.v.append(p)
        self.c.append(col)
        self.u.append(u)
        self.d.append(reference)
        self.poids.append(lissage)
        return k

    def ruban(self,rangs):
        """Relie des sections ouvertes de largeur variable. La dernière peut être une pointe."""
        for a,b in zip(rangs,rangs[1:]):
            if len(b)==1:
                for i in range(len(a)-1):
                    self.t.append((a[i],a[i+1],b[0]))
            elif len(a)==1:
                for i in range(len(b)-1):
                    self.t.append((a[0],b[i+1],b[i]))
            else:
                assert len(a)==len(b)
                for i in range(len(a)-1):
                    self.t.extend([(a[i],a[i+1],b[i]),(b[i],a[i+1],b[i+1])])

    def tige(self,points,r1,r2,c1,c2,segments=3):
        """Tige fermée en section ou rubans croisés lointains. Couleur de pied vers l'extrémité."""
        path=np.asarray(points)
        tangentes=unitaire(np.gradient(path,axis=0))
        side,_=repere(tangentes[0])
        sections=[]
        for i,(p,n) in enumerate(zip(path,tangentes)):
            t=i/(len(path)-1)
            side=unitaire(side-n*(side@n))
            autre=np.cross(n,side)
            rayon=r1*(1-t)+r2*t
            tint=interpolation(c1,c2,t)
            if segments>=3:
                row=[]
                for k in range(segments):
                    a=TOUR*k/segments
                    radial=side*math.cos(a)+autre*math.sin(a)
                    row.append(self.point(p+rayon*radial,tint*(.94+.08*radial[2]),k/segments,radial,.86))
                row.append(row[0])
            else:
                # À distance, une seule tranche épaissie suit l'axe du rameau.
                row=[self.point(p-rayon*side,tint,0.,autre,.7),self.point(p+rayon*side,tint,1.,autre,.7)]
            sections.append(row)
        self.ruban(sections)

    def feuille(self,p,avant,largeur,profil,col,arc=0.,pli=0.,reference=HAUT,lissage=.42,angle=0.,courbe=0.,cote=None):
        """Feuille en fuseau. Profil = (distance normalisée, largeur relative, valeur)."""
        axe_long=unitaire(avant)
        if cote is None:
            cote=np.cross(reference,axe_long)
            if cote@cote<1.e-10:
                cote,_=repere(axe_long)
        cote=unitaire(cote-axe_long*(cote@axe_long))
        norm=unitaire(np.cross(axe_long,cote))
        if norm@reference<0.:
            cote=-cote
            norm=-norm
        # Même sur les feuilles presque verticales, la nervure et les deux bords
        # gardent une face supérieure commune.
        reference=unitaire(.42*unitaire(reference)+.58*norm)
        rangs=[]
        for t,w,s in profil:
            courbure=4*t*(1.-t)
            centre=p+avant*t+courbure*(norm*arc+cote*courbe)
            color=col*s
            if not w:
                rangs.append([self.point(centre,color,.5,reference,lissage)])
                continue
            torsion=(2*t-1)*angle
            direction=cote*math.cos(torsion)+norm*math.sin(torsion)
            delta=.5*largeur*w*direction
            g=self.point(centre-delta,color*.969,0.,reference,lissage)
            d=self.point(centre+delta,color*1.022,1.,reference,lissage)
            if pli:
                mid=self.point(centre+norm*pli*w,color*1.076,.5,reference,lissage)
                rangs.append([g,mid,d])
            else:
                rangs.append([g,d])
        # la largeur du ruban précède la longueur, d'où cette orientation.
        self.ruban([row[::-1] for row in rangs])

    def exporter(self):
        v=np.asarray(self.v,dtype='f8')
        f=np.asarray(self.t,dtype='i4')
        cr=np.rint(np.clip(self.c,0,255)).astype('u1')
        ref=unitaire(self.d)
        a,b,c=v[f].transpose(1,0,2)
        n=unitaire(np.cross(b-a,c-a))
        # Normales de feuille orientées vers la face supérieure. Les côtes ne doivent
        # jamais s'éclairer à l'envers lors de la suppression d'un pli au changement de LOD.
        swap=np.sum(n*ref[f].mean(axis=1),axis=1)<0.
        f[swap]=f[swap,::-1]
        n[swap]*=-1.
        moy=np.zeros_like(v)
        np.add.at(moy,f.reshape(-1),np.repeat(n,3,axis=0))
        moy=unitaire(moy)
        w=np.asarray(self.poids)[:,None]
        norm=unitaire((1.-w)*moy+w*ref)
        # Repli pour les transitions de section presque perpendiculaires ou quantifiées.
        for _ in range(4):
            mal=np.sum(norm[f].mean(1)*n,axis=1)<.012
            if not mal.any():
                break
            idx=np.unique(f[mal])
            norm[idx]=unitaire(norm[idx]*.38+ref[idx]*.62)
        # Une coordonnée de poids de vent commune à toutes les surfaces à la même
        # altitude maintient les jonctions. Les sommets sous le sol restent immobiles.
        uv=np.column_stack([self.u,np.clip(v[:,2]/v[:,2].max(),0.,1.)]).astype('f4')
        return dict(vertices=v,faces=f,color=cr,normals=norm.astype('f4'),uv=uv,
                    material=np.array('foliage'),role=np.array('decor'))

