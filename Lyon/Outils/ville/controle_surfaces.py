"""Inventaire local des faces superposées du secteur pilote, sans modification de la ville."""
import json
from collections import Counter
import numpy as np
from repere import GAME,ROOT,readmesh

def lignes():
    for couche in ('pont','rhone','voirie','facades','hotel','mobilier','terrain','axes','bati','courmont','mutualite'):
        for lot in json.loads((GAME/(couche+'.json')).read_text(encoding='utf-8-sig'))['lots']:
            x,y,z,X,Y,Z=lot['b']
            if x<833 and y<440 and X>-580 and Y>-535:yield lot

def analyser():
    """Tolérance d'un millimètre et test de l'orientation. Les doubles faces opposées restent permises."""
    fichiers=[]
    clefs=[]
    ids=[]
    aires=[]
    for i,lot in enumerate(lignes()):
        fichiers.append(lot['f'])
        v,t,_=readmesh(GAME/lot['f'])
        xy=v['pos']
        centres=xy[t].mean(axis=1)
        garder=(centres[:,0]>-580)&(centres[:,0]<833)&(centres[:,1]>-535)&(centres[:,1]<440)
        t=t[garder]
        if len(t)==0:continue
        pos=np.rint(xy*1000.).astype(np.int64)
        points=(pos[:,0]<<42)+(pos[:,1]<<21)+pos[:,2]
        triangles=points[t]
        debut=np.argmin(triangles,axis=1)
        canonique=triangles[np.arange(len(t))[:,None],(debut[:,None]+[0,1,2])%3]
        coins=xy[t].astype('f8')
        aires.append(np.linalg.norm(np.cross(coins[:,1]-coins[:,0],coins[:,2]-coins[:,0]),axis=1)*.5)
        clefs.append(np.ascontiguousarray(canonique).view('V24').reshape(-1))
        ids.append(np.full(len(t),i,np.int32))
    faces=np.concatenate(clefs)
    origine=np.concatenate(ids)
    ordre=faces.argsort(kind='stable')
    paires=np.flatnonzero(faces[ordre[1:]]==faces[ordre[:-1]])
    aires=np.concatenate(aires)
    prix=aires[ordre[paires]]
    comptes=Counter((fichiers[a],fichiers[b]) for a,b in zip(origine[ordre[paires]],origine[ordre[paires+1]]))
    stats=dict(fichiers=len(fichiers),triangles=len(faces),doublons=len(paires),surface_m2=float(prix.sum()),majeurs=int((prix>.001).sum()),detail=[dict(a=a,b=b,n=n) for (a,b),n in comptes.most_common()])
    print(len(fichiers),'lots',len(faces),'triangles',len(paires),'coïncidences orientées')
    print('Surface totale',stats['surface_m2'],'m², faces > 10 cm²',stats['majeurs'])
    for j in np.argsort(-prix)[:3]:
        a,b=ordre[paires[j]],ordre[paires[j]+1]
        print('Plus étendue',fichiers[origine[a]],fichiers[origine[b]],round(prix[j],5))
    for ligne in stats['detail'][:12]:print(*ligne.values())
    (ROOT/'Cache/ville/controle-surfaces.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False),encoding='utf-8')
if __name__=='__main__':analyser()
