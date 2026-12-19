"""Enveloppe de To-Lyon, de son hôtel et des volumes attenants, sans intérieurs."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import gzip, json, math
import numpy as np
from affine import Affine
import rasterio.features
from scipy import ndimage
import shapely as sh
import shapely.affinity
from enveloppe import Builder,edges
from citydata import CACHE,DATA,atomic_json
from prepare import save_features,feature
from comparer import TO_LYON

OUT=CACHE/'actualisations'/'to-lyon'
METAL=(36,40,44)
FRAME=(28,34,41)
GLASS=(47,65,84)
PARAPET=(50,54,60)

def footprints():
    records={}
    for path in (DATA/'ign').glob('batiment_843000_6519000_*.geojson.gz'):
        for f in json.loads(gzip.decompress(path.read_bytes()))['features']:
            key=f['properties']['cleabs']
            if key in TO_LYON:
                records[TO_LYON[key]]=sh.orient_polygons(sh.force_2d(sh.geometry.shape(f['geometry']))).geoms[0]
    if set(records)!=set(TO_LYON.values()):raise ValueError('Les quatre emprises BD TOPO sont requises')
    return records

def skin(b,a,c,z0,z1,floors,ground=False,fold=True):
    length=np.linalg.norm(c-a)
    if length<.1:return 0
    along=(c-a)/length
    normal=np.array((along[1],-along[0]))
    bays=max(1,round(length/(1.35 if not ground else 1.8)))
    width=length/bays
    depth=width*math.tan(math.radians(15)) if fold else 0
    step=(z1-z0)/floors
    # Une allège noire ferme en permanence l'enveloppe derrière les reflets.
    b.wall(a,c,z0,z1,'metal',FRAME)
    for k in range(floors):
        z=z0+step*k
        bot=z+(.20 if ground else .80)
        top=z+step-.11
        for i in range(bays):
            left=a+along*(width*i+.030)
            right=a+along*(width*(i+1)-.030)
            parity=(i+k)%2
            l=left+normal*(.065+depth*parity)
            r=right+normal*(.065+depth*(1-parity))
            shade=((i*19+k*7)%7)-3
            facade=(53+shade,71+shade,88+shade) if not ground else (58+shade,72+shade,79+shade)
            b.wall(l,r,bot,top,'glass',facade)
            # Tableaux métalliques, seuil bas et retour au linteau, y compris au changement de pente.
            b.wall(left,l,bot,top,'metal',METAL)
            b.wall(r,right,bot,top,'metal',METAL)
            b.quad(((*left,bot),(*right,bot),(*r,bot),(*l,bot)),'metal',FRAME)
            b.quad(((*l,top),(*r,top),(*right,top),(*left,top)),'metal',METAL)
    return bays*floors

def lidar_services(b,tower,origin,u,v):
    # Le dernier plancher est masqué depuis la rue par l'acrotère. Relever les groupes
    # techniques hauts visibles dans les retours du toit, en filtrant les points isolés.
    with np.load(CACHE/'part-dieu.npz',allow_pickle=False) as d:
        p=d['xyz'];cl=d['classification']
    high=p[(cl==6)&(p[:,2]>333.3)&(p[:,2]<340)]
    p=high[sh.contains_xy(tower,high[:,0],high[:,1])]
    xy=np.column_stack(((p[:,:2]-origin)@u,(p[:,:2]-origin)@v))
    z=p[:,2]
    grid=.40
    top=z>336.2
    xi=np.floor(xy[top,0]/grid).astype(int)
    yi=np.floor(xy[top,1]/grid).astype(int)
    density=np.zeros((90,130),np.int32)
    ok=(xi>=0)&(xi<130)&(yi>=0)&(yi<90)
    np.add.at(density,(yi[ok],xi[ok]),1)
    mask=ndimage.binary_opening(ndimage.binary_closing(density>=2,iterations=2))
    blocks=[]
    for obj,val in rasterio.features.shapes(mask.astype(np.uint8),mask=mask,transform=Affine.scale(grid,grid)):
        local=sh.geometry.shape(obj).simplify(.35)
        world=sh.affinity.affine_transform(local,[u[0],v[0],u[1],v[1],origin[0],origin[1]])
        for poly in sh.get_parts(world.intersection(tower.buffer(-1.75))):
            if poly.area>4:blocks.append(poly)
    base=float(np.median(z[(z>333.5)&(z<334.5)]))
    b.horizontal(tower,base,'roof',(128,127,126))
    # Acrotère habillé sur le pourtour et retour côté toiture.
    curb=tower.difference(tower.buffer(-.28))
    b.horizontal(curb,337.90,'metal',PARAPET)
    for a,c in edges(tower.buffer(-.28)):b.wall(c,a,base,337.90,'metal',METAL)
    out=[]
    for part in blocks:
        picked=sh.contains_xy(part,p[:,0],p[:,1])&top
        if not picked.any():continue
        height=float(np.clip(np.median(z[picked]),336.2,337.85))
        b.extrusion(part,base,height,'metal',(95,99,102),('roof',(134,134,133)))
        out.append(dict(area_m2=round(part.area,2),z=round(height,2)))
    return dict(points=len(p),roof_base=round(base,3),blocks=out)

def build():
    OUT.mkdir(exist_ok=True,parents=True)
    records=footprints()
    tid,gid,hid,pid=TO_LYON.values()
    tower,hotel,overhang,gallery=records[tid],records[hid],records[pid],records[gid]
    # Axes locaux depuis la façade sud. Les quatre sommets sont repris sans redresser le quadrilatère IGN.
    B,C,D,A=np.asarray(tower.exterior.coords)[:4,:2]
    if not (abs(B[0]-844511.8)<.2 and abs(A[1]-6519401)<.2):raise ValueError('Empreinte de la tour modifiée')
    u=(B-A)/np.linalg.norm(B-A)
    v=np.array([-u[1],u[0]])
    def P(x,y):return A+x*u+y*v
    def point(g,near):return min(np.asarray(g.exterior.coords),key=lambda q:np.linalg.norm(q-near))
    E=point(hotel,P(49,84));F=point(hotel,P(0,84))
    H=point(overhang,P(0,-8));G=point(overhang,P(49,-8))
    # Patio ouvert au-dessus du socle, identifié dans la différence des niveaux lidar.
    j=C+.235*(E-C);k=C+.585*(E-C)
    l=P(20,46);m=P(20,63.5)
    hotel_upper=sh.Polygon([D,C,j,l,m,k,E,F])
    patio=hotel.difference(hotel_upper)
    b=Builder()
    counts={}
    # Corps bas et hall d'hôtel, sans cloisons. Un contact partagé est omis à chaque liaison.
    b.begin(tid,44)
    counts['tower_base']=sum(skin(b,a,c,166.6,179.1,2,True,False) for a,c in [(A,B),(B,C),(D,A)])
    b.begin(hid,9)
    counts['hotel_base']=sum(skin(b,a,c,166.6,179.1,2,True,False) for a,c in [(C,E),(E,F),(F,D)])
    # Le volume de huit mètres en saillie est libre jusqu'à la sous-face à 179,10 m NGF.
    b.begin(pid,7)
    b.horizontal(overhang,179.1,'metal',(105,106,108),down=True)
    counts['overhang']=sum(skin(b,a,c,179.1,200.90,7) for a,c in [(H,G),(G,B),(A,H)])
    b.horizontal(overhang,200.9,'roof',(117,120,125))
    b.begin(hid,9)
    counts['hotel']=sum(skin(b,a,c,179.1,201.25,7) for a,c in [(C,j),(j,l),(l,m),(m,k),(k,E),(E,F),(F,D)])
    b.horizontal(hotel_upper,201.25,'roof',(143,144,141))
    b.horizontal(patio,179.1,'roof',(109,115,111))
    b.begin(tid,44)
    counts['tower_mid']=sum(skin(b,a,c,179.1,200.9,7) for a,c in [(B,C),(D,A)])
    counts['tower_upper']=sum(skin(b,a,c,200.9,337.9,35) for a,c in [(A,B),(B,C),(C,D),(D,A)])
    lidar=lidar_services(b,tower,A,u,v)
    # Galerie de gare, contour courbe relevé par l'IGN. Les tronçons de rive très courts
    # sont traités comme des retours de menuiserie.
    b.begin(gid,2)
    counts['gallery']=0
    for a,c in edges(gallery):
        if np.linalg.norm(c-a)<.7:b.wall(a,c,165.4,180.8,'metal',METAL)
        else:counts['gallery']+=skin(b,a,c,165.4,180.8,2,True,False)
        b.wall(a,c,180.8,181.6,'metal',(90,96,98))
    b.horizontal(gallery,181.6,'roof',(157,161,160))
    # L'opération est indivisible lors du remplacement de l'îlot.
    tile='E844250_N6519250'
    triangles=b.save(OUT/'meshes',tile)
    sources=[dict(name='Dominique Perrault Architecture, dossier de presse, septembre 2019, p. 12–13',
                  url='https://www.perraultarchitecture.com/data/projet/fiche/2122/20190912_dp_to_lyon_3aa40.pdf'),
             dict(name='VINCI Construction, livraison de la tour, 2023',
                  url='https://france.vinci-construction.com/fr/livraison-tour-to-lyon/'),
             dict(name='SPL Lyon Part-Dieu, opération To-Lyon',
                  url='https://www.lyon-partdieu.com/operations/to-lyon/')]
    remove=[383004689,383004384,383003934,383000229,383000344,383004522]
    ref=[(tid,'To-Lyon',168.4,337.9),(hid,'Hôtel',167.8,201.25),(pid,'Porte-à-faux',179.1,200.9),(gid,'Galerie',166.8,181.6)]
    save_features(OUT/'empreintes.geojson',[feature(dict(building_id=i,cleabs=next(k for k,v in TO_LYON.items() if v==i),
                name=name,tile=tile,z_min=base,z_max=top),records[i]) for i,name,base,top in ref])
    desc=dict(operation='To-Lyon et galerie Part-Dieu',activation='Ensemble indivisible avec le masque des anciens volumes',
              remove_building_ids=remove,add_building_ids=list(TO_LYON.values()),tile=tile,triangles=triangles,
              panels=counts,lidar=lidar,span_nominal_m=1.35,fold_angle_degrees=15,levels=44,
              z_under_overhang=179.1,z_parapet=337.9,reference_height_m=170.1,
              sources=sources,
              notes='Contours IGN, hauteurs et toiture calées sur le nuage 2023. Répartition des panneaux, niveau du patio, couleurs, subdivisions et galerie estimés. Pas d’intérieur.')
    atomic_json(OUT/'remplacement.json',desc)
    print(desc,flush=True)

if __name__=='__main__':build()

