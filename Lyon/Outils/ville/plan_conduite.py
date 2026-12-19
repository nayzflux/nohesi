"""Extrait le plan vectoriel servant au HUD. Données IGN et Métropole déjà traitées."""
from pathlib import Path
import json,struct
from pyogrio.raw import read
import shapely as sh
import numpy as np
from repere import GAME,ROOT,ue,publier
base=ROOT/'Cache'
def lire(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))
def ilots():
    """Regrouper les emprises contiguës du centre tout en préservant les grandes cours."""
    chemin=base/'bati/empreintes.gpkg'
    if not chemin.exists():
        print('Emprises absentes. Le plan affichera seulement les voies et les cours d’eau.')
        return np.empty((0,6),'<f4')
    _,_,geom,_=read(chemin,layer='batiments',columns=[],bbox=(841000,6517000,845000,6521000))
    formes=sh.from_wkb(geom)
    formes=sh.make_valid(formes[sh.area(formes)>35])
    ilots=sh.union_all(sh.buffer(sh.simplify(formes,.85),1.90,quad_segs=1,join_style='mitre'),grid_size=.20)
    ilots=sh.simplify(sh.buffer(ilots,-2.05,quad_segs=1,join_style='mitre'),2.1)
    parties=sh.get_parts(ilots)
    tri=sh.get_parts(sh.constrained_delaunay_triangles(parties[sh.area(parties)>100]))
    xy=sh.get_coordinates(tri).reshape(-1,4,2)[:,:3]
    return np.asarray((xy-[843000,6519000])*[1,-1],'<f4').reshape(-1,6)

def compiler():
    sources=lire(base/'reseau/reseau.json')['roads']
    noms={'':0}
    out=bytearray()
    for r in sources:
        nom=r['name'] or ''
        if nom not in noms:noms[nom]=len(noms)
        xy=ue(r['points'])
        if len(xy)<2:continue
        pts=np.asarray(sh.simplify(sh.LineString(xy),.60,preserve_topology=False).coords)
        ic=int(r.get('importance') or 6)
        style=0 if r['tunnel'] else 3 if ic<=2 else 2 if ic==3 or r['width']>=6 or r['bridge'] else 1
        for a,b in zip(pts,pts[1:]):
            if np.linalg.norm(a-b)<.05:continue
            out.extend(struct.pack('<6fIBBH',*a,*b,noms[nom],style,int(r.get('speed_kmh') or 0),int(r['bridge'])))
    assert len(out)%32==0
    eau=[];couches=[]
    for p in [*sorted((base/'eaux/masques').glob('*.geojson')),base/'rhone/masque-eau.geojson']:
        for f in lire(p)['features']:
            g=sh.geometry.shape(f['geometry'])
            if g.area>180:couches.append(sh.simplify(g,1.8))
    # Les raccords découpés à l'échelle de la carte se confondent sous les rues.
    for c in sh.get_parts(sh.union_all(couches,grid_size=.1)):
        if c.geom_type!='Polygon' or c.area<240:continue
        for p in sh.get_parts(sh.constrained_delaunay_triangles(c)):
            pts=np.asarray(p.exterior.coords)[:3,:2]
            eau.append((pts-[843000,6519000])*[1,-1])
    et=np.asarray(eau,'<f4').reshape(-1,6)
    texte='\n'.join(noms).encode('utf-8')
    bt=ilots()
    data=struct.pack('<4sIIII',b'PLN2',len(out)//32,len(et),len(texte),len(bt))+out+et.tobytes()+bt.tobytes()+texte
    assert len(data)==20+len(out)+(len(et)+len(bt))*24+len(texte)
    p=GAME/'plan.pln';tmp=p.with_suffix('.partial');tmp.write_bytes(data);publier(tmp,p)
    print(f'{len(noms)} noms, {len(out)//32} sections, {len(et)} triangles eau, {len(bt)} triangles bâti, {len(data)/1e6:.2f} Mo')
if __name__=='__main__':compiler()
