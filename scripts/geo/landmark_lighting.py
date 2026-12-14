"""Mask the glazing during façade assembly, before UV rotation and packing.

Two bits above the six-bit colour index carry the evening luminance. They
are not a new material ID. In particular palette slot zero can represent
glass, a door reveal, deep shadow or unused atlas space.
"""
import numpy as np


def levels(column,storey,salt,occupancy=43):
    """Fixed occupancy per bay. Keep adjacent cells within the same office
    slightly correlated, avoiding both lit aircraft runways and TV noise."""
    x=np.floor(column).astype('i8')
    y=np.floor(storey).astype('i8')

    def seed(i,j):
        code=(i*73856093 ^ j*19349663 ^ int(salt)*83492791)&0x7fffffff
        code=(code^(code>>16))*2246822519 & 0x7fffffff
        return (code^(code>>13))%100

    active=(seed(x//2,y)*2+seed(x,y))//3<occupancy
    brightness=seed(x+191,y+227)
    return np.where(active,1+(brightness>=54).astype('u1')+(brightness>=89),0).astype('u1')


def remember(wall,light):
    """Keep provenance: a later authored façade replacing the automatic one
    must never inherit its windows. Also clip to the actual irregular chart."""
    wall.glazing=(np.where(wall.mask,light,0).astype('u1'),wall.paint.copy())


def panes(wall,inside,column,storey,salt,occupancy=43):
    remember(wall,np.where(inside,levels(column,storey,salt,occupancy),0))


def encode(wall):
    if not hasattr(wall,'glazing'):return
    luma,original=wall.glazing
    valid=(wall.paint==original)
    wall.paint|=np.where(valid,luma<<6,0).astype('u1')
