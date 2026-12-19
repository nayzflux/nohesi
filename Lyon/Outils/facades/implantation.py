"""Emprises de remplacement et cotes NGF. EPSG:2154 sans décalage d'origine."""
import json
from pathlib import Path
import numpy as np
import rasterio, shapely as sh
from shapely.geometry import mapping
from batie import index, footprint, CACHE, ROOT
from reperes import wallset

def emprises(walls, buildings,output=True,original=None):
    ids=sorted({w['id'] for w in walls.values()})
    assert not {'69382AL5'}.intersection(ids)
    fc=dict(type='FeatureCollection',name='facades',
            crs=dict(type='name',properties=dict(name='EPSG:2154')),features=[])
    for id_ in ids:
        b=buildings[id_]
        fitted=footprint(b)
        poly=fitted if original is None else sh.union(fitted,footprint(original[id_]),grid_size=.0001)
        assert sh.is_valid(poly) and not poly.is_empty
        z=np.concatenate([np.asarray(gr[0])[:,2] for gr in b['Roof']])
        props=dict(id=id_,adresse=b['addr'],exterieur_m2=round(poly.area,3),bati_ajuste_m2=round(fitted.area,3),
            tags=[tag for tag,w in walls.items() if w['id']==id_],
            toit_min=round(float(min(z)),3),toit_max=round(float(max(z)),3),
            source='Métropole de Lyon – BATI 2018 et PCRS – Licence Ouverte 2.0')
        fc['features'].append(dict(type='Feature',properties=props,geometry=mapping(poly)))
    if output:
        CACHE.mkdir(parents=True,exist_ok=True)
        dst=CACHE/'masque.geojson'
        interim=dst.with_suffix('.tmp')
        interim.write_text(json.dumps(fc,ensure_ascii=False),encoding='utf-8')
        interim.replace(dst)
    return fc

class Sol:
    def __init__(self,path=None):
        with rasterio.open(path or ROOT/'Cache/releves/sol.tif') as ds:
            assert ds.crs.to_epsg()==2154
            self.val=ds.read(1); self.xy=~ds.transform
    def __call__(self,xy):
        p=np.array(xy)
        x,y=self.xy*(p[...,0],p[...,1])
        i,j=np.floor(x).astype('i'),np.floor(y).astype('i')
        if np.any((i<0)|(i>=self.val.shape[1])|(j<0)|(j>=self.val.shape[0])):
            raise ValueError('Hors couverture du MNT')
        return self.val[j,i].astype(float)
    def profil(self,w,dist=.80):
        n=max(11,round(w['length']*2)+1)
        px=w['left']+np.linspace(.025,.975,n)[:,None]*(w['right']-w['left'])
        z=self(px+w['normal']*dist)
        if not np.all((z>=140)&(z<200)):raise ValueError((w['key'],z))
        return z

if __name__=='__main__':
    from recaler import aligned,FACES,SECONDAIRES
    data=index();fit,walls=aligned(data,wallset(data,{**FACES,**SECONDAIRES}))
    fc=emprises(walls,fit,original=data)
    print(len(fc['features']),"bâtiments,",sum(f['properties']['exterieur_m2'] for f in fc['features']),"m²")
