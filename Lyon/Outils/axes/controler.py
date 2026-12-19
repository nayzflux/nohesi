"""Vérification des dalles livrées. Raccords, aires, géométrie et plan des couches."""
from __future__ import annotations
from maillage import *
from argparse import ArgumentParser

def load_tile(folder, row, kind='all_roads'):
    if kind=='all_roads':
        ps,fs,n=[],[],0
        for item in row['files']:
            if item['file'].endswith('_road.npz'):
                with np.load(folder/'meshes'/item['file'],allow_pickle=False) as rec:
                    ps.append(rec['vertices'])
                    fs.append(rec['faces']+n)
                    n+=len(ps[-1])
        if ps:
            return np.vstack(ps),np.vstack(fs)
        return np.empty((0,3)),np.empty((0,3),dtype='int32')
    p = folder/'meshes'/(row['id']+'_'+kind+'.npz')
    if not p.exists() or p.name not in {f['file'] for f in row['files']}:
        return np.empty((0,3)),np.empty((0,3),dtype='int32')
    with np.load(p,allow_pickle=False) as rec:
        return rec['vertices'],rec['faces']


def borders(p,f,bbox):
    edges = boundary(f)
    seg = p[edges]
    out = []
    for i,b in enumerate(bbox):
        side = i%2
        q = seg[np.abs(seg[:,:,side]-b).max(axis=1)<1e-5][:,:,[1-side,2]]
        rev = q[:,1,0]<q[:,0,0]
        q[rev] = q[rev,::-1]
        q = q[np.argsort(q[:,0,0])]
        out.append(q)
    return out


def compare(x,y):
    # Distance d'une rive à celle située dans la dalle voisine. Stratification
    # des différents niveaux conservée même quand deux chaussées se recouvrent.
    if not len(x):
        return 0.,0.,[]
    if not len(y):
        return float(np.sum(x[:,1,0]-x[:,0,0])),0.,[]
    lost = 0.
    maxerr = 0.
    defects = []
    for seg in x:
        lo,hi = seg[:,0]
        if hi-lo<1e-7:
            continue
        overlap = y[(y[:,0,0]<hi-1e-7)&(y[:,1,0]>lo+1e-7)]
        knots = np.unique(np.r_[lo,overlap[:,:,0].ravel().clip(lo,hi),hi])
        for a,b in zip(knots[:-1],knots[1:]):
            if b-a<1e-7:
                continue
            matches = overlap[(overlap[:,0,0]<=a+1e-7)&(overlap[:,1,0]>=b-1e-7)]
            if not len(matches):
                lost += b-a
                defects.append([float(a),float(b),None])
                continue
            z = np.interp([a,b],seg[:,0],seg[:,1])
            err = min(np.abs(z-np.interp([a,b],s[:,0],s[:,1])).max() for s in matches)
            maxerr = max(maxerr,float(err))
            if err>.004:
                defects.append([float(a),float(b),float(err)])
    return lost,maxerr,defects


def validate(folder, index):
    edges = {}
    totals = defaultdict(float)
    thick = []
    for row in index['tiles']:
        bbox = row['bbox']
        v,f = load_tile(folder,row)
        assert np.isfinite(v).all()
        assert len(f) == sum(x['faces'] for x in row['levels'].values())
        edges[tuple(bbox[:2])] = borders(v,f,bbox)
        totals['road_vertices'] += len(v)
        totals['road_faces'] += len(f)
        if not len(f):
            continue
        assert np.min(v[:,0]) >= bbox[0]-1e-5 and np.max(v[:,0])<=bbox[2]+1e-5
        assert np.min(v[:,1]) >= bbox[1]-1e-5 and np.max(v[:,1])<=bbox[3]+1e-5
        n = np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
        assert np.all(n[:,2]>0)
        totals['road_m2'] += n[:,2].sum()*.5
        for level,data in row['levels'].items():
            totals['area_level_'+level] += data['area_m2']
            totals['slope_gt_20_area'] += data['slope_gt_20_area']
            totals['slope_gt_40_area'] += data['slope_gt_40_area']
            totals['decal_faces'] += data.get('decal_faces',0)
            if data['slope_gt_20_area']>=10.:
                thick.append((row['id'],level,data['slope_gt_20_area'],data['slope_gt_40_area']))
        totals['terrain_samples'] += row['terrain_samples']
        totals['terrain_requests'] += row['terrain_requests']
    seams = []
    maxerr = 0.
    for (x,y),sides in edges.items():
        for side,key in enumerate([(x+TILE,y),(x,y+TILE)]):
            if key not in edges:
                continue
            totals['seams'] += 1
            q,p = sides[side+2],edges[key][side]
            totals['seam_segments'] += len(q)
            totals['seam_extent_m'] += (q[:,1,0]-q[:,0,0]).sum()
            a,b,d = compare(q,p)
            e,f,g = compare(p,q)
            maxerr = max(maxerr,b,f)
            totals['seam_unpaired_m'] += a+e
            if a+e>.001 or max(b,f)>.004:
                seams.append(dict(x=x,y=y,side=side,adjacent=key,missing_m=a+e,max_z=max(b,f),errors=(d+g)[:24]))
    totals['seam_max_vertical_m'] = maxerr
    thick.sort(key=lambda t:-t[2])
    report = dict(tiles=len(index['tiles']),totals=dict(totals),seams=seams,slope=thick)
    json_out(folder/'controle.json',report)
    print('Contrôle',len(index['tiles']),'dalles',dict(totals))
    print(len(seams),'coutures non identiques',str(seams[:2])[:500])
    print(len(thick),'pentes notables',thick[:3])


def plan(folder,index,bbox,scale):
    import cv2
    x0,y0,x1,y1=bbox
    size = int(round((y1-y0)*scale)),int(round((x1-x0)*scale))
    if max(size)>8192:
        raise ValueError('Plan trop grand')
    canvas=np.full((*size,3),[47,40,32],dtype='uint8')
    def coords(p):
        return np.rint((p[:,:2]-[x0,y1])*[scale,-scale]).astype('int32')
    def show(mask,col):
        for p in polygons(mask):
            cv2.fillPoly(canvas,[coords(sh.get_coordinates(r)+O) for r in [p.exterior,*p.interiors]],col)
    show(geom_in(ROOT/'Cache/rhone/masque.geojson'),(114,88,36))
    show(geom_in(ROOT/'Cache/voirie/masque.geojson'),(99,95,85))
    show(geom_in(ROOT/'Cache/voirie/chaussees.geojson'),(142,140,130))
    show(geom_in(ROOT/'Cache/pont/masque.geojson'),(133,128,121))
    focus=sh.box(*bbox)
    for row in index['tiles']:
        if not focus.intersects(sh.box(*row['bbox'])):
            continue
        for name,base in [('all_roads',(111,104,97)),('stone_ground',(141,161,185)),('paint_decal',(206,232,250))]:
            v,f=load_tile(folder,row,name)
            if not len(f):continue
            p=coords(v)
            tris=p[f]
            col=np.tile(base,(len(f),1))
            if name=='all_roads':
                n=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
                grade=np.linalg.norm(n[:,:2],axis=1)/np.maximum(n[:,2],1e-6)
                col[grade>.12]=[61,153,206]
                col[grade>.20]=[68,79,240]
            for t,c in zip(tris,col):
                cv2.fillConvexPoly(canvas,t,tuple(int(a) for a in c))
    cv2.imwrite(str(folder/'plan.png'),canvas)

if __name__=='__main__':
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('--test',action='store_true')
    ap.add_argument('--draft',action='store_true')
    ap.add_argument('--plan',nargs=4,type=int)
    ap.add_argument('--scale',type=float,default=2.)
    args=ap.parse_args()
    folder=CACHE/('tests' if args.test else 'brouillon' if args.draft else '')
    index=json.loads((folder/'index.json').read_bytes())
    validate(folder,index)
    if args.plan:
        plan(folder,index,args.plan,args.scale)


