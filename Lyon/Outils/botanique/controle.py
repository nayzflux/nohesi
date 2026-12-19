"""Contrôle du paquet et des changements de couverture aux trois distances de détail."""
from __future__ import annotations

import argparse
import hashlib
import sys
import json
import math
from pathlib import Path
import tempfile

import cv2
import numpy as np

from geometrie import CACHE, DOSSIERS, TOUR, axe, HAUT
from modeles import TYPES, verifier, publier

cv2.setNumThreads(1)

def donnees(path):
    with np.load(path,allow_pickle=False) as d:
        return {k:d[k] for k in d.files}

def quantification(a):
    p=a['vertices'].astype('f4')
    idt=a['faces']
    n=np.rint(a['normals']*127).astype('i1').astype('f4')/127.
    # ENU vers l'UE par réflexion de Y. Les faces de l'UE sont horaires vers l'extérieur.
    p[:,1]*=-1.
    n[:,1]*=-1.
    a,b,c=p[idt].transpose(1,0,2)
    nf=np.cross(c-a,b-a)
    area=np.linalg.norm(nf,axis=1)
    dp=np.sum(nf*n[idt].mean(axis=1),axis=1)
    assert np.min(dp)>0
    arcs=np.concatenate([idt[:,[0,1]],idt[:,[1,2]],idt[:,[2,0]]])
    assert len(arcs)==len(np.unique(arcs,axis=0))
    _,count=np.unique(np.sort(arcs,axis=1),axis=0,return_counts=True)
    assert count.max()<=2
    return dict(min_dot_gpu=round(float(np.min(dp/area)),6),
                boundary_edges=int((count==1).sum()),closed_edges=int((count==2).sum()))

def projection(lods,azimuth,elevation):
    droite=axe(azimuth)
    haut=HAUT*math.cos(elevation)+axe(azimuth+math.pi/2)*math.sin(elevation)
    mat=np.column_stack([droite,haut])
    coords=[(s['vertices']@mat) for s in lods]
    tous=np.vstack(coords)
    origine=tous.min(0)
    facteur=1200./np.ptp(tous,axis=0).max()
    dimensions=(np.ptp(tous,axis=0)*facteur).astype(int)[::-1]+4
    aires=[]
    for mesh,q in zip(lods,coords):
        pix=np.rint((q-origine)*facteur+1.).astype('i4')
        z=np.zeros(dimensions,'u1')
        for tri in pix[mesh['faces']]:
            cv2.fillConvexPoly(z,tri,1)
        aires.append(int(z.sum())/(facteur*facteur))
    return np.array(aires)

def tester_vent(nom,m):
    """Simulation en centimètres du WPO de M_Botanique. Vérifie le poids nul et l'orientation."""
    amplitude={'herbe1':.48,'herbe2':2.35,'fleurs':.85,'arbuste':1.70}[nom]
    t=m['faces']
    depart=m['vertices']*[100.,-100.,100.]
    poids=m['uv'][:,1]**2
    assert np.all(poids[depart[:,2]<=0.]==0)
    def normales(v):
        a,b,c=v[t].transpose(1,0,2)
        return np.cross(b-a,c-a)
    max_deplacement=0.
    mini=1.
    min_cos=1.
    for i in range(24):
        temps=i*.371
        angle=math.radians(137.5*i)
        rotation=np.array([[math.cos(angle),math.sin(angle),0.],[-math.sin(angle),math.cos(angle),0.],[0.,0.,1.]])
        points=(depart@rotation)*(.78+(i%7)*.0615)
        xy=points[:,:2]+[1315*i-11767,-637*i+34001]
        p=xy@[.0043,.0021]
        q=xy@[.0024,-.014]
        w=.55+.38*np.sin(temps*1.35+p)+.17*np.sin(temps*3.4+q)+.073*np.sin(temps*5.1+q*2.7)
        delta=(poids*w*amplitude)[:,None]*[1.,.37,-.145]
        assert np.all(delta[depart[:,2]<=0.]==0)
        max_deplacement=max(max_deplacement,np.linalg.norm(delta,axis=1).max())
        n0=normales(points)
        n1=normales(points+delta)
        a0=np.linalg.norm(n0,axis=1)
        a1=np.linalg.norm(n1,axis=1)
        mini=min(mini,np.min(a1/a0))
        min_cos=min(min_cos,np.min(np.sum(n0*n1,axis=1)/(a0*a1)))
    assert mini>0 and min_cos>0
    return dict(samples=24,amplitude_cm=amplitude,max_displacement_cm=round(float(max_deplacement),5),
                min_area_ratio=round(float(mini),5),min_winding_cos=round(float(min_cos),5))

def analyse(nom,cache,temporaires):
    lods=[]
    infos=[]
    for k,d in enumerate(DOSSIERS):
        path=cache/d/nom/'vegetation.npz'
        obj=donnees(path)
        qa=verifier(obj)
        qg=quantification(obj)
        regen=publier(nom,k,temporaires)
        assert regen['sha256']==hashlib.sha256(path.read_bytes()).hexdigest()
        assert all(regen[c]==value for c,value in qa.items())
        lods.append(obj)
        infos.append({**qa,**qg,'wind':tester_vent(nom,obj)})
    aire=np.array([projection(lods,TOUR*i/8,math.radians(p)) for p in (4.,15.,36.,70.) for i in range(8)])
    rapport=aire/aire[:,0,None]
    q=np.quantile(rapport,[0,.1,.5,.9,1],axis=0).round(4)
    for k in range(3):
        infos[k].update(median_projected_area_m2=round(float(np.median(aire[:,k])),6),
                        coverage_relative_to_lod0=q[:,k].tolist())
    print(nom,'triangles',[l['triangles'] for l in infos],'couverture médiane',q[2],flush=True)
    return infos

def tester_codec(dossier):
    # L'assembleur et sa constante GAME sont chargés dans ce processus de test uniquement.
    # Aucun fichier de jeu n'est lu ou remplacé pour produire les paquets témoins.
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ville'))
    import assembler
    from repere import readmesh, colors8
    assembler.GAME=dossier
    stats={}
    for nom in TYPES:
        liste=[]
        for d in DOSSIERS:
            src=CACHE/d/nom/'vegetation.npz'
            raw=donnees(src)
            dest=dossier/d/nom/'plante.riv'
            lot=assembler.paquet('botanique',src,dest,model=nom)
            verts,faces,tex=readmesh(dest)
            assert lot['m']=='foliage' and lot['r']=='decor' and lot['id']==nom and not tex
            assert np.array_equal(faces,raw['faces'])
            assert np.array_equal(verts['uv'],raw['uv'])
            assert np.array_equal(verts['color'][:,:3],colors8(raw['color']))
            assert np.array_equal(verts['pos'],(raw['vertices']*[1.,-1.,1.]).astype('f4'))
            normales=verts['normal'][:,:3].astype('f4')/127.
            tangent=verts['tangent'][:,:3].astype('f4')/127.
            assert np.max(np.abs(normales-raw['normals']*[1.,-1.,1.]))<.004
            produit=np.einsum('ij,ij->i',normales,tangent)
            assert np.max(abs(produit))<.02 and np.linalg.norm(tangent,axis=1).min()>.99
            liste.append(dict(bytes=dest.stat().st_size,max_normal_tangent_dot=round(float(np.max(abs(produit))),6)))
        stats[nom]=liste
    return stats

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--codec',action='store_true',help='Vérifier aussi les paquets RIV2 avec le code de l’assembleur.')
    args=parser.parse_args()
    resultat=dict(orientations=32,elevations=[4,15,36,70],quantiles=[0,.1,.5,.9,1],models={})
    with tempfile.TemporaryDirectory(dir=CACHE,prefix='test-') as tmp:
        for nom in TYPES:
            resultat['models'][nom]=analyse(nom,CACHE,Path(tmp))
        if args.codec:resultat['RIV2']=tester_codec(Path(tmp)/'codec')
    resultat['sha256_reproducible']=True
    (CACHE/'controle.json').write_text(json.dumps(resultat,indent=2,ensure_ascii=False),encoding='utf-8')
    print("Géométrie, normales, topologie, repère UE et reproduction à l’octet près vérifiés.")

if __name__=='__main__':main()

