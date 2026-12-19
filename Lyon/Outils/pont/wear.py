"""Variation d'albédo agrégée de la chaussée issue de l'ortho Grand Lyon.

La petite grille enregistre un résidu de luminance par mètre longitudinal et
par demi-mètre transversal, sans motif photographique ni silhouette mobile.
"""
from pathlib import Path
import numpy as np
from scipy.interpolate import RegularGridInterpolator
from level import CACHE,L,curb
import json

FILE=Path(__file__).with_name('usure_mesuree.json')
SAMP_S=np.arange(0.,207.)
SAMP_T=np.arange(-10.5,10.51,.5)

def sample():
    import cv2
    raw=cv2.imread(str(CACHE/'tablier.png'),0)[380:821,500:4609].astype('f')
    s=np.arange(raw.shape[1])[None,:]*.05
    t=11.-np.arange(raw.shape[0])[:,None]*.05
    valid=(raw>102)&(raw<129)&(t>curb(s,-1)+.33)&(t<curb(s,1)-.37)
    valid&=(s>.76)&(s<L-1.)
    # Retrait explicite des parties mobiles visibles à l'instant de la prise de vue.
    for x,y,a,b in [(80.4,-6.4,4.,2.),(100.2,-6.4,4.,2.),(138.8,-5.,4.,2.),
                    (169.,-3.75,2.,1.4),(113.4,8.35,1.9,1.2),(9.05,7.3,1.86,.97)]:
        valid&=~((np.abs(s-x)<a)&(np.abs(t-y)<b))
    valid=cv2.erode(valid.astype('uint8'),np.ones((3,3),np.uint8)).astype('f')
    # Pondération du voisinage autour de chaque point plutôt qu'un prélèvement isolé.
    def filtered(sx,sy):
        def conv(arr):return cv2.GaussianBlur(arr,(0,0),sigmaX=sx,sigmaY=sy)
        w=conv(valid)
        return w,conv(valid*raw)/np.maximum(w,.0001)
    w0,a=filtered(8.,3.8)
    w1,b=filtered(28.,8.)
    w2,c=filtered(64.,20.)
    b=np.where(w1>.09,b,c)
    a=np.where(w0>.09,a,b)
    # La dérive lente de l'exposition se lit sur les 12 mètres centraux.
    row=np.median(c[103:339],axis=0)
    data=np.clip((a-row[None,:])*1.34,-10,11)
    vals=data[np.rint((11-SAMP_T[None,:])*20).astype(int),np.minimum(SAMP_S[:,None]*20,4108).astype(int)]
    vals=np.rint(vals).astype(int)
    vals[:1]=0
    vals[-2:]=0
    FILE.write_text(json.dumps(vals.tolist(),separators=(',',':'))+'\n',encoding='utf-8')
    print('Luminance',np.percentile(vals,[0,5,50,95,100]))

def value(s,t):
    interp=RegularGridInterpolator((SAMP_S,SAMP_T),np.array(json.loads(FILE.read_bytes())))
    return interp(np.stack(np.broadcast_arrays(s,np.clip(t,-10.5,10.5)),axis=-1))

if __name__=='__main__':sample()

