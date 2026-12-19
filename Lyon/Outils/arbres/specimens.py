"""Shape library shared by measurement, mesh generation and validation."""
from dataclasses import dataclass
import hashlib, math
import numpy as np

@dataclass(frozen=True)
class Specimen:
    id:str
    group:str
    h:float              # total height, metres
    d:float              # average crown diameter
    stem:float           # first branch
    dbh:float            # trunk diameter at 1.3 m
    habit:str
    limbs:int
    density:float
    tiles:tuple
    tint:tuple           # vertex colour multiplier at sunlit tips
    bark:tuple           # sRGB target under mean-compensated bark shader

PL=(0,1,2,3)
TI=(8,9)
QU=(5,6)
AC=(4,7)
FE=(12,13)
OV=(10,11)
AE=(14,15)
# Representative forms, not stand-ins for a taxonomic determination.
SPECS=[
    Specimen('platane_jeune','Platanus', 8,4,2.7,.135,'upright',8,.93,PL,(243,251,232),(132,121,94)),
    Specimen('platane_quai','Platanus',16,10,4.2,.405,'vase',9,1.02,PL,(245,251,238),(156,147,118)),
    Specimen('platane_allees','Platanus',19,12,5.7,.493,'oval',10,1.08,PL,(249,250,231),(151,141,111)),
    Specimen('platane_futaie','Platanus',23,13,7.3,.565,'upright',10,1.01,PL,(238,249,228),(156,152,125)),
    Specimen('platane_dome','Platanus',22,15,5.3,.606,'broad',11,1.06,PL,(254,250,225),(155,145,112)),
    Specimen('platane_ancien','Platanus',26,16.5,6.4,.74,'vase',11,1.10,PL,(239,247,233),(154,144,122)),
    Specimen('tilleul_dore','Tilia',8,6,2.5,.205,'oval',9,1.18,TI,(254,251,208),(107,99,81)),
    Specimen('tilleul_allee','Tilia',10,8,2.1,.297,'heart',10,1.16,TI,(244,249,228),(101,96,81)),
    Specimen('chene_jeune','Quercus',6,2.8,2.5,.091,'upright',7,1.04,QU,(240,246,224),(114,104,86)),
    Specimen('chene_couronne','Quercus',9,6,3,.225,'oval',9,1.10,QU,(236,242,217),(108,101,89)),
    Specimen('erable_rue','Acer',6,3.8,2,.122,'oval',8,1.12,AC,(243,250,216),(117,106,92)),
    Specimen('erable_parc','Acer',12,7,3.3,.266,'broad',9,1.14,AC,(236,241,222),(108,103,87)),
    Specimen('marronnier','Aesculus',12,6.5,3.2,.344,'heart',10,1.16,AE,(230,239,215),(114,98,84)),
    Specimen('frene_compose','pinnate',9,4.4,3,.151,'upright',8,.92,FE,(250,255,207),(97,91,81)),
    Specimen('sophora','pinnate',10,8,2.8,.26,'broad',9,1.07,FE,(236,246,208),(108,98,77)),
    Specimen('gainier','low',4.5,4.8,.46,.101,'low',7,1.06,TI,(241,240,222),(109,94,77)),
    Specimen('feuillu_rue','broadleaf',6,3,2.2,.105,'upright',7,1.,OV,(242,248,225),(106,99,85)),
    Specimen('micocoulier','broadleaf',9,5.8,2.35,.203,'oval',9,1.05,OV,(241,241,221),(118,106,91)),
    Specimen('feuillu_grand','broadleaf',16,10,3.7,.379,'broad',10,1.06,OV,(235,250,232),(108,102,88)),
    Specimen('feuillu_colonne','broadleaf',11,3.5,2.5,.15,'column',9,1.10,OV,(238,244,234),(117,110,93)),
]
SPEC={s.id:s for s in SPECS}

def seed(key):
    return int.from_bytes(hashlib.blake2b(str(key).encode('utf-8'),digest_size=8).digest(),'little')

def choose(rng,genre,h,d,stem,dbh):
    if genre in {'Platanus','Acer','Tilia','Quercus','Aesculus'}: group=genre
    elif genre in {'Fraxinus','Sophora','Gleditsia','Albizzia','Koelreuteria','Melia','Cladrastis'}: group='pinnate'
    elif genre=='Cercis' or (genre in {'Amelanchier','Cornus','Heptacodium','Hibiscus','Magnolia'} and h<6 and stem<1): group='low'
    else: group='broadleaf'
    def score(s):
        sx=abs(math.log(d/s.d));sz=abs(math.log(h/s.h))
        penalty=2.4*max(0.,max(sx,sz)-.64)
        return (sz*.68 + sx*.41 + penalty + abs(math.log((h/d)/(s.h/s.d)))*.71+
                abs(stem/h-s.stem/s.h)*1.8 + (abs(math.log((dbh/d)/(s.dbh/s.d)))*.21 if dbh else 0)
                + rng.normal(0,.122))
    return min((s for s in SPECS if s.group==group),key=score)

