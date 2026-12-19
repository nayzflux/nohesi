"""Lot additionnel sans changement des sources ni du lot rue de la Barre."""
from reperage import *
from dataclasses import dataclass
import shapely as sh
import rasterio, rasterio.features, rasterio.windows
from scipy.ndimage import distance_transform_edt
from shapely.geometry import mapping
from maillage import Scene, Wall, WHITE, tone
from plans import P, profil, galerie, row, shop, steps
from menuiseries import fenetres
from devantures import devantures
from modenature import modenature
from recaler import observe, read_pcrs
from reperes import wallset
from immeubles import rez,detail_superieur

FACES={
    'portail':('3AL84',42,''),'pavillon':('3AL84',34,''),
    'larrive':('3AL84',53,''),'montebello':('3AL84',[56,57,58],''),
    'jutard':('3AL83',14,''),'jutard_pointe':('3AL83',13,''),
    'jutard_quai':('3AL83',15,''),'jutard_est':('3AL83',12,''),
    'augagneur':('3AL82',9,''),'augagneur_est':('3AL82',5,'')}
DORMER={0:'lucarne',1:'table',2:'table',3:'table'}
CREME='e4d8c5'
PLAN={
    'jutard': profil([41,91,141,200,259,311,362],[(20,66),(106,149),(188,235),(266,316),(347,395)],
         26,CREME,[shop(5,164,3,'7d6757','vitrine'),shop(166,230,1,'30435a','porte',arch=True),
         shop(236,393,3,'a49380','banque')],407,forms={0:'D',4:'C'},styles=DORMER,corniche=72,corners='harpe',
         rustic=(322,401),drains=[232]),
    'jutard_pointe':profil([200],[(20,66),(106,149),(188,235),(266,316),(347,395)],124,
         CREME,[shop(34,366,1,'a79584','banque')],407,forms={0:'D',4:'C'},styles=DORMER,
         corniche=72,corners='double',rustic=(322,401)),
    'jutard_quai':profil([44,105,168,230,293,354],[(20,66),(106,149),(188,235),(266,316),(347,395)],30,
         CREME,[shop(7,392,6,'6f6557','vitrine')],407,forms={0:'D',4:'C'},styles=DORMER,
         corniche=72,corners='double',rustic=(322,401),drains=[384]),
    'jutard_est':profil(steps(8,15,386),[(21,63),(106,149),(188,235),(266,316),(347,395)],21,
         CREME,galerie(7,'867968'),407,forms={0:'D',4:'C'},styles=DORMER,corniche=72,corners='double',rustic=(322,398)),
    'augagneur':profil([41,123,204,286,364],[(57,104),(142,191),(224,279),(318,368)],40,
         'd7cbb4',[shop(9,159,2,'676765','vitrine'),shop(166,245,1,'493729','porte'),
         shop(250,395,2,'716659','vitrine')],386,corniche=42,forms={1:'C'},styles={1:'table'},
         balconies=[(1,2,2),(2,1,3)]),
    'augagneur_est':profil([42,122,202,282,360],[(57,104),(142,191),(224,279),(318,368)],39,
         'd3c7b1',galerie(4),386,corniche=42,forms={1:'C'},styles={1:'table'}),
}

def mesure(walls):
    tree=read_pcrs()
    out={}
    for tag,w in walls.items():
        try:
            d,res,n=observe(w,tree)
            out[tag]=dict(distance_signee_extremites_m=np.round(d,4).tolist(),residu_median_m=round(res,4),echantillons=n)
        except ValueError:out[tag]=None
    return out

def emprise(data,walls,original=None):
    features=[]
    for id_ in BATIMENTS:
        b=data[id_];p=footprint(b)
        if original is not None:p=sh.union(p,footprint(original[id_]),grid_size=.0001)
        if p.is_empty or not p.is_valid:raise ValueError(id_)
        props=dict(id=id_,adresse=b['addr'],tags=[k for k,w in walls.items() if w['id']==id_],
                   surface_m2=round(p.area,3),source='Métropole de Lyon – BATI 2018 – LO 2.0')
        features.append(dict(type='Feature',geometry=mapping(p),properties=props))
    doc=dict(type='FeatureCollection',name='mutualite',crs=dict(type='name',properties=dict(name='EPSG:2154')),features=features)
    (TARGET/'masque.geojson').write_text(json.dumps(doc,ensure_ascii=False),encoding='utf-8')
    return doc

SIDE=2048
@dataclass
class Zone:
    bounds:tuple
    rect:tuple
    name:str='Jutard_Ortho'
    def uv(self,xy):
        a,b,c,d=self.bounds
        u,v,w,h=self.rect
        return ([u,v]+(np.asarray(xy)[...,:2]-[a,b])/[c-a,d-b]*[w,h])/SIDE

def textures(data):
    """Toitures isolées. Les marges sont le prolongement de pixels de couverture valides."""
    image=np.full((SIDE,SIDE,3),[151,120,99],np.uint8)
    regions={}
    # Les trois toits restent côte à côte dans un atlas de 2048 px.
    x=16
    with rasterio.open(ROOT/'Cache/releves/ortho.tif') as ds:
        for id_ in BATIMENTS:
            p=footprint(data[id_])
            x0,y0,x1,y1=p.bounds;a,b=ds.index(x0,y1);c,d=ds.index(x1,y0)
            win=rasterio.windows.Window(b,a,d-b+1,c-a+1)
            img=ds.read([1,2,3],window=win).transpose(1,2,0)
            mask=rasterio.features.rasterize([(mapping(p.buffer(-.27)),1)],out_shape=img.shape[:2],
                  transform=ds.window_transform(win))
            if not np.any(mask):raise ValueError(id_)
            inds=distance_transform_edt(mask==0,return_distances=False,return_indices=True)
            selected=img[inds[0],inds[1]]
            h,w=img.shape[:2]
            assert x+w+14<=SIDE and h+30<=SIDE
            image[3:16+h+13,x-13:x+w+13]=cv2.copyMakeBorder(selected,13,13,13,13,cv2.BORDER_REPLICATE)
            left,bottom,right,top=ds.window_bounds(win)
            regions[id_]=Zone((left,top,right,bottom),(x,16,w,h))
            x+=w+32
    (TARGET/'textures').mkdir(exist_ok=True,parents=True)
    file=TARGET/'textures/Jutard_Ortho.jpg'
    if not cv2.imwrite(str(file),image[:,:,::-1],[1,96]):raise OSError(file)
    return regions

def maison(m,sol,revision=False):
    tag=m.w['tag'];p=PLAN[tag]
    if not revision and tag=='jutard':p=dict(p,balconies=[(3,3,3)])
    fenetres(m,p)
    if revision and tag in ('jutard','jutard_quai','jutard_pointe'):
        rez(m,p,sol.profil(m.w)-m.base)
    else:
        devantures(m,p,sol.profil(m.w)-m.base)
    modenature(m,p)
    if revision and tag.startswith('jutard'):detail_superieur(m,p)
    if m.cuts:raise ValueError((tag,m.cuts))
    m.closure(p['stone'])

if __name__=='__main__':
    data=index();walls=wallset(data,FACES)
    print(json.dumps(mesure(walls),indent=2))
