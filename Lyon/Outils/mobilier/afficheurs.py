"""Repères d'affichage liés au relevé LPA et contrôle de sa validité.

Le rectangle est mesuré dans le maillage final par transformation affine des
UV, pour rester aligné même si les panneaux ou leur atlas sont déplacés.
Aucune disponibilité n'est gravée dans les textures.
"""
import json,math,time
import numpy as np
from sources import R,C,sha,dump
PARKS=[
    ('P-Ville-0','Fosse aux Ours','720','LPA0751','P15'),
    ('P-Ville-1','Antonin Poncet','731','LPA0724','P13')]
def rectangle(q,region):
    x,y,w,h=region
    uv=(q['uv'].astype('float64')-[x,y])/[w,h]
    mask=((uv>=-.00001)&(uv<=1.00001)).all(axis=1)
    if mask.sum()<4:raise ValueError('Surface de panneau introuvable')
    pts=q['vertices'][mask]
    st=uv[mask]
    origin=pts.mean(axis=0)
    affine=np.linalg.lstsq(np.c_[st,np.ones(len(st))],pts-origin,rcond=None)[0]
    if np.max(np.abs(np.c_[st,np.ones(len(st))]@affine+origin-pts))>.0005:
        raise ValueError('Surface de panneau non plane')
    u=affine[0]/np.linalg.norm(affine[0]);v=-affine[1]/np.linalg.norm(affine[1])
    normal=np.cross(u,v)
    if abs(v[2]-1)>.0005:raise ValueError('Inclinaison inattendue')
    # Insertion à 5 mm devant la peinture, avec une marge de trois pixels.
    def pixel(a,b):
        return np.array([a/780,b/192,1])@affine+origin+.005*normal
    corners=np.array([pixel(a,b) for a,b in [(127,96),(639,96),(639,155),(127,155)]])
    width,height=[float(np.linalg.norm(corners[i]-corners[0]))for i in [1,3]]
    if not (1.30<width<1.34 and .145<height<.155):raise ValueError('Taille de panneau inattendue')
    return dict(center=corners.mean(0).tolist(),normal=normal.tolist(),right=u.tolist(),up=v.tolist(),
                width_m=width,height_m=height,corners_tl_tr_br_bl=corners.tolist())
def export():
    path=C/'meshes'/'mo_decor_paint_mobilier_guillotiere.npz'
    atlas=json.loads((C/'atlas.json').read_bytes())['positions']
    with np.load(path,allow_pickle=False)as data:
        q={k:data[k]for k in ('vertices','uv')}
    items=[]
    for key,name,idx,operator_id,parking_id in PARKS:
        frame=rectangle(q,atlas[key])
        items.append(dict(key=key,name=name,source='lpa',id=idx,operator_id=operator_id,parking_id=parking_id,**frame))
    record=dict(schema='lyon.mobilier.afficheurs.v1',crs='EPSG:2154',z='IGN69',mesh=path.name,
        mesh_sha256=sha(path.read_bytes()),input_schema='lyon.direct.v1',collection='parking',
        fallback='vide',displays=items)
    dump(C/'afficheurs.json',record)
    return record
def status(row,now):
    """Exemple pour le client. Chaîne vide si donnée absente, périmée ou incohérente."""
    def number(v):return type(v)in(float,int) and math.isfinite(v)
    obs,exp=row.get('observed_unix'),row.get('expires_unix')
    if row.get('fresh') is not True or not(number(obs) and number(exp) and obs<=now<exp):return ''
    if row.get('closed') is True:return 'FERMÉ'
    if row.get('closed') is not False or row.get('capacity_conflict') is not False:return ''
    qty=row.get('available');max_qty=row.get('capacity')
    if not (number(qty)and number(max_qty)and 0<=qty<=max_qty and int(qty)==qty):return ''
    return str(int(qty))+' PLACES'if qty>1 else '1 PLACE'if qty else 'COMPLET'
def sample(record,snapshot,now):
    result={}
    if snapshot.get('schema')!=record['input_schema']:raise ValueError('Schéma de relevés incompatible')
    for panel in record['displays']:
        hits=[r for r in snapshot.get(record['collection'],[])
              if all(r.get(k)==panel[k]for k in ['source','id','operator_id','parking_id'])]
        result[panel['name']]=status(hits[0],now)if len(hits)==1 else ''
    return result
def test():
    row=dict(fresh=True,capacity=32,capacity_conflict=False,closed=False,
             observed_unix=100,expires_unix=160,available=0)
    assert status(row,99)==''
    assert status(row,100)=='COMPLET'
    assert status(row,160)==''
    assert status(dict(row,available=1),120)=='1 PLACE'
    assert status(dict(row,available=27),120)=='27 PLACES'
    assert status(dict(row,available=33),120)==''
    assert status(dict(row,closed=True),120)=='FERMÉ'
    for k,v in [('fresh',False),('available',None),('available',-2),('available',1.25),('capacity_conflict',True)]:
        assert status(dict(row,**{k:v}),120)==''
if __name__=='__main__':
    test()
    record=export()
    snapshot=R/'Cache'/'direct'/'instantane.json'
    if snapshot.exists():print(sample(record,json.loads(snapshot.read_bytes()),time.time()))
    print('Rectangles calculés et validité testée.')
