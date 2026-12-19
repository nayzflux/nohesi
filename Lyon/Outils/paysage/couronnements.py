"""Remblai visible derrière les deux parements, réservé au Landscape pilote."""
import shutil
from grilles import *
import shapely as sh
from shapely.geometry import LineString
from couches import berges,total,passages as ouvrages
from quais import altitude,transversal,index_xy

G=PILOTE
DEBORD=2.50
MAILLE=.5
RELIEF=G.racine/'relief.r16'
ORTHOS=CACHE/'terrain'/'textures'

def convertir(plan,coupe,limites,geo,origine):
    tile=plan['bbox']
    x0,y0,x1,y1=tile

    poly=sh.intersection(coupe,sh.box(*tile))
    if poly.area<.0001:return None
    # Recalcul de l'indice à partir des 250 m exacts du support.
    i,j=np.mgrid[0:round((x1-x0)/MAILLE),0:round((y1-y0)/MAILLE)]
    xs=x0+i.ravel()*MAILLE
    ys=y0+j.ravel()*MAILLE
    sh.prepare(poly)
    keep=sh.intersects_xy(sh.buffer(poly,MAILLE*.73),xs+MAILLE*.5,ys+MAILLE*.5)
    xs=xs[keep];ys=ys[keep]
    squares=sh.box(xs,ys,xs+MAILLE,ys+MAILLE)
    parts=sh.get_parts(sh.intersection(squares,poly))
    parts=parts[sh.area(parts)>1.e-11]
    triangles=sh.get_parts(sh.constrained_delaunay_triangles(parts))
    triangles=triangles[sh.area(triangles)>2.e-8]
    if not len(triangles):return None
    raw=sh.get_coordinates(triangles).reshape(-1,4,2)[:,:3]
    coords,inv=np.unique(raw.reshape(-1,2),axis=0,return_inverse=True)
    faces=inv.reshape(-1,3)
    r=coords[faces]
    ccw=(r[:,1,0]-r[:,0,0])*(r[:,2,1]-r[:,0,1])-(r[:,1,1]-r[:,0,1])*(r[:,2,0]-r[:,0,0])
    faces[ccw<0]=faces[ccw<0][:,::-1]
    station=sh.line_locate_point(geo,sh.points(coords))
    d=sh.distance(geo,sh.points(coords))
    lengths=np.r_[0,np.cumsum(np.linalg.norm(np.diff(limites[:,:2],axis=0),axis=1))]
    ref=np.interp(station,lengths,limites[:,2])
    z1,z2=altitude(G,origine,*coords.T)
    ground=np.minimum(z1,z2)
    # La lèvre haute continue la cote du bord. Le raccord s'enfouit à 4 cm
    # sous les deux diagonales admissibles du relief à son extrémité de ville.
    s=np.clip((d-1.42)/(DEBORD-1.42),0.,1.)
    blend=s*s*(3.-2.*s)
    z=(ref-.035)*(1.-blend)+(ground-.04)*blend
    pos=np.column_stack([coords,z])
    uv=(coords-[x0,y1])/[x1-x0,y0-y1]
    if np.min(uv)<-1.e-12 or np.max(uv)>1.000001:raise ValueError('UV hors tuile')
    area=float(sh.area(triangles).sum())
    if abs(poly.area-area)>.001:raise ValueError('Surface perdue au raccord')
    return pos,faces.astype('int32'),uv.astype('float32'),triangles,area

def produire():
    for nom in ('meshes','textures'):(OUT/nom).mkdir(exist_ok=True,parents=True)
    plans=lire(CACHE/'terrain'/'plan.json')['tiles']
    fond=berges.fond()
    relief=G.mem('relief.r16')
    grilles=sh.box(*G.emprise)
    masque=total(CACHE/'voirie'/'masque.geojson')
    passages=ouvrages()
    exclusions=sh.union_all([fond,sh.buffer(masque,-.012),passages])
    bilan=[]
    for bank,ligne in enumerate(berges.limites()):
        nom=('presquile','guillotiere')[bank]
        geo=LineString(ligne[:,:2])
        tampon=sh.buffer(geo,DEBORD*(-1 if bank else 1),single_sided=True,
            cap_style='flat',join_style='mitre',mitre_limit=1.2)
        coupe=sh.difference(sh.intersection(grilles,tampon),exclusions)
        if not coupe.is_valid:coupe=sh.make_valid(coupe)
        parts=[]
        surfaces=[]
        for plan in plans:
            if not sh.intersects(coupe,sh.box(*plan['bbox'])):continue
            t=convertir(plan,coupe,ligne,geo,relief)
            if t is None:continue
            p,f,uv,tri,area=t
            texture=plan['id']
            cle=f'{texture}_{nom}_rive'
            tmp=OUT/'meshes'/(cle+'.tmp')
            final=OUT/'meshes'/(cle+'.npz')
            with tmp.open('wb') as fp:
                np.savez_compressed(fp,vertices=p,faces=f,color=np.full(p.shape,255,'uint8'),uv=uv,
                  texture=np.array(texture),material=np.array('terrain'),role=np.array('decor'))
            tmp.replace(final)
            shutil.copyfile(ORTHOS/(texture+'.jpg'),OUT/'textures'/(texture+'.jpg'))
            parts.append(dict(id=cle,vertices=len(p),triangles=len(f),area=area))
            surfaces.append(tri)
        if not len(parts):raise ValueError('Bande manquante')
        tris=np.concatenate(surfaces)
        # Contrôle des surfaces stables avant publication.
        contour=sh.coverage_union_all(tris)
        if not contour.is_valid:contour=sh.union_all(tris)
        fuite=float(sh.area(sh.intersection(contour,fond)))
        if fuite>1.e-6:raise ValueError(f'Passage au-delà du nu des parements sur {fuite} m²')
        points=transversal(bank,[-.10,-.25,-.5,-1.,-1.25]).reshape(-1,2)
        keep=(index_xy(G,*points.T)&sh.contains_xy(tampon,*points.T)
              &~sh.intersects_xy(sh.union_all([masque,passages,fond]),*points.T))
        absents=~sh.intersects_xy(sh.buffer(contour,.0001),*points[keep].T)
        if absents.any():raise ValueError(f'{absents.sum()} sondages sans appui latéral')
        bilan.append(dict(bank=nom,vertices=sum(k['vertices'] for k in parts),
            triangles=len(tris),area=float(contour.area),front_intrusion_m2=fuite,tests=int(keep.sum()),
            files=parts))
    ecrire(G.racine/'couronnements.json',bilan)
    for k in bilan:print({p:v for p,v in k.items() if p!='files'})

if __name__=='__main__':produire()
