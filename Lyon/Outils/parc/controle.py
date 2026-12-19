"""Vérification des fichiers binaires relus indépendamment du générateur."""
import json
from pathlib import Path
import numpy as np

MATERIALS={'metal','blackmetal','rubber','plastic','glass','fabric','light','redlight','screen','carpaint','driver'}
ROOT=Path(__file__).resolve().parents[2]/'Cache'/'parc'

def check(folder,desc):
    v_all=[];w_all=[];sizes={};invalid={};flipped={};area={}
    for path in sorted(folder.glob('*.npz')):
        with np.load(path,allow_pickle=False) as pack:
            mat=str(pack['material']); assert mat==path.stem and mat in MATERIALS
            assert str(pack['role'])=='decor'
            v,f,c,n=(pack[k] for k in ('vertices','faces','color','normals'))
            assert v.ndim==2 and f.ndim==2 and v.shape[1]==f.shape[1]==3
            assert v.shape==c.shape==n.shape
            assert v.dtype==np.float64 and f.dtype==np.int32 and c.dtype==np.uint8
            assert np.isfinite(v).all() and np.isfinite(n).all()
            assert f.min()==0 and f.max()==len(v)-1
            if mat=='carpaint': assert (c==255).all()
            w=pack['roue']
            assert w.shape==(len(v),) and w.dtype==np.uint8 and w.max()<=4
            assert np.all(w[f]==w[f[:,0],None]), 'triangle partagé avec une pièce mobile'
            w_all.append(w)
            tri=v[f]
            cr=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            surf=np.linalg.norm(cr,axis=1)
            assert surf.min()>1e-10
            invalid[mat]=int((np.abs(np.linalg.norm(n,axis=1)-1)>1.e-4).sum())
            flipped[mat]=int(((cr*n[f].mean(axis=1)).sum(axis=1)<=0).sum())
            v_all.append(v)
            sizes[mat]=len(f)
            area[mat]=round(float(surf.sum()*.5),5)
    assert 'glass' in sizes and 'driver' in sizes
    assert ('carpaint' in sizes) != desc['bus']
    verts=np.concatenate(v_all)
    lo,hi=verts.min(axis=0),verts.max(axis=0)
    assert np.abs((hi+lo)[:2]).max()<1.e-7 and abs(lo[2])<1.e-7
    assert np.allclose(hi-lo,[desc[k] for k in ['longueur','largeur','hauteur']],atol=1.e-5)
    check_axes=verts[verts[:,2]<1.e-5]
    assert len(set((np.sign(x),np.sign(y)) for x,y,z in check_axes))==4
    assert not any(invalid.values()) and not any(flipped.values())
    assert sum(sizes.values())<15000
    wheel_ids=np.concatenate(w_all)
    contacts=[]
    assert len(desc['pivots_roues_m'])==4
    for i,origin in enumerate(desc['pivots_roues_m'],1):
        xyz=verts[wheel_ids==i]
        rel=xyz-np.asarray(origin)
        radius=np.hypot(rel[:,0],rel[:,2])
        assert abs(radius.max()-desc['rayon_roue'])<.001
        assert abs(xyz[:,2].min())<1.e-5
        assert np.all(xyz[:,1]*(1 if i%2 else -1)>0)
        assert np.all(xyz[:,0]*(-1 if i<=2 else 1)>0)
        contacts.append(len(xyz))
    return dict(sommets_par_roue=contacts,triangles=sum(sizes.values()),sommets=len(verts),triangles_par_matiere=sizes,
                surface_par_matiere_m2=area,normales_invalides={k:v for k,v in invalid.items() if v},
                normales_inversees={k:v for k,v in flipped.items() if v},appuis_au_sol=4)

def validate(root=ROOT):
    data=json.loads((root/'parc.json').read_text(encoding='utf-8'))
    assert {q['id'] for q in data}=={'citadine','suv','break','utilitaire','bus'} and len(data)==5
    checks={q['id']:check(root/'modeles'/q['id'],q) for q in data}
    assert checks==json.loads((root/'controle.json').read_text(encoding='utf-8'))
    for model,d in checks.items():
        print(model,d['triangles'],'triangles',d['sommets'],'sommets',
              'normales invalides',d['normales_invalides'],'inversées',d['normales_inversees'])
    return checks

if __name__=='__main__': validate()
