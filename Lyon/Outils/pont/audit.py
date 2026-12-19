"""Contrôles des maillages et reprojection des marquages sur la photographie."""
import json,sys
import cv2,numpy as np
from pathlib import Path
from level import Surface,CACHE,L,curb,local
from geometry import MESHES

def audit():
    d=Surface()
    nb=nt=0
    stats={}
    im=CACHE/'tablier.png'
    photo=cv2.imread(str(im)) if im.exists() else None
    cols=int(np.ceil(L*20))
    overlay=np.zeros((430,cols),dtype=np.uint8)
    for path in sorted(MESHES.glob('guillotiere*.npz')):
        with np.load(path,allow_pickle=False) as dat:
            p=dat['vertices']
            f=dat['faces']
            c=dat['color']
            assert p.ndim==2 and p.shape[1]==3 and c.shape==p.shape
            assert p.dtype==np.float64 and f.dtype==np.int32 and c.dtype==np.uint8
            assert f.shape[1]==3 and np.isfinite(p).all()
            assert f.min()>=0 and f.max()<len(p)
            a,b,c=p[f].transpose(1,0,2)
            n=np.cross(b-a,c-a)
            assert np.linalg.norm(n,axis=1).min()>1e-9
            role=str(dat['role'])
            if role in ['road','ground','decal']:assert n[:,2].min()>0
            s,t=local(*p.T[:2])
            height=p[:,2]
            if role=='decal':
                assert abs(height-d.height(s,t)-.015).max()<1.e-6
                assert (t>curb(s,-1)).all() and (t<curb(s,1)).all()
                pixels=np.rint(np.column_stack([s*20,215.-20*t])*16).astype(np.int32)
                for tri in pixels[f]:cv2.fillConvexPoly(overlay,tri,255,shift=4)
            nt+=len(f)
            nb+=len(p)
    stats['vertices']=nb
    stats['triangles']=nt
    if photo is not None:
        source=photo[385:815,500:500+cols].copy()
        out=source.copy()
        idx=overlay>0
        out[idx]=[30,60,220]
        out=cv2.addWeighted(out,.68,source,.32,0)
        pair=cv2.vconcat([source,out])
        cv2.imwrite(str(CACHE/'controle-peinture.jpg'),pair,[cv2.IMWRITE_JPEG_QUALITY,96])
        cv2.imwrite(str(CACHE/'controle-mini.jpg'),cv2.resize(pair,(1970,412),interpolation=cv2.INTER_AREA))
        ink=cv2.erode(overlay,np.ones((3,3),np.uint8))>0
        observed=cv2.cvtColor(source,cv2.COLOR_BGR2GRAY)>145
        stats['marquage_points_clairs_pct']=float(np.round(100*np.mean(observed[ink]),2))
    import verification
    stats.update(verification.review())
    (CACHE/'controle.json').write_text(json.dumps(stats,indent=2),encoding='utf-8')
    print(json.dumps(stats,indent=2))
    return stats

if __name__=='__main__':audit()

