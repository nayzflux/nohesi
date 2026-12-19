"""Contraintes locales d'altitude FPC, centre d'échanges de Perrache.
Les identifiants sont ceux des observations, pas des valeurs inventées.
La toiture du centre (proche de 186,50 m) fausse ici le MNT routier.
"""
from collecte import load,save,C
import numpy as np

# Fin de la clé IGN -> identifiants des cotes FPC au début et à la fin de la voie orientée.
# Sélection manuelle dans les strates de sol, validée par la proximité XY et le niveau du passage.
APPUIS={
    '0013612927':(209603,257519),    # Trémie 1
    '0013613006':(65869,248420),     # Trémie 2 (cote au portail voisin, le sondage haut vise l'étage)
    '0013612992':(194302,194300),    # Trémie 3
    '0013613080':(45727,186214),     # Trémie 4
    '0013613076':(40366,643581),     # Trémie 5
    '0013613119':(276041,144872),    # Trémie 6
    '0013613089':(631517,183784),    # Trémie 7
    '0221675247':(90112,90101),      # Interconnexion haute côté Rhône
    '0335322624':(647256,90112),
    '0335322625':(90112,242923),
    '2488816712':(242923,242925),
    '0013612962':(239798,638694),
    '0013612921':(638694,196921),
    '0013613103':(132442,132444),    # Rampes côté Saône
    '2245033495':(189043,189041),
    '2488816711':(132444,189043),
}

def appuyer(a,props,z,src):
    points=load('fpc_perrache')['features']
    anchors={f['properties']['gid']:np.array([*f['geometry']['coordinates'][:2],f['properties']['altitude']])
             for f in points}
    b=a['bounds']
    details=[]
    for i,p in enumerate(props):
        key=p['cleabs'][-10:]
        if key not in APPUIS:continue
        begin,end=b[i:i+2]
        sl=slice(begin,end)
        ids=APPUIS[key]
        xyz=np.array([anchors[k] for k in ids])
        offset=np.linalg.norm(xyz[:,:2]-a['xy'][[begin,end-1]],axis=1)
        if max(offset)>11. or np.any((xyz[:,2]<150)|(xyz[:,2]>180)):
            raise ValueError('Revoir les points FPC de Perrache '+p['cleabs'])
        s=np.r_[0,np.cumsum(a['ds'][begin:end-1])]
        z[sl]=np.interp(s,[0,s[-1]],xyz[:,2])
        src[sl]=8
        src[[begin,end-1]]=9
        details.append(dict(id=p['cleabs'],gid=list(ids),distance_m=offset.round(3).tolist(),z=xyz[:,2].tolist()))
    if len(details)!=len(APPUIS):raise RuntimeError('Identifiants IGN à revoir à Perrache')
    save(C/'appuis-perrache.json',details)

