"""Atlas de maçonnerie et ortho des couvertures. Aucune photo entière dans les exports."""
from dataclasses import dataclass
import hashlib, json
from pathlib import Path
import cv2, numpy as np
import rasterio, shapely as sh
from scipy.ndimage import distance_transform_edt
from shapely.geometry import mapping
from rasterio.features import rasterize
from rasterio.windows import Window
from batie import CACHE, ROOT, footprint, index
from releve import REPERES, redresse, camera, catalogue, wallset
from plans import PLAN
from implantation import Sol
ATLAS=4096
PPM=39
MARGE=14
SOURCE=ROOT/'Cache/releves/ortho.tif'
TEX=CACHE/'textures'

def rgb(hexcolor):
    if not isinstance(hexcolor,str):return tuple(hexcolor)
    return tuple(bytes.fromhex(hexcolor))

@dataclass(frozen=True)
class Region:
    name:str
    x:int
    y:int
    w:int
    h:int
    x0:float
    y0:float
    x1:float
    y1:float
    def uv(self,xy):
        rect=np.asarray(xy)[...,:2]
        return ((rect-[self.x0,self.y0])/[self.x1-self.x0,self.y1-self.y0] *
                [self.w,self.h]+[self.x,self.y])/ATLAS

class Feuille:
    def __init__(self,name):
        self.name=name
        self.img=np.full((ATLAS,ATLAS,3),[127,119,108],np.uint8)
        self.next_x=0; self.next_y=0; self.shelf=0
        self.regions={}
    def add(self,key,img,bounds):
        h,w=img.shape[:2]; margin=MARGE
        if self.next_x+w+2*margin>ATLAS:
            self.next_x=0; self.next_y+=self.shelf; self.shelf=0
        x=self.next_x;y=self.next_y
        self.shelf=max(self.shelf,h+2*margin)
        if y+self.shelf>ATLAS:
            raise ValueError(f'Atlas {self.name} plein à {key} {y+self.shelf}')
        self.img[y:y+h+2*margin,x:x+w+2*margin]=cv2.copyMakeBorder(
            img,margin,margin,margin,margin,cv2.BORDER_REPLICATE)
        self.regions[key]=Region(self.name,x+margin,y+margin,w,h,*bounds)
        self.next_x+=w+2*margin
    def save(self):
        TEX.mkdir(parents=True,exist_ok=True)
        dst=TEX/(self.name+'.jpg')
        tmp=TEX/(self.name+'.tmp.jpg')
        ok=cv2.imwrite(str(tmp),self.img[:,:,::-1],[cv2.IMWRITE_JPEG_QUALITY,96,
                      cv2.IMWRITE_JPEG_SAMPLING_FACTOR,cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])
        if not ok: raise OSError(tmp)
        tmp.replace(dst)
        cv2.imwrite(str(CACHE/(self.name+'_controle.jpg')),cv2.resize(
            self.img[:,:,::-1],(1200,1200),interpolation=cv2.INTER_AREA),[1,95])
        return self.regions

# Éliminations supplémentaires déterminées sur les planches de contrôle. Les
# fenêtres et les enseignes du RDC sont déjà exclues par le masque systématique.
CLEAN={
    'b02':[(302,289,330,328),(125,0,131,328)],
    'b04':[(164,285,188,325)],
    'b06':[(95,302,121,393),(0,0,10,42),(379,0,400,56)],
    'b08':[(224,0,230,392)],
    'b10':[(0,170,54,228),(156,304,189,398),(299,382,327,398)],
    'b12':[(279,330,300,391)],
    'b14':[(107,299,129,389),(75,347,109,389)],
    'b16':[(110,337,146,392),(196,0,206,392)],
    'b18':[(0,0,33,78),(139,304,163,398),(0,380,28,398)],
    'b18c':[(268,175,333,193),(226,374,400,399)],
    'b01':[(0,0,13,48),(289,0,296,386),(102,0,108,386)],
    'b03':[(0,0,8,388)],
    'b05':[(60,339,96,349),(0,0,12,53),(386,0,400,53)],
    'g01p':[(0,0,17,50),(385,0,400,50)]}

def neutralise(img,plan,key,ppm):
    """Conserve le relief et la patine de la pierre. Exclut baies et devantures.
    Aucune couleur de vitrine n'est prélevée, y compris face cachée du bâtiment.
    """
    base=np.array(rgb(plan['stone']),dtype=np.float32)
    h,w=img.shape[:2]; cut=round(plan['cut']*h/500)
    img=img[:cut].copy().astype('f')
    free=np.ones((cut,w),dtype='f')
    def cover(x,y,x1,y1):
        a,b=max(0,int(y*h/500)),max(0,int(np.ceil(y1*h/500)))
        c,d=max(0,int(x*w/400)),max(0,int(np.ceil(x1*w/400)))
        free[a:b,c:d]=0
    for row in plan['rows']:
        width=row['width']*.52
        for x in (plan['xs'] if row['xs'] is None else row['xs']):
            cover(x-width-1.6,row['t']-3,x+width+1.6,row['b']+1.8)
    for coords in CLEAN.get(key,()):cover(*coords)
    # Sources éblouies, ciel, franges chromatiques et ombres portées du ciel.
    delta=np.ptp(img,axis=2); y=np.dot(img,np.float32([.299,.587,.114]))
    top=min(cut,round(h*.15))
    free[:top][(y[:top]>225)|((img[:,:,2][:top]>img[:,:,0][:top]+10))]=0
    free[(delta>78)|(y<19)]=0
    def diffuse(val):
        return cv2.GaussianBlur(val,(0,0),sigmaX=ppm*.72,sigmaY=ppm*.72,borderType=cv2.BORDER_REFLECT)
    wt=diffuse(free)
    level=diffuse(free*y)/np.maximum(wt,.006)
    contrast=np.clip((y+16)/(level+16)-1.,-.66,.33)
    contrast[wt<.025]=0
    blend=cv2.GaussianBlur(free,(0,0),sigmaX=1.5)*free
    # Faible variation chromatique. Le grain blanc préserve un aspect minéral.
    tint=(img-y[:,:,None])
    result=base*(1+(.74*contrast*blend)[:,:,None])+tint*blend[:,:,None]*.21
    result=np.clip(result,32,246).astype('uint8')
    return result

def pierre(walls,sol,fetch=False):
    catalog=catalogue()
    atlas=Feuille('Pierre_Barre_Jutard')
    items=[]
    for tag in REPERES:
        w=walls[tag]; base=float(np.median(sol.profil(w)))
        cut=PLAN[tag]['cut']
        height=w['top']-base
        size=(round(w['length']*PPM),round(height*PPM))
        items.append((round(size[1]*cut/500),tag,size,base))
    for _,tag,size,base in sorted(items,reverse=True):
        w=walls[tag];pref,points=REPERES[tag];r=camera(pref,catalog)
        # Recalcul de chaque élévation dès modification des relevés.
        salt=(Path(__file__).read_bytes()+Path(__file__).with_name('releve.py').read_bytes()+
              json.dumps((tag,r['id'],size,points,PLAN[tag]),sort_keys=True).encode())
        token=hashlib.sha256(salt).hexdigest()[:14]
        ls=CACHE/'pierre'/(tag+'-'+token+'.png')
        if ls.exists():
            img=cv2.imread(str(ls))[:,:,::-1]
        else:
            print('Maçonnerie',tag,flush=True)
            red=redresse(w,r,points,size,res=2.75,fetch=fetch)
            img=neutralise(red[:,:,::-1],PLAN[tag],tag,PPM)
            ls.parent.mkdir(parents=True,exist_ok=True)
            assert cv2.imwrite(str(ls),img[:,:,::-1])
        zmin=w['top']-(w['top']-base)*img.shape[0]/size[1]
        atlas.add(tag,img,(0,w['top']-base,w['length'],zmin-base))
    return atlas.save()

def toiture(walls,data):
    atlas=Feuille('Tuiles_Barre_Gambetta')
    with rasterio.open(SOURCE) as ds:
        assert ds.crs.to_epsg()==2154
        jobs=[]
        for id_ in sorted({w['id'] for w in walls.values()}):
            fp=footprint(data[id_])
            x0,y0,x1,y1=fp.bounds
            r0,c0=ds.index(x0,y1)
            r1,c1=ds.index(x1,y0)
            win=Window(c0,r0,c1-c0+1,r1-r0+1)
            jobs.append((win.height,id_,win,fp))
        for _,id_,win,fp in sorted(jobs,reverse=True):
            view=ds.read([1,2,3],window=win).transpose(1,2,0)
            transform=ds.window_transform(win)
            # Une cour ou une rue ne doit pas se trouver dans les marges d'un atlas.
            # Exclure aussi les 30 cm périphériques, répliquer les bords sous les UV.
            mask=rasterize([(mapping(fp.buffer(-.30)),1)],out_shape=view.shape[:2],transform=transform)
            if np.count_nonzero(mask)<100:raise ValueError(id_)
            indices=distance_transform_edt(mask==0,return_distances=False,return_indices=True)
            safe=view[indices[0],indices[1]]
            left,bottom,right,top=ds.window_bounds(win)
            atlas.add(id_,safe,(left,top,right,bottom))
    return atlas.save()

def compute(walls=None,data=None,sol=None,fetch=False):
    data=index() if data is None else data
    walls=wallset(data) if walls is None else walls
    sol=Sol() if sol is None else sol
    tables=[pierre(walls,sol,fetch),toiture(walls,data)]
    (CACHE/'atlas.json').write_text(json.dumps([{k:v.__dict__ for k,v in t.items()} for t in tables],indent=2))
    return tables
def read():
    tables=json.loads((CACHE/'atlas.json').read_bytes())
    return [{k:Region(**v) for k,v in t.items()} for t in tables]
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    compute(fetch=parser.parse_args().fetch)
