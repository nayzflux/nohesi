"""Couches natives pour le matériau Landscape, le PCG et les percements."""
from grilles import *
from rasterio.features import rasterize
from affine import Affine
import shapely
from shapely.geometry import shape
sys.path.insert(1,str(ROOT/'Outils'/'ville'))
import berges

def chevauche(g,box):
    a,b,c,d=box
    return c>=g.ouest and d>=g.sud and a<=g.est and b<=g.nord

def zone(g,polygone,marge=0.,complet=False):
    """Toutes les cellules touchées et leurs quatre coins, ou seulement les sommets inclus."""
    if polygone.is_empty:return None
    if not shapely.is_valid(polygone):polygone=shapely.make_valid(polygone)
    if marge:polygone=shapely.buffer(polygone,marge,quad_segs=12)
    if polygone.is_empty or not chevauche(g,polygone.bounds):return None
    lo,bot,hi,top=polygone.bounds
    win=g.fenetre((lo-g.pas,bot-g.pas,hi+g.pas,top+g.pas))
    if win is None:return None
    rows,cols=win
    ny,nx=rows.stop-rows.start,cols.stop-cols.start
    transform=g.affine*Affine.translation(cols.start,rows.start)
    if complet:
        # l'affine de cellule est alignée sur les quads Landscape et non sur leurs centres.
        transform=transform*Affine.translation(.5,.5)
    field=rasterize([(polygone,1)],out_shape=(ny,nx),transform=transform,
                    dtype='uint8',fill=0,all_touched=complet)
    if complet:
        # Dilation vers le sud et l'est. Les quatre sommets d'un carré touché
        # sont contraints pour les deux diagonales possibles de la surface.
        field=cv2.dilate(field,np.ones((2,2),'uint8'),anchor=(1,1))
    return win,field>0

def selection(g,polygone,marge=0.,complet=False):
    r=zone(g,polygone,marge,complet)
    if r is None:return np.empty(0,'int32'),np.empty(0,'int32')
    (rows,cols),m=r
    j,i=np.nonzero(m)
    return j+rows.start,i+cols.start

def geometries(path):
    doc=lire(path)
    return [(shape(f['geometry']),f.get('properties') or {}) for f in doc['features']]

def total(path):
    return shapely.union_all([geom for geom,_ in geometries(path)])

def panneaux(g):
    idx=lire(CACHE/'terrain'/'masques.json')
    if not idx['complete'] or idx['count']<825 or idx['count']!=len(idx['tiles']) or idx['uv_origin']!='northwest':
        raise ValueError('Masques de terrain absents ou incomplets')
    # Un point sur une frontière appartient à la dalle de l'est et/ou du sud.
    # Les bords externes du jeu sont inclus si aucune dalle adjacente n'existe.
    base=np.zeros(g.forme,'uint8')
    for row in sorted(idx['tiles'],key=lambda t:(t['bbox'][0],-t['bbox'][3])):
        b=row['bbox']
        if not chevauche(g,b):continue
        rect=g.fenetre(b)
        if rect is None:continue
        src=CACHE/'terrain'/'masques'/(row['id']+'.png')
        if src.stat().st_size!=row['bytes']:raise ValueError('Masque de taille inattendue '+str(src))
        img=cv2.imread(str(src),cv2.IMREAD_UNCHANGED)
        n=row['pixels']
        if img is None or img.shape!=(n,n,3) or img.dtype!=np.uint8:raise ValueError('Masque illisible '+str(src))
        rows,cols=rect
        x,y=g.xy(np.arange(cols.start,cols.stop),np.arange(rows.start,rows.stop))
        u=np.floor((x-b[0])*n/(b[2]-b[0])).astype('int32').clip(0,n-1)
        v=np.floor((b[3]-y)*n/(b[3]-b[1])).astype('int32').clip(0,n-1)
        bgr=img[np.ix_(v,u)]
        if np.any(bgr.sum(axis=2,dtype='uint16')>255):raise ValueError('Masques superposés')
        base[rect]=(bgr[:,:,2]//255)+2*(bgr[:,:,1]//255)+3*(bgr[:,:,0]//255)
    return base

def contour_fleuve(g,h,sol,trace):
    fond=berges.fond()
    ok=zone(g,fond,.05,complet=True)
    (rows,cols),m=ok
    y=g.nord-np.arange(rows.start,rows.stop)*g.pas
    limite=np.floor((162.301+.00003072*(y-6519000.)-.32-REFERENCE_Z)*100+32768).astype('<u2')
    local=h[rows,cols]
    np.minimum(local,limite[:,None],where=m,out=local)
    sol[rows,cols][m]=0
    trace[rows,cols][m]|=8
    return int(m.sum())

def passages():
    """Trémies de la voirie et deux rampes du parking LPA devant l'Hôtel-Dieu."""
    return shapely.union_all([total(CACHE/'voirie'/'ouvrages.geojson'),total(CACHE/'courmont'/'ouvertures.geojson')])

def corriger_voies(g,h,sol,vis,trace):
    # Coordonnées des emprises prises aux mêmes sources que les maillages routiers.
    ix=lire(CACHE/'axes'/'index.json')
    if not ix['complete'] or ix['generated_tiles']!=len(ix['tiles']):raise ValueError('Voies incomplètes')
    compteur={'route':0,'portail':0}
    pieces=0
    for row in ix['tiles']:
        b=row['bbox']
        if not chevauche(g,b) or not row.get('mask'):continue
        nom=CACHE/'axes'/'masques'/row['mask']
        if not nom.exists():raise FileNotFoundError(nom)
        features=geometries(nom)
        pieces+=1
        for polygone,prop in features:
            if not chevauche(g,polygone.bounds):continue
            if prop.get('role')=='portal':
                k=selection(g,polygone)
                vis[k]=255
                sol[k]=0
                trace[k]|=4
                compteur['portail']+=1
            elif prop.get('role')=='road':
                k=selection(g,polygone)
                sol[k]=0
                trace[k]|=1
                compteur['route']+=1
            else:
                raise ValueError('Type de masque de voie non prévu '+str(prop))
    detail=total(CACHE/'voirie'/'masque.geojson')
    k=selection(g,detail)
    trace[k]|=2
    sol[k]=0
    tr=passages()
    # Pour les trémies du pilote, la voie pourrait être obstruée sous le tablier.
    # Le tablier, murs et sol du passage sont établis indépendamment du Landscape.
    k=selection(g,tr)
    vis[k]=255
    trace[k]|=4
    sol[k]=0
    for a in range(0,g.hauteur,256):
        win=np.s_[a:a+256,:]
        seen=trace[win]
        lower=(seen&3)>0
        h[win][lower]-=8
    return dict(catalogue=ix['version'],tuiles_publiees=ix['generated_tiles'],
                tuiles_appliquees=pieces,complet=ix['complete'],**compteur)

def trame_eau(g,h,sol,trace):
    bank=CACHE/'eaux'/'masques'
    if not bank.is_dir():raise FileNotFoundError(bank)
    fichiers=0
    usages=0
    for path in sorted(bank.glob('*.geojson')):
        # Le champ h est déjà une consigne sous le niveau d'eau.
        for poly,prop in geometries(path):
            if not chevauche(g,poly.bounds):continue
            if 'h' not in prop:raise ValueError('Niveau manquant '+str(path))
            pos=selection(g,poly,.01,complet=True)
            code=encode(float(prop['h']))
            h[pos]=np.minimum(h[pos],code)
            trace[pos]|=16
            sol[pos]=0
            usages+=1
        fichiers+=1
    if fichiers<358:raise ValueError('Masques hydrographiques incomplets')
    return dict(files=fichiers,features=usages)

def pcg(g,sol,vis,trace,work):
    # Le masque évite le débordement des touffes sur voie ou dans un trou Landscape.
    local=((sol==1)&(vis==0)&(trace==0)).astype('uint8')*255
    if g.pas<1:
        local=cv2.erode(local,np.ones((3,3),'uint8'))
        local=cv2.GaussianBlur(local,(5,5),.66)
    local[(sol!=1)|(vis>0)|(trace>0)]=0
    local.tofile(work/'DensitePCG.r8')
    return int(np.count_nonzero(local))
