"""Vérification indépendante du relief visible en avant des murs du Rhône."""
from grilles import *
import argparse
import shapely as sh
from shapely.geometry import LineString
from couches import berges

def niveau(y):return 162.301+.00003072*(np.asarray(y)-6519000.)

def index_xy(g,e,n):
    i,j=g.ij(e,n)
    return (i>=0)&(j>=0)&(i<=g.largeur-1)&(j<=g.hauteur-1)

def altitude(g,img,e,n,facteur=1):
    """Les deux diagonales admissibles. fact=2 ou 4 simule un pas plus grossier."""
    i,j=g.ij(e,n)
    if np.any(~index_xy(g,e,n)):raise ValueError('Profil en dehors du domaine')
    x0=np.minimum(np.floor(i/facteur).astype('int32')*facteur,g.largeur-2)
    y0=np.minimum(np.floor(j/facteur).astype('int32')*facteur,g.hauteur-2)
    x1=np.minimum(x0+facteur,g.largeur-1)
    y1=np.minimum(y0+facteur,g.hauteur-1)
    u=(i-x0)/(x1-x0)
    v=(j-y0)/(y1-y0)
    nw,ne=decode(img[y0,x0]),decode(img[y0,x1])
    sw,se=decode(img[y1,x0]),decode(img[y1,x1])
    # Deux échantillons exacts sur chacune des triangulations de la grille.
    g1=nw+u*(ne-nw)+v*(sw-nw)
    delta=se+nw-sw-ne
    return g1+np.minimum(u,v)*delta,g1+np.maximum(0.,u+v-1.)*delta

def courmont():
    geo=LineString(berges.limites()[0][:,:2])
    n_values=np.arange(6519189.,6519460.,.20)
    lines=sh.linestrings(np.stack([np.column_stack([np.full(len(n_values),x),n_values]) for x in (842550.,842990.)],axis=1))
    e_values=sh.get_x(sh.intersection(geo,lines))
    if not np.isfinite(e_values).all():raise ValueError('Impossible de suivre le parement de Courmont')
    x=e_values[:,None]+np.arange(.32,1.52,.04)[None,:]
    return np.column_stack([x.ravel(),np.broadcast_to(n_values[:,None],x.shape).ravel()])

def transversal(id_rive,distances):
    ligne=LineString(berges.limites()[id_rive][:,:2])
    abscisse=np.arange(.12,ligne.length-.12,.10)
    p=sh.get_coordinates(sh.line_interpolate_point(ligne,abscisse))
    a=sh.get_coordinates(sh.line_interpolate_point(ligne,abscisse-.025))
    b=sh.get_coordinates(sh.line_interpolate_point(ligne,abscisse+.025))
    d=(b-a)/np.linalg.norm(b-a,axis=1)[:,None]
    t=np.column_stack([d[:,1],-d[:,0]])*(1 if id_rive==0 else -1)
    return p[:,None,:]+t[:,None,:]*np.asarray(distances)[None,:,None]

def statistique(g,raster,points,diagonale=1):
    e,n=points.T
    z1,z2=altitude(g,raster,e,n,diagonale)
    z=np.maximum(z1,z2)-niveau(n)
    return {'samples':len(z),'both_diagonals_checked':True,'above_water_count':int((z>0).sum()),
            'above_water_plus_2cm':int((z>.02).sum()),'max_m':round(float(z.max()),6),
            'min_m':round(float(z.min()),6),'median_m':round(float(np.median(z)),6)}

def exhaustif(g,h):
    fond=sh.intersection(berges.fond(),sh.box(*g.emprise))
    sh.prepare(fond)
    a,b,c,d=fond.bounds
    rows,cols=g.fenetre((a-2*g.pas,b-2*g.pas,c+2*g.pas,d+2*g.pas))
    j,i=np.mgrid[rows.start:min(rows.stop,g.hauteur-1),cols.start:min(cols.stop,g.largeur-1)]
    x,y=g.xy(i,j)
    p=g.pas
    # Toutes les cellules dont le centre est dans le polygone. Pour celles qui le coupent
    # sans ce critère, la distance entre le centre et la limite vaut au plus p/sqrt(2).
    centre=sh.intersects_xy(fond,x+.5*p,y-.5*p)
    bande=sh.buffer(sh.boundary(fond),.77*p+.002)
    sh.prepare(bande)
    partiel=sh.intersects_xy(bande,x+.5*p,y-.5*p)&~centre
    xb,yb=x[partiel],y[partiel]
    bande_ok=sh.intersects(fond,sh.box(xb,yb-p,xb+p,yb))
    centre[partiel]=bande_ok
    i,j=i[centre],j[centre]
    # La hauteur relative au plan d'eau est affine sur chaque triangle. Son maximum
    # est forcément atteint sur un sommet, même si les diagonales changent en jeu.
    sommets_max=np.maximum.reduce([decode(h[j+dy,i+dx])-niveau(g.nord-(j+dy)*p)
         for dx,dy in [(0,0),(1,0),(0,1),(1,1)]])
    diag={'all_touched_cells':len(i),'touching_without_center':int(bande_ok.sum()),
          'cells_at_or_above_water':int((sommets_max>=0).sum()),
          'max_vertex_m':round(float(np.max(sommets_max)),6)}
    if np.max(sommets_max)>=0:
        k=np.argmax(sommets_max)
        pos=g.xy(i[k],j[k])
        raise ValueError(f'Terrain au-dessus du fleuve à {pos}: '+str(diag))
    return diag

def conducteur(g):
    h=g.mem('relief.r16')
    base=g.mem('base.r16')
    p=courmont()
    report={'grid':g.nom,'exhaustive':exhaustif(g,h),
            'Courmont':{'before':statistique(g,base,p),'after':statistique(g,h,p),
                         'north_m':[6519189,6519460],'east_offset_m':[.32,1.52]},
            'coarse_step_diagnostics':{},'shoreline_profiles':{},'high_detail_components':[]}
    for factor in [2,4,8]:
        report['coarse_step_diagnostics'][str(factor)]=statistique(g,h,p,factor)
    limites=berges.fond()
    details=set()
    for nom,rive in [('presquile',0),('guillotiere',1)]:
        st=transversal(rive,[.0,.02,.08,.2,.4,.8,1.2,2.,4.]).reshape(-1,2)
        keep=index_xy(g,*st.T)&sh.intersects_xy(limites,*st.T)
        info=statistique(g,h,st[keep])
        info['overlap_m']=round(float(LineString(berges.limites()[rive][:,:2]).length),3)
        info['outside_grid_or_wall_excluded']=int((~keep).sum())
        report['shoreline_profiles'][nom]=info
        samples=transversal(rive,[-2*g.pas,0,2*g.pas]).reshape(-1,2)
        i,j=g.ij(*samples.T)
        c=g.sections*g.quads
        for a,b in np.unique(np.floor(np.stack([i,j],axis=1)/c).astype(int),axis=0):
            if 0<=a<g.cx and 0<=b<g.cy:details.add((int(a),int(b)))
    report['high_detail_components']=sorted(details)
    if report['Courmont']['after']['above_water_count'] or any(o['above_water_count'] for o in report['shoreline_profiles'].values()):
        raise ValueError('Une pointe de terrain dépasse encore le niveau d’eau')
    ecrire(g.racine/'controle-quais.json',report)
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('domaine',choices=[*GRILLES,'tout'])
    opt=parser.parse_args()
    for nom,g in GRILLES.items():
        if opt.domaine in ('tout',nom):print(conducteur(g))
