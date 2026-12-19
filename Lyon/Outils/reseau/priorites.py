"""Liste géolocalisée des vérifications prioritaires et comparaison des sens PVO / IGN."""
from collections import Counter
import json
import numpy as np
from collecte import C,save
from geometrie import axe,proprietes
from rapprocher import appariements
from profils import ORIGINES
from couverture import csv_local
from navigation import segments

def priorites():
    a=axe()
    props=proprietes()
    pvo=appariements()
    with np.load(C/'profils-finaux.npz') as data:
        z=data['z'];obs=data['obs'];src=data['src'];adjust=data['franchissement']
    dz=abs(z-obs)
    conflicts=[]
    review=[]
    internal=Counter()
    absent=Counter()
    with (C/'reseau.json').open('rb') as f:
        for i,(_,r) in enumerate(segments(f)):
            p=props[i]
            b,t=a['bounds'][i:i+2]
            if r.get('direction_conflict'):
                v=pvo[i]
                local=v['direction']
                sense='Double sens' if local=='Double' else ('Sens direct' if (local=='Conforme')==v['aligned'] else 'Sens inverse')
                origin='Sens direct' if r['oneway'] else 'Double sens'
                conflicts.append(dict(id=r['id'],nom=r['name'],code_pvo=v['code'],sens_export=origin,
                    sens_pvo_dans_export=sense,dist_axes_m=v['dist'],nom_concordant=v['name_match'],
                    est_m=float(a['xy'][(t+b)//2,0]),nord_m=float(a['xy'][(t+b)//2,1])))
            if not r['main']:absent[r['kind']]+=1
            if r.get('external'):continue
            local=dz[b:t]
            gap=float(local.max())
            if r.get('z_review') or gap>5.:
                j=int(b+np.argmax(local))
                internal[r['kind']]+=1
                review.append(dict(id=r['id'],nom=r['name'],classe=r['kind'],niveau=r['level'],
                      est_m=float(a['xy'][j,0]),nord_m=float(a['xy'][j,1]),
                      z_profil_m=round(float(z[j]),3),z_appui_m=round(float(obs[j]),3),
                      ecart_appui_m=round(gap,3),source=ORIGINES[int(src[j])],
                      correction_croisement_max_m=round(float(abs(adjust[b:t]).max()),3),
                      a_revoir=bool(r.get('z_review'))))
    review.sort(key=lambda r:r['ecart_appui_m'],reverse=True)
    csv_local('controle-profils.csv',review)
    csv_local('desaccords-sens.csv',conflicts)
    save(C/'controle-profils.geojson',dict(type='FeatureCollection',
          crs=dict(type='name',properties=dict(name='urn:ogc:def:crs:EPSG::2154')),
          features=[dict(type='Feature',properties=r,geometry=dict(type='Point',coordinates=[r['est_m'],r['nord_m'],r['z_profil_m']])) for r in review]))
    summary=dict(interior_review=len(review),by_class=dict(internal),outside_main=dict(absent),directions_conflicting=len(conflicts),
                 distance_over_5m=sum(r['ecart_appui_m']>5. for r in review),
                 distance_over_10m=sum(r['ecart_appui_m']>10. for r in review))
    save(C/'priorites.json',summary)
    print(summary)
if __name__=='__main__':priorites()

