"""Rectification assistée des façades. Unité de saisie = pixel de la planche calage.py.
Les réglages manuels sont des observations indirectes, pas des cotes de géomètre.
"""
import cv2, numpy as np
from calage import ROWS, ALT, cadre, camera, catalogue, wallset, text, CACHE
# Identifiant court de la prise, puis quad HG HD BD BG.
REPERES={
 'b02': ('5b86735', (70,100,390,103,405,415,70,423)),
 'b04': ('800bab8', (77,87,369,89,378,408,74,412)),
 'b06': ('3a59fb2', (48,96,311,108,328,438,44,446)),
 'b08': ('3f6f621', (53,109,292,107,305,453,56,457)),
 'b10': ('56472bc', (52,108,280,112,296,450,56,458)),
 'b12': ('c1ed547', (34,94,279,90,291,469,38,477)),
 'b14': ('b3eff8d', (43,110,268,116,278,457,46,463)),
 'b16': ('ccd02b7', (39,84,279,91,290,440,37,449)),
 'b18': ('0b0a3f1', (30,104,311,107,333,474,29,486)),
 'b18c':('16810a1', (23,86,192,89,203,474,26,480)),
 'b01': ('2abf14e', (65,61,459,91,448,464,27,453)),
 'b03': ('b3a3ec1', (70,76,268,98,255,457,52,457)),
 'b05': ('98d4bb0', (68,61,363,75,351,447,57,453)),
 'g01p':('4d950a2', (40,108,514,106,527,481,43,512)),
}
NORMAL=(400,500)
def redresse(w,r,points,taille=NORMAL,res=1,fetch=False):
    a=cadre(w,r,res=res,fetch=fetch)
    dest=np.float32([[0,0],[taille[0],0],[taille[0],taille[1]],[0,taille[1]]])-.5
    source=(np.float32(points).reshape(4,2)+.5)*res-.5
    H=cv2.getPerspectiveTransform(source,dest)
    return cv2.warpPerspective(a,H,taille,flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)

def planches():
    catalog=catalogue(); walls=wallset()
    for i,(tag,(pref,points)) in enumerate(REPERES.items()):
        r=camera(pref,catalog)
        page=i//6
        if not i%6:sheet=np.full((1200,1500,3),34,np.uint8)
        cell=sheet[i%6//3*600:(i%6//3+1)*600,i%3*500:(i%3+1)*500]
        img=redresse(walls[tag],r,points,res=1.5)
        cell[:500,:400]=img
        for k in range(0,501,10):
            color=(64,225,230) if k%50==0 else (118,118,118)
            length=9 if k%50==0 else 3
            cv2.line(cell,(400,k),(400+length,k),color,1)
            if k<=400:cv2.line(cell,(k,500),(k,500+length),color,1)
            if k%50==0:
                text(cell,str(k),(411,k+5),size=.47)
                if k<=400:text(cell,str(k),(max(0,k-8),526),size=.47)
        text(cell,tag,(12,565),size=.8)
        if i%6==5 or i==len(REPERES)-1:
            stop=1200 if i%6>=3 else 600
            cv2.imwrite(str(CACHE/f'baies_{page}.jpg'),sheet[:stop],[1,96])

if __name__=='__main__':planches()
