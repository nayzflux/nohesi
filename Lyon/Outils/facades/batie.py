"""Index local des bâtiments : CC46 -> Lambert-93. Toutes les valeurs exposées restent métriques.
La géométrie se construit par surface de l'archive BATI et conserve ses trous.
"""
import json, mmap, re
from pathlib import Path
import numpy as np
from pyproj import Transformer
import shapely as sh
from shapely.geometry import LineString,Polygon
from sources import DATA, CACHE, BOUNDS, ROOT
from PIL import Image,ImageDraw,ImageFont
import gzip

ORIGIN = np.array([843000.,6519000.])
CITY = Transformer.from_crs(3946,2154,always_xy=True)
TRANS = Transformer.from_crs(4326,2154,always_xy=True)
INV = Transformer.from_crs(2154,4326,always_xy=True)
axis = [(-455,254),(-411,241),(-379,230),(-341,216),(-306,202),(-237,175),(-108,129),(-20,93),(45,67),(88,52),(164,17),(235,-15),(254,-29),(313,-57),(450,-121),(645,-210)]
AXIS=LineString(ORIGIN+np.array(axis))
ZONE=AXIS.buffer(120)
CENTER=LineString(ORIGIN+np.array([(-446,252),(-411,241),(-379,230),(-341,216),(-306,202),(-237,175),(-20,93),(45,67),(88,52),(164,17),(235,-15),(254,-29),(313,-57)]))

def iter_gml(path):
    with path.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as xml:
        if b'EPSG:3946' not in xml[:4096]:raise ValueError('CRS non pris en charge')
        for match in re.finditer(rb'<bldg:Building gml:id="([^"]+)">',xml):
            ident=match[1].decode()
            stop=xml.find(b'</bldg:Building>',match.end())
            block=xml[match.end():stop]
            start=block.find(b'<gml:posList>')
            if start<0:continue
            base=block[start+13:start+128].split()[:2]
            x,y=CITY.transform(*map(float,base))
            if AXIS.distance(sh.Point(x,y))>420: continue
            info=dict((a.decode(),b.decode()) for a,b in re.findall(rb'<gen:stringAttribute name="(\w+)">\s*<gen:value>([^<]+)',block))
            surfaces={'Ground':[],'Roof':[],'Wall':[]}
            for cat,part in re.findall(rb'<bldg:(Wall|Roof|Ground)Surface[^>]*>(.*?)</bldg:\1Surface>',block,re.DOTALL):
                for poly in re.findall(rb'<gml:Polygon [^>]+>(.*?)</gml:Polygon>',part,re.DOTALL):
                    rings=[]
                    for coords in re.findall(rb'<gml:posList>([^<]+)</gml:posList>',poly):
                        xyz=np.fromstring(coords.decode(),sep=' ').reshape(-1,3)
                        if len(xyz)<4:continue
                        xyz[:,:2] = np.column_stack(CITY.transform(xyz[:,0],xyz[:,1]))
                        rings.append(np.round(xyz,4).tolist())
                    if rings: surfaces[cat.decode()].append(rings)
            fp=footprint(surfaces)
            if fp.is_empty or fp.area<1 or not ZONE.intersects(fp):continue
            yield ident,dict(id=ident,addr=info.get('ADRESSE',''),yr=info.get('APPDATMIN',''),niv=info.get('NIVAPP',''),**surfaces)

def footprint(b):
    def polygon(q):return Polygon(np.array(q[0])[:,:2],[np.array(k)[:,:2] for k in q[1:]]).buffer(0)
    return sh.union_all([polygon(q) for q in (b['Ground'] or b['Roof'])],grid_size=.0001)

def index(refresh=False):
    path=CACHE/'buildings.json.gz'
    if refresh or not path.exists():
        data={}
        for path_in in sorted(DATA.glob('LYON_*EME_BATI_2018.gml')):
            print('Reading',path_in.name,flush=True)
            data.update(dict(iter_gml(path_in)))
        if not data:raise ValueError("Données CityGML manquantes.")
        with gzip.open(path,'wt',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,separators=(',',':'))
    else:
        with gzip.open(path,'rt',encoding='utf-8') as f:data=json.load(f)
    return data

def planes(b):
    # For exterior orientation, the wall's local +U axis points right as viewed from the street.
    for i,group in enumerate(b['Wall']):
        a=np.array(group[0]); area=np.sum(np.cross(a[:-1]-a[0],a[1:]-a[0]),axis=0)
        if np.linalg.norm(area[:2])<.001:continue
        n=area[:2]/np.linalg.norm(area[:2]); u=np.array([-n[1],n[0]])
        us=(a[:,:2]-a[0,:2])@u; length=float(np.ptp(us))
        if length<.01:continue
        left=a[0,:2]+u*us.min()
        right=left+u*length
        yield dict(key=f"{b['id']}_{i}",id=b['id'],index=i,left=left,right=right,
               normal=n,u=u,length=length,base=float(a[:,2].min()),top=float(a[:,2].max()),
               vertices=a,mid=(left+right)*.5,edge=LineString([left,right]))
def draw_overview(index, bbox, name):
    from PIL import Image,ImageDraw,ImageFont
    sc=3.5; x1,y1,x2,y2=bbox
    img=Image.new('RGB',(int((x2-x1)*sc),int((y2-y1)*sc)),'#efeee7')
    d=ImageDraw.Draw(img)
    try: font=ImageFont.truetype('arial.ttf',13)
    except OSError:font=ImageFont.load_default()
    def pix(xy):
        x,y=np.asarray(xy)[:2]-ORIGIN
        return (round((x-x1)*sc),round((y2-y)*sc))
    for x in range(x1,x2,50):
        d.line([(int((x-x1)*sc),0),(int((x-x1)*sc),img.height)],fill='#dbdad8')
        d.text((int((x-x1)*sc),3),str(x),font=font,fill='#554232')
    for y in range(y1,y2,50):
        d.line([(0,int((y2-y)*sc)),(img.width,int((y2-y)*sc))],fill='#dbdad8')
        d.text((0,int((y2-y)*sc)),str(y),font=font,fill='#554232')
    for b in index.values():
        fp=footprint(b)
        for geo in sh.get_parts(fp):
            d.polygon([pix(p) for p in geo.exterior.coords],fill='#d4c8b7',outline='#695843')
            for hole in geo.interiors:d.polygon([pix(p) for p in hole.coords],fill='#efeee7')
        if CENTER.distance(fp)<37:
            for w in planes(b):
                if w['length']<5:continue
                q=sh.Point(w['mid']); nearest=sh.shortest_line(q,CENTER)
                if q.distance(CENTER)<35 and (np.array(nearest.coords[-1])-w['mid'])@w['normal']>0:
                    d.line([pix(w['left']),pix(w['right'])],fill='#03615e',width=3)
            d.text(pix(fp.representative_point().coords[0]),b['id'][5:],anchor='mm',font=font,fill='#4e2416')
    d.line([pix(p) for p in AXIS.coords],width=2,fill='#cc5835')
    img.save(CACHE/(name+'.png'))

if __name__=='__main__':
    data=index(True)
    print(len(data),'immeubles proches')
    for k,b in sorted(data.items()):
        g=footprint(b)
        if CENTER.distance(g)<24:
            print(k,b['addr'],b['yr'],b['niv'],int(g.area),np.round(np.array(g.centroid.coords[0])-ORIGIN).astype(int))
    draw_overview(data,(-500,100,-150,350),'ouest')
    draw_overview(data,(-50,-150,400,200),'est')
