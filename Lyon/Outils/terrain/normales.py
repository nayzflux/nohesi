"""Normales de sommet pondérées par angle, partagées entre tous les niveaux de détail."""
import hashlib
import io
import json
from pathlib import Path
import numpy as np

from construire import write, save
from relief import CACHE,INDEX,MESHES
OUTPUT=CACHE/'normales'

def dot(x,y):
    return np.einsum('ij,ij->i',x,y)

def normalize(n):
    length=np.sqrt(dot(n,n))
    if not (np.isfinite(length).all() and (length>1e-10).all() and (n[:,2]>0).all()):
        raise ValueError('Vecteur nul ou normale inversée')
    return n/length[:,None]

def accumulate(vertices,faces):
    a,b,c=vertices[faces].transpose(1,0,2)
    ab=b-a
    ac=c-a
    bc=c-b
    normal=np.cross(ab,ac)
    length=np.sqrt(dot(normal,normal))
    unit=normal/length[:,None]
    # Pondération angulaire. Les éventails étroits de transition 5 m → 1 m
    # n'influencent ainsi pas plus la normale qu'une face couvrant le même angle.
    angle_a=np.arctan2(length,dot(ab,ac))
    angle_b=np.arctan2(length,-dot(ab,bc))
    angle_c=np.pi-angle_a-angle_b
    total=np.zeros((len(vertices),3),'float64')
    for corner,angle in zip(faces.T,[angle_a,angle_b,angle_c]):
        for i in range(3):
            total[:,i]+=np.bincount(corner,weights=angle*unit[:,i],minlength=len(vertices))
    return total

def encode(normal):
    return np.rint(normal*127).astype('int8')

def key(xy):
    if (xy[:,0]<830000).any() or (xy[:,1]<6495000).any() or (xy[:,1]>=6495000+65536).any():
        raise ValueError('Hors emprise de numérotation des bords')
    return ((xy[:,0].astype('int64')-830000)<<16)+(xy[:,1].astype('int64')-6495000)

def build():
    OUTPUT.mkdir(parents=True,exist_ok=True)
    index=json.loads(INDEX.read_bytes())
    if not index['complete']:
        raise RuntimeError('La réconciliation des normales nécessite toutes les dalles.')
    rows=index['tiles']
    payload=[]
    keys=[]
    seam_values=[]
    offsets=[0]
    for i,rec in enumerate(rows):
        mesh=MESHES/(rec['id']+'.npz')
        with np.load(mesh,allow_pickle=False) as ds:
            v,f=ds['vertices'],ds['faces']
        n=accumulate(v,f)
        x,y,x1,y1=rec['bbox']
        edge=np.flatnonzero((v[:,0]==x)|(v[:,1]==y)|(v[:,0]==x1)|(v[:,1]==y1)).astype('int32')
        if len(edge)!=4*(x1-x):
            raise ValueError('Pas de bord incompatible')
        payload.append((rec['id'],edge,encode(normalize(n))))
        keys.append(key(v[edge,:2]))
        seam_values.append(n[edge])
        offsets.append(offsets[-1]+len(edge))
        if i%100==99:
            print(i+1,'dalles accumulées',flush=True)
    keys=np.concatenate(keys)
    seam_values=np.vstack(seam_values)
    unique,inverse,counts=np.unique(keys,return_inverse=True,return_counts=True)
    averaged=np.column_stack([np.bincount(inverse,weights=v) for v in seam_values.T])
    unit=normalize(averaged)
    difference=np.rad2deg(np.arccos(np.clip(dot(normalize(seam_values),unit[inverse]),-1,1)))
    shared=difference[counts[inverse]>1]
    normal_table=encode(unit)
    listing=[]
    for i,(name,edge,packed) in enumerate(payload):
        refs=inverse[offsets[i]:offsets[i+1]]
        packed[edge]=normal_table[refs]
        blob=io.BytesIO()
        np.save(blob,packed,allow_pickle=False)
        path=OUTPUT/(name+'.npy')
        if not path.exists() or path.read_bytes()!=blob.getvalue():
            write(path,blob.getvalue())
        # Relire chaque cache et comparer bit à bit à la normale globale commune.
        reloaded=np.load(path,allow_pickle=False)
        if not (np.array_equal(reloaded,packed) and np.array_equal(reloaded[edge],normal_table[refs])):
            raise ValueError(f'Raccord lumineux incohérent {name}')
        listing.append(dict(id=name,bytes=path.stat().st_size,sha256=hashlib.sha256(blob.getvalue()).hexdigest()))
    report=dict(count=len(listing),dtype='int8',decode='normalize(float3(value)/127)',
                axes='East North Height',weights='angle',bytes=sum(r['bytes'] for r in listing),
                shared_positions=int((counts>1).sum()),edge_nodes=int(len(keys)),max_seam_difference=0,
                max_angle_change_deg=float(np.max(shared)),p95_angle_change_deg=float(np.percentile(shared,95)))
    print(json.dumps(report,indent=2),flush=True)
    save(CACHE/'normales.json',dict(report,tiles=listing))

if __name__=='__main__':
    build()
