"""Planches métriques pour la saisie manuelle des points de contrôle de façade.

Chaque cadre de 600 px est calculé dans le repère du plan de mur de l'archive
avec une marge de 4 m. Les 4 points de calage en pixels sont relevés dans ce
repère et associés aux extrémités de l'égout et au pied de la façade. Les
positions données par la caméra seule ne servent qu'à l'initialisation.
"""
import numpy as np
import cv2
from panoramas import catalogue, photo, depth_plane
from reperes import wallset, assigned, text, CACHE
from implantation import Sol
ROWS={
    'b02':'5b86735','b04':'800bab8','b06':'3a59fb2','b08':'3f6f621',
    'b10':'56472bc','b12':'c1ed547','b14':'b3eff8d','b16':'ccd02b7',
    'b18':'0b0a3f1','b18c':'16810a1','b01':'2abf14e','b03':'b3a3ec1',
    'b05':'7aadd7c',
}
ALT={'b05bis':'98d4bb0','b18cbis':'a4d5ad3','g01pbis':'4d950a2'}
PPM=16
MARGE=4.
def camera(prefix,rows):
    key,=(k for k in rows if k.startswith(prefix))
    return rows[key]
def cadre(w,r,res=1,quality='hd',fetch=False):
    a=photo(r['id'],quality,fetch)
    return depth_plane(w,a,r,margin=MARGE,ppm=PPM*res)

def ruler(sheet,tag,w):
    for i in range(0,600,10):
        s=6 if i%50==0 else 2
        for a,b in [((i,0),(i,s)),((0,i),(s,i)),((i,599),(i,599-s)),((599,i),(599-s,i))]:
            cv2.line(sheet,a,b,(34,220,236),1)
        if i%50==0:
            text(sheet,str(i),(i+1,19),size=.36)
            text(sheet,str(i),(7,i+4),size=.36)
    text(sheet,tag,(506,580),size=.67)
    for x in [0,w['length']]:
        for y in [0,w['top']-w['base']]:
            cv2.drawMarker(sheet,(round((MARGE+x)*PPM),round((MARGE+y)*PPM)),(255,220,60),cv2.MARKER_CROSS,12)
def frames(rows):
    walls=wallset()
    catalog=catalogue()
    for i,(tag,pref) in enumerate(rows.items()):
        if i%4==0:sheet=np.full((1200,1200,3),34,np.uint8)
        x,y=i%2*600,(i%4)//2*600
        w=walls[tag.removesuffix('bis')]
        arr=cadre(w,camera(pref,catalog))
        cell=sheet[y:y+600,x:x+600]
        cell[:min(len(arr),600),:min(arr.shape[1],600)]=arr[:600,:600]
        ruler(cell,tag,w)
        if i%4==3 or i==len(rows)-1:
            cv2.imwrite(str(CACHE/f'calage_{i//4}.jpg'),sheet,[1,96])

if __name__=='__main__':frames({**ROWS,**ALT})
