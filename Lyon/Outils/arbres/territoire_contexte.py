"""Measured axes, regional boundaries and geometric exclusions at metropolitan scale."""
from collections import Counter
import gzip,sys,json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
import shapely,pyogrio
from sources import ROOT,CACHE,BBOX,load
from territoire_sources import OUT,features,read,filepath
from implantation import match,point
sys.path.insert(0,str(ROOT/'Outils'/'terrain'))
from relief import Terrain

def geometries(path):
    raw=gzip.open(path,'rb').read() if path.suffix=='.gz' else path.read_bytes()
    try:out=shapely.get_parts(shapely.from_geojson(raw))
    except shapely.errors.GEOSException:
        obj=json.loads(raw)
        def flat(a):
            if a and not isinstance(a[0],(list,tuple)):return a[:2]
            return [flat(k) for k in a if k]
        for t in obj['features']:
            if t.get('geometry'):
                g=t['geometry'];g['coordinates']=flat(g['coordinates'])
        out=np.asarray([shapely.geometry.shape(t['geometry']) for t in obj['features'] if t.get('geometry')],dtype=object)
    return shapely.force_2d(out)
def geoindex(paths,explode=False):
    geos=[geometries(p) for p in paths]
    s=np.concatenate(geos) if geos else np.empty(0,object)
    if explode:s=shapely.get_parts(s)
    return shapely.STRtree(s)
def geomindex(layer):
    pages=load(OUT/(layer+'.json'))['pages']
    return geoindex([filepath(layer,m['offset']) for m in pages],explode=True)
def distances(index,xy):
    out=np.full(len(xy),np.inf)
    if len(index):
        (i,j),d=index.query_nearest(shapely.points(xy),all_matches=False,return_distance=True)
        out[i]=d
    return out
def boundsgeom(bounds):
    return shapely.box(*bounds)
def in_pilot(x,y):
    return (x>=BBOX[0])&(x<BBOX[2])&(y>=BBOX[1])&(y<BBOX[3])
def tile_name(e,n):
    return f'E{int(e)}_N{int(n)}'

class Inventory:
    def __init__(self):
        # Keep the linked public identifiers, not just generated feature numbers.
        props=[];axes=[]
        for f in features('alignements'):
            props.append(f['properties']);axes.append(point(f)[:2])
        a=np.array(axes,dtype=float)
        pids=[];pc=[]
        for f in features('pcrs'):
            pids.append(f['properties']['idobjetvecteur']);pc.append(point(f))
        b=np.array(pc,dtype=float)
        matched,taken,(d,idx)=match(a,b,props)
        self.counts=Counter(inventaire=len(a),pcrs=len(b),appariements=len(matched))
        xy=[];rows=[];exclusions=[]
        for i,p in enumerate(props):
            j=matched.get(i,(None,None))[0]
            x,y=b[j,:2] if j is not None else a[i]
            if p.get('genre') in ('Emplacement libre','Souche',None) or p.get('architecture') in ('Sans arbre',None):
                exclusions.append((x,y))
                self.counts['emplacements_non_plantes']+=1
                continue
            xy.append((x,y))
            rows.append((p['identifiant'],pids[j] if j is not None else 0,p.get('genre'),p.get('essence'),
                float(p.get('hauteurtotale_m') or 0),float(p.get('diametrecouronne_m') or 0),
                float(p.get('hauteurfut_m') or 0),float(p.get('circonference_cm') or 0)/(100*np.pi),
                int((p.get('datereleve') or '0000')[:4]),int(p.get('anneeplantation') or 0)))
        for j in range(len(b)):
            if j in taken:continue
            if d[j]<3.15 or (d[j]<4.7 and props[idx[j]].get('architecture')=='Sans arbre'):
                self.counts['pcrs_proche_alignement']+=1
                continue
            xy.append(b[j,:2]);rows.append((0,pids[j],None,None,0,0,0,0,0,0))
        self.xy=np.array(xy,dtype=float).round(3)
        self.attr=np.array(rows,dtype=[('aid','i8'),('pid','i8'),('genre',object),('essence',object),
                 ('h','f4'),('d','f4'),('stem','f4'),('dbh','f4'),('year','i2'),('plant','i2')])
        self.index=cKDTree(self.xy)
        self.vacant=cKDTree(np.array(exclusions))
        pilots=load(CACHE/'instances.json')
        self.pilot=cKDTree(np.array([[t['e'],t['n']] for t in pilots]))
        self.counts['candidats']=len(self.xy)
    def subset(self,bounds):
        x,y,xm,ym=bounds
        ix=self.index.query_ball_point([(x+xm)*.5,(y+ym)*.5],max(xm-x,ym-y)*.5,p=np.inf,return_sorted=True)
        i=np.asarray(ix,dtype=np.int32)
        px,py=self.xy[i].T
        i=i[(px>=x)&(py>=y)&(px<xm)&(py<ym)]
        return self.xy[i],self.attr[i]

class Context:
    def __init__(self):
        self.inventory=Inventory()
        print('Inventaires',dict(self.inventory.counts),flush=True)
        area=read(ROOT/'Donnees'/'reseau'/'communes.geojson.gz')['features']
        self.names=np.array([p['properties']['insee'] for p in area])
        self.communes=np.array([shapely.force_2d(shapely.geometry.shape(p['geometry'])) for p in area])
        self.boundary=shapely.union_all(self.communes)
        shapely.prepare(self.boundary)
        self.divisions=shapely.STRtree(self.communes)
        self.park=shapely.STRtree(np.r_[geomindex('parcs').geometries,geomindex('canoparcs').geometries])
        self.wall=geomindex('murs')
        self.water=geoindex([ROOT/'Donnees'/'eaux'/f'{k}.geojson.gz' for k in ('surfaces','bdtopo')],True)
        self.buildings=ROOT/'Cache'/'bati'/'empreintes.gpkg'
        self.revisions=ROOT/'Cache'/'bati'/'actualisations'/'comparaison.gpkg'
        self.terrain=Terrain(maxsize=12)
        self.roads=ROOT/'Cache'/'axes'/'masques'
        self.members=set()
        print('Murs',len(self.wall),'Eau',len(self.water),'Parcs',len(self.park),flush=True)
    def districts(self,xy):
        idx=np.full(len(xy),-1,dtype=np.int32)
        if len(xy):
            i,j=self.divisions.query(shapely.points(xy),predicate='intersects')
            idx[i]=j
        return idx
    def domain_tiles(self):
        x,y,xm,ym=self.boundary.bounds
        for e in range(int(x//500)*500,int(xm),500):
            for n in range(int(y//500)*500,int(ym),500):
                if shapely.intersects(self.boundary,shapely.box(e,n,e+500,n+500)):yield e,n
    def blockers(self,bounds):
        x,y,xm,ym=bounds
        coarse=boundsgeom(bounds)
        walls=self.wall.geometries[self.wall.query(coarse)]
        water=self.water.geometries[self.water.query(coarse)]
        if len(water):
            water=shapely.clip_by_rect(water,*bounds)
            water=water[~shapely.is_empty(water)]
            water=shapely.get_parts(water)
        streets=[]
        root=self.roads
        for e in range((x//500)*500,xm,500):
            for n in range((y//500)*500,ym,500):
                path=root/(tile_name(e,n)+'.geojson')
                if path.exists():streets.extend(geometries(path))
        footprints=[]
        inputs=[(self.buildings,'batiments')]
        if self.revisions.exists():inputs.extend([(self.revisions,'ajouts'),(self.revisions,'operation_to_lyon')])
        for path,layer in inputs:
            meta,_,wkb,_=pyogrio.raw.read(path,layer=layer,columns=[],bbox=tuple(bounds))
            assert meta['crs']=='EPSG:2154'
            if len(wkb):footprints.extend(shapely.force_2d(shapely.from_wkb(wkb)))
        return {'chaussee':shapely.STRtree(streets),'bati':shapely.STRtree(footprints),
                'murs':shapely.STRtree(walls),'eau':shapely.STRtree(water)}

