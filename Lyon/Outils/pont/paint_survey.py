"""Centres et coupures de la signalisation horizontale, orthophotographie 2023."""
from pathlib import Path
import cv2,json
import numpy as np
from level import CACHE,L

def measure():
    im=cv2.imread(str(CACHE/'tablier.png'),0)
    ss=np.arange(0,L,.05)
    shift=np.clip((ss-67.)/70.,0.,1.)*2.52
    features={}
    for name,t0,w in [('velo_aval',-8.88,.28),('est',-5.62,.105),('axe',-2.85,.30),('bus',.43,.275),
                      ('ouest',3.12,.105),('velo_amont',6.18,.285),('tourne_aval',-8.145,.085)]:
        tt=t0+shift if name!='tourne_aval' else np.full(len(ss),t0)
        rows=np.round(600-20*tt).astype(int)[:,None]+np.arange(-7,8)
        val=im[rows,500+np.arange(len(ss))[:,None]].astype(float)
        # Différence de luminance sur 75 cm de large. Atténue les ombres et les marques usées.
        baseline=np.percentile(val,20,axis=1)
        gain=(val-baseline[:,None]-14).clip(0,85)
        tc=np.sum((600-rows)*gain,axis=1)/np.maximum(gain.sum(axis=1),.01)*.05
        hits=(val.max(axis=1)>145)&(gain.max(axis=1)>13)
        if name=='tourne_aval':hits&=(ss>143.)
        valid=hits & (np.abs(tc-tt)<.33)
        hits=cv2.morphologyEx(hits.astype('uint8'),cv2.MORPH_CLOSE,np.ones((4,1),np.uint8)).ravel()
        runs=np.where(np.diff(np.r_[False,hits!=0,False]))[0].reshape(-1,2)
        cuts=[[max(.64,(i-1)/20.),min(L-.86,(j-1)/20.)] for i,j in runs if j-i>=15]
        cuts=[(a,b) for a,b in cuts if (b-a)>.20]
        # Peinture continue et deux occultations de tirets entre voitures.
        if name=='axe':cuts=[(.64,L-.86)]
        if name=='est':
            cuts=[(a,b) for a,b in cuts if a>3 and (b-a)>1.2]
            cuts=[(a,b if not 19<a<21 else 23.15) for a,b in cuts]
            cuts+=[(.64,3.10),(77.35,80.52)]
            cuts.sort()
        centres=[]
        lo=144 if name=='tourne_aval' else 0
        for x in np.r_[np.arange(lo,204,4),L]:
            ok=valid&(np.abs(ss-x)<2.2)
            if ok.sum()>=10:centres.append((x,np.median(tc[ok])))
        result=dict(st=np.round(centres,3).tolist(),width=w,segments=np.round(cuts,3).tolist())
        features[name]=result
        print(name,len(cuts),np.round(np.array(centres)[::4,1],2),[(a,b) for a,b in result['segments'][1:-1] if b-a<2.2 or b-a>3.7][:5])
    out=Path(__file__).with_name('peinture_mesuree.json')
    out.write_text(json.dumps(features,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
if __name__=='__main__':measure()
