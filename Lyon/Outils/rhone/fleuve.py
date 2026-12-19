"""Lit majeur visible et masque indépendant du niveau, données FPC contrôlées au LiDAR."""
from surface import *
from hautes import limits
from scipy.ndimage import gaussian_filter1d

YMIN,YMAX=-1000.,1100.
@lru_cache
def body():
    p=water_body().intersection(sh.box(-1350,YMIN,600,YMAX))
    assert p.is_valid and p.geom_type=='Polygon'
    return p
@lru_cache
def measurements():
    return json.loads((OUT/'eau.json').read_text('utf-8'))
def level_at(y):
    d=measurements()
    return d['origin']+np.asarray(y)*d['slope']
def current(xy):
    # Repère curviligne. U positif vers la rive gauche, -V suivant le courant.
    y=np.arange(YMIN,YMAX+2,2)
    x=gaussian_filter1d(axis_shore(y,body()).mean(1),23.,mode='nearest')
    dx=np.gradient(x,y)
    s=np.sqrt(1.+dx*dx)
    cx=np.interp(xy[:,1],y,x)
    vx=np.interp(xy[:,1],y,dx)
    u=(xy[:,0]-cx)/np.sqrt(1+vx*vx)
    distance=chain(np.column_stack([x,y]))
    v=np.interp(xy[:,1],y,distance)-np.interp(0,y,distance)+u*vx
    return np.float32(np.c_[u,v])
def water_mesh(m):
    # Léger débord sous les parements pour exclure les jours lumineux.
    p=body().buffer(1.70,join_style='mitre',mitre_limit=1.3).intersection(sh.box(-1500,YMIN,750,YMAX))
    xx,yy=np.meshgrid(np.arange(-820,100,10),np.arange(YMIN,YMAX,10))
    grid=sh.box(xx.ravel(),yy.ravel(),xx.ravel()+10,yy.ravel()+10)
    sh.prepare(p)
    subset=grid[sh.intersects(p,grid)]
    pieces=sh.intersection(subset,p)
    chunks=sh.get_parts(sh.constrained_delaunay_triangles(pieces))
    xy=sh.get_coordinates(chunks).reshape(-1,4,2)[:,:3]
    coords,idx=np.unique(xy.reshape(-1,2),axis=0,return_inverse=True)
    t=idx.reshape(-1,3)
    pts=z3(coords,level_at(coords[:,1]))
    m.mesh('water','decor',pts,t,[66,103,103],uv=current(coords),direction=Z)
    print('Lit FPC',round(body().area,2),'m². Eau sous parements',round(p.area,2),'m².')
def others():
    fc=json.loads((ROOT/'Donnees/rhone/fpcpont.geojson').read_text('utf-8'))['features']
    return sh.union_all([geometry(f) for f in fc if f['properties']['gid']!=26])
def boats():
    return sh.union_all([
        sh.Polygon([(12.,348.),(12.5,367.),(14.9,390.),(26.,390.5),(24.,348.5)]),
        sh.Polygon([(11.3,400.),(11.9,418.),(15.,451.),(20.8,475.),(31.5,475.),(25.,399.)])])
def mask(banks=(),keep_boats=True,name='masque'):
    # Le masque porte sur la surface émergée ou remplacée, pas le débord subaquatique.
    raw=sh.union_all([body(),*banks])
    others_keep=others().buffer(1.8)
    clip=raw.difference(others_keep)
    if keep_boats:clip=clip.difference(boats())
    result=sh.set_precision(sh.force_2d(clip),.001)
    assert result.intersection(others()).area<1.e-5
    write_geom(result,name,dict(secteur='Rhône',note='Eau et quais reconstruits, ponts voisins préservés' if banks else 'Eau seule, ponts voisins préservés'))
    return result
if __name__=='__main__':
    m=Meshes()
    water_mesh(m)
    m.export()
    mask(name='masque-eau')

