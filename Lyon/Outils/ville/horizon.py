"""LOD de la reconstruction. Exécution après assembler.py, sans connexion."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2, json, numpy as np
from repere import GAME, ROOT, save, readmesh, unit

def lots(layer):
    return json.loads((GAME/(layer+'.json')).read_bytes())['lots']

def produire(cle,niveau,points,faces,normales,sources,couleurs=None,uv=None,jpeg=b''):
    nom=f'horizon/{cle}_{niveau}.riv'
    if uv is None:uv=np.zeros((len(points),2),'f')
    save(GAME/nom,points,faces,uv,normales,couleurs,texture=jpeg,linear=True)
    b=np.r_[points.min(0),points.max(0)].tolist()
    ligne=dict(f=nom,m='terrain' if jpeg else 'silhouette',r='decor',g=cle,id=str(niveau),
               t=len(faces),v=len(points),b=b)
    if niveau==1:ligne['sources']=sources
    return ligne

def relief(item):
    chemin=Path(item['f'])
    cle=chemin.stem
    _,est,nord,cote=cle.split('_')
    cote=int(cote)
    pas={250:1,500:2,1000:5}[cote]
    n=cote//pas+1
    with np.load(ROOT/'Cache/terrain/meshes'/(cle+'.npz')) as archive:
        v=archive['vertices']
        n=1+int(cote/round(v[1,0]-v[0,0]))
        grille=v[:n*n].reshape(n,n,3)
    assert np.isclose(grille[-1,-1,0],int(est)+cote) and np.isclose(grille[-1,-1,1],int(nord)+cote)
    _,_,jpeg=readmesh(GAME/chemin)
    image=cv2.imdecode(np.frombuffer(jpeg,'u1'),cv2.IMREAD_REDUCED_COLOR_2)
    resultat=[]
    for niveau,p in [(1,10),(2,25)]:
        k=cote//p+1
        e=np.linspace(0,n-1,k).round().astype(int)
        pos=(grille[e[:,None],e]-[843000,6519000,160])*[1,-1,1]
        z=pos[:,:,2]
        gy,gx=np.gradient(z,p)
        normal=unit(np.stack([-gx,gy,np.ones_like(z)],-1)).reshape(-1,3)
        pos=pos.reshape(-1,3)
        uv=(pos[:,:2]-[int(est)-843000,6519000-int(nord)-cote])/cote
        indices=np.arange(k*k).reshape(k,k)
        a=indices[:-1,:-1].ravel()
        faces=np.vstack([np.c_[a,a+1,a+k],np.c_[a+k,a+1,a+k+1]])
        # Jupes aux raccords entre les échantillonnages indépendants.
        bord=np.r_[indices[0,:-1],indices[:-1,-1],indices[-1,:0:-1],indices[:0:-1,0]]
        bas=len(pos)+np.arange(len(bord))
        pos=np.vstack([pos,pos[bord]-[0,0,12]])
        uv=np.vstack([uv,uv[bord]])
        normal=np.vstack([normal,normal[bord]])
        faces=np.vstack([faces,np.c_[bord,bas,np.roll(bord,-1)],np.c_[np.roll(bord,-1),bas,np.roll(bas,-1)]])
        taille=(512 if niveau==1 else 128) if cote>=500 else (256 if niveau==1 else 64)
        pixels=cv2.resize(image,(taille,taille),interpolation=cv2.INTER_AREA)
        data=cv2.imencode('.jpg',pixels,[cv2.IMWRITE_JPEG_QUALITY,87])[1].tobytes()
        resultat.append(produire(cle,niveau,pos,faces,normal,[item['f']],uv=uv,jpeg=data))
    return resultat

def quartier(item):
    cle,sources=item
    sommets=[];faces=[];debut=0
    for fichier in sources:
        a,t,_=readmesh(GAME/fichier)
        sommets.append(a);faces.append(t+debut);debut+=len(a)
    a=np.concatenate(sommets);t=np.vstack(faces)
    xyz=a['pos'].astype(float)
    resultat=[]
    for niveau,pas in [(1,3.5),(2,9.)]:
        # Regrouper les arêtes proches sans écraser les tours ni séparer murs et toits.
        q=np.rint((xyz-xyz.min(0))/[pas,pas,pas*.72]).astype(np.int64)
        _,idx=np.unique((q[:,0]<<40)+(q[:,1]<<20)+q[:,2],return_inverse=True)
        poids=np.bincount(idx)
        pos=np.array([np.bincount(idx,c)/poids for c in xyz.T]).T
        tri=idx[t]
        v=pos[tri]
        norm=np.cross(v[:,2]-v[:,0],v[:,1]-v[:,0])
        ok=(norm*norm).sum(1)>0.05
        if not ok.any():
            if not resultat:return []
            break
        # Préserver des arêtes franches sur les volumes, occlusion plus marquée en pied de façade.
        tri=tri[ok]; norm=unit(norm[ok])
        teinte=a['color'][t[ok,0],:3].astype(float)
        facteur=np.where(norm[:,2]>.5,.88,.71)
        couleurs=np.repeat(teinte*facteur[:,None],3,axis=0).astype('u1')
        pts=pos[tri.ravel()]
        resultat.append(produire(cle,niveau,pts,np.arange(len(pts)).reshape(-1,3),
                         np.repeat(norm,3,axis=0),sources,couleurs))
    return resultat

def main():
    cv2.setNumThreads(1)
    groupes=defaultdict(list)
    for couche in ('bati','ajouts'):
        for ligne in lots(couche):
            e,n,_=Path(ligne['f']).stem.split('_')
            cle=f'B{int(e[1:])//500}_{int(n[1:])//500}'
            groupes[cle].append(ligne['f'])
    out=[]
    with ThreadPoolExecutor(5) as pool:
        for fonction,items in [(relief,lots('terrain')),(quartier,list(groupes.items()))]:
            for i,part in enumerate(pool.map(fonction,items)):
                out.extend(part)
                if i%200==0:print(fonction.__name__,i,len(items),flush=True)
    for niveau in ('1','2'):
        for m in ['terrain','silhouette']:
            a=[v for v in out if v['id']==niveau and v['m']==m]
            print(niveau,m,len(a),sum(v['t'] for v in a))
    (GAME/'horizon.json').write_text(json.dumps(dict(format='RIV2',couche='horizon',lots=out),separators=(',',':')),encoding='utf8')
if __name__=='__main__':main()
