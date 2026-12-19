"""Conventions partagées des relevés. Unités en mètres, X Est, Y Nord."""
from pathlib import Path
import math
import os
import json
import hashlib
from pyproj import Transformer

RACINE=Path(__file__).resolve().parents[2]
DONNEES=RACINE/"Donnees"/"releves"
CACHE=RACINE/"Cache"/"releves"
ZONE=(842350,6518650,843650,6519550)
CC46=3946
L93=2154
ALLER=Transformer.from_crs(CC46,L93,always_xy=True)
RETOUR=Transformer.from_crs(L93,CC46,always_xy=True)
AUTEUR="Métropole de Lyon / CRAIG, Licence Ouverte 2.0"
SOURCES={"nuage":"nuage-de-points-lidar-2023-de-la-metropole-de-lyon",
         "dalles":"dalles-dorthophotographie-2023-de-la-metropole-de-lyon"}

def secteur(zone):
    e,s,w,n=zone
    if not (800000<e<w<900000 and 6450000<s<n<6600000):
        raise ValueError(f"Vérifier l’emprise lyonnaise EPSG:2154 {zone}")
    if max(w-e,n-s)>2400 or (w-e)*(n-s)>2_000_000:
        raise ValueError("Découper le lot en secteurs de 2 km² au plus et 2,4 km de côté.")
    return e,s,w,n

def dossier(zone):
    cc=secteur(zone)
    path=CACHE if cc==ZONE else CACHE/("_".join(map(str,cc)))
    path.mkdir(exist_ok=True,parents=True)
    return path

def grille(zone):
    """Coordonnées CC46 du coin inférieur gauche. Les en-têtes font foi, pas les polygones d'index."""
    a,b,c,d=RETOUR.transform_bounds(*secteur(zone),densify_pts=21)
    out=[(i,j) for i in range(math.floor((a-0.1)/500)*5,math.ceil((c+0.1)/500)*5,5)
         for j in range(math.floor((b-0.1)/500)*5,math.ceil((d+0.1)/500)*5,5)]
    return sorted(out,key=lambda ij: abs(100*ij[0]+250-(a+c)/2)+abs(100*ij[1]+250-(b+d)/2))

def fichier(kind,ij):
    return DONNEES/(f"{ij[0]}_{ij[1]}"+{"nuage":".laz","dalles":"_5cm_CC46.tif"}[kind])

def somme(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def sauvegarder(path,d):
    tmp=path.with_name(f"{path.name}.{os.getpid()}.part")
    tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    tmp.replace(path)

def source(kind):
    return f"https://www.data.gouv.fr/datasets/{SOURCES[kind]}"

def lire(path):
    return json.loads(path.read_text(encoding='utf-8'))
