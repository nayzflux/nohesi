"""Conventions et lecture commune des rasters natifs d'Unreal Landscape."""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Iterator

for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS','GDAL_NUM_THREADS'):
    os.environ[key]='1'
sys.dont_write_bytecode=True
import cv2
import numpy as np
cv2.setNumThreads(1)
ROOT=Path(__file__).resolve().parents[2]
CACHE=ROOT/'Cache'
OUT=CACHE/'paysage'
sys.path.insert(1,str(ROOT/'Outils'/'terrain'))
from sources_sol import PILOT, Survey, inside
from rasterio.transform import from_origin

PROJECT_ORIGIN=(843000.,6519000.,160.)
REFERENCE_Z=360.
SCALE_Z=128.
LAYER_NAMES=('Fond','Herbe','Mineral','Talus','Visibility')
def encode(h):
    value=np.rint((np.asarray(h,dtype='float64')-REFERENCE_Z)*100)+32768
    if not np.all(np.isfinite(value)) or np.min(value)<0 or np.max(value)>65535:
        raise ValueError(f'Altitudes non représentables dans le fichier R16 ({value.min()} à {value.max()})')
    return value.astype('<u2')
def decode(value):
    return REFERENCE_Z+(np.asarray(value,dtype='float64')-32768)/100.
def digest(path:Path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def lire(path:Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))
def ecrire(path:Path,content):
    if not isinstance(content,bytes):
        content=json.dumps(content,ensure_ascii=False,indent=2,allow_nan=False).encode('utf-8')+b'\n'
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,suffix='.part',delete=False) as f:
        f.write(content)
        tmp=Path(f.name)
    tmp.replace(path)
def livrable(path):
    return {'file':path.relative_to(OUT).as_posix(),'bytes':path.stat().st_size,'sha256':digest(path)}

@dataclass(frozen=True)
class Grille:
    nom:str
    ouest:int
    nord:int
    pas:float
    sections:int
    quads:int
    cx:int
    cy:int
    tuile:int
    def __post_init__(self):
        if self.sections not in (1,2) or self.quads not in (7,15,31,63,127,255):
            raise ValueError('Subdivision absente de FLandscapeConfig')
        if self.cx*self.cy>1024 or self.cx%self.tuile or self.cy%self.tuile:
            raise ValueError('Nombre incohérent de composants')
    @property
    def racine(self):return OUT/self.nom
    @property
    def manifeste(self):return OUT/(self.nom+'.json')
    @property
    def largeur(self):return 1+self.sections*self.quads*self.cx
    @property
    def hauteur(self):return 1+self.sections*self.quads*self.cy
    @property
    def forme(self):return self.hauteur,self.largeur
    @property
    def dim_tuile(self):return 1+self.sections*self.quads*self.tuile
    @property
    def sud(self):return self.nord-self.pas*(self.hauteur-1)
    @property
    def est(self):return self.ouest+self.pas*(self.largeur-1)
    @property
    def emprise(self):return self.ouest,self.sud,self.est,self.nord
    @property
    def affine(self):
        # Les valeurs sont des sommets. Pour les opérations cartographiques,
        # le premier centre d'un pixel, pas son coin, correspond au point NW.
        return from_origin(self.ouest-self.pas/2,self.nord+self.pas/2,self.pas,self.pas)
    @property
    def origine(self):
        return [round(100*(self.ouest-PROJECT_ORIGIN[0])),round(100*(PROJECT_ORIGIN[1]-self.nord)),
                round(100*(REFERENCE_Z-PROJECT_ORIGIN[2]))]
    @property
    def echelle(self):return [int(self.pas*100),int(self.pas*100),int(SCALE_Z)]
    def xy(self,i,j):
        return self.ouest+np.asarray(i,dtype='float64')*self.pas,self.nord-np.asarray(j,dtype='float64')*self.pas
    def ij(self,e,n):
        return (np.asarray(e,dtype='float64')-self.ouest)/self.pas,(self.nord-np.asarray(n,dtype='float64'))/self.pas
    def fenetre(self,bbox,strict=False):
        w,s,e,n=bbox
        i,j=self.ij(w,n)
        i1,j1=self.ij(e,s)
        a,b=max(0,int(np.ceil(i))),max(0,int(np.ceil(j)))
        c,d=min(self.largeur,int(np.floor(i1))+1),min(self.hauteur,int(np.floor(j1))+1)
        if strict and not (i==a and j==b and i1+1==c and j1+1==d):
            raise ValueError('Boîte non alignée ou hors emprise')
        if c<=a or d<=b:return None
        return np.s_[b:d,a:c]
    def tuiles(self)->Iterator:
        step=self.dim_tuile-1
        for y in range(self.cy//self.tuile):
            for x in range(self.cx//self.tuile):
                yield x,y,np.s_[y*step:y*step+self.dim_tuile,x*step:x*step+self.dim_tuile]
    def format(self):
        return dict(width=self.largeur,height=self.hauteur,quads_per_section=self.quads,
            sections_per_component=self.sections,components_x=self.cx,components_y=self.cy,
            location_cm=self.origine,scale=self.echelle,step_m=self.pas,
            bbox_l93_m=list(self.emprise),origin_l93_ign69_m=list(PROJECT_ORIGIN),
            crs='EPSG:2154',vertical='NGF-IGN69',datum_m=REFERENCE_Z,z_m_per_code=.01,
            row_order='north-to-south',column_order='west-to-east',flip_y=False,
            import_min_xy=[0,0],import_max_xy=[self.largeur-1,self.hauteur-1],
            topology='vertices',height_format='uint16_le',weight_format='uint8')
    def mem(self,name,mode='r'):
        dtype='<u2' if name.endswith('.r16') else 'u1'
        path=self.racine/name
        expected=self.largeur*self.hauteur*np.dtype(dtype).itemsize
        if mode=='r' and path.stat().st_size!=expected:
            raise ValueError(f'Taille incohérente de {path}')
        return np.memmap(path,dtype=dtype,mode=mode,shape=self.forme)

PILOTE=Grille('pilote',842244,6519592,.50,2,63,24,16,8)
METROPOLE=Grille('metropole',830760,6539952,4.,2,255,16,22,2)
GRILLES={g.nom:g for g in (PILOTE,METROPOLE)}
if __name__=='__main__':
    for grille in GRILLES.values():
        print(grille.format(),grille.dim_tuile)
