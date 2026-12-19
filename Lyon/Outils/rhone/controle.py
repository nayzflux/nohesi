"""Audit des NPZ publics et des raccords dans le plan horizontal."""
from surface import *
from fleuve import body,others
import argparse

def files(directory):
    for path in directory.glob('*.npz'):
        with np.load(path,allow_pickle=False) as d:
            yield path.stem,d['vertices']-[*XY,0.],d['faces'],str(d['role']),str(d['material']),d['color']
def footprint(v,f):
    p=v[f,:2]
    g=sh.polygons(p)
    g=g[sh.area(g)>1e-8]
    blank=sh.Polygon()
    if not len(g):return blank
    return sh.union_all(g,grid_size=.003)
def check_risers(q,n):
    # Nez de la terrasse basse devant le miroir. Le retour transversal se voit vers le sud.
    from hautes import fpc
    ref=fpc(153325)
    vertical=(np.abs(n[:,2])<1e-10)&(q[:,:,2].max(axis=1)>165.14)&(q[:,:,2].min(axis=1)<165.08)
    count=0
    worst=1.
    for a,b in zip(ref[:-1],ref[1:]):
        edge=(b-a)*[1.,1.,0.]
        side=unit(np.cross(Z,edge))
        offset=q-a
        u=offset@unit(edge)
        k=vertical&((np.abs(offset@side)<.002).all(axis=1))&(u.min(axis=1)>-.002)&(u.max(axis=1)<np.linalg.norm(edge)+.002)
        align=unit(n[k])@side
        assert len(align) and np.all(align>.999),'Contremarche du miroir absente ou retour inverse'
        count+=len(align)
        worst=min(worst,float(align.min()))
    return dict(gid=153325,segments=len(ref)-1,triangles=count,cos_min=worst)

def audit(seams=True):
    banks=[]
    reports={}
    bounds=sh.box(-355,-121.,100.,478.)
    for name,v,f,role,mat,col in files(OUT/'meshes'):
        assert v.dtype==np.float64 and f.dtype==np.int32 and col.dtype==np.uint8
        assert np.isfinite(v).all() and (f>=0).all() and f.max()<len(v)
        q=v[f]
        n=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]);size=np.linalg.norm(n,axis=1)
        assert np.min(size)>1e-6
        if mat=='water':
            assert (n[:,2]>0).all()
            with np.load(OUT/f'meshes/{name}.npz',allow_pickle=False) as d:
                uv=d['uv'][f].astype('f8')
                det=np.linalg.det(uv[:,1:]-uv[:,:1])/n[:,2]
                assert np.isfinite(uv).all() and (det>0).all()
                reports['uv_water']=dict(min=float(det.min()),max=float(det.max()))
        if name=='stone_barrier':reports['retour_miroir']=check_risers(q,n)
        if role=='ground':assert (n[:,2]>=-1e-8).all()
        if seams and (role!='decor' or mat=='water'):
            banks.append(footprint(v,f))
        reports[name]=dict(vertices=len(v),triangles=len(f),surface_m2=float(size.sum()/2),
            downward_faces=int((n[:,2]/size<-.02).sum()),projected_m2=float(np.abs(n[:,2]).sum()/2))
        print(name,reports[name]['downward_faces'],'bas',flush=True)
    mask=sh.union_all([geometry(f) for f in json.loads((OUT/'masque.geojson').read_text('utf-8'))['features']])
    assert mask.is_valid and mask.intersection(others()).area<1e-3
    wet=sh.union_all([geometry(f) for f in json.loads((OUT/'masque-eau.geojson').read_text('utf-8'))['features']])
    assert wet.is_valid and wet.intersection(others()).area<1e-3
    assert wet.difference(body().buffer(.002)).area<1e-3
    reports['masks']=dict(eau_m2=wet.area,complet_m2=mask.area,autres_ponts_m2=mask.intersection(others()).area)
    if seams:
        coverage=sh.union_all(banks,grid_size=.005)
        diff=mask.intersection(bounds).difference(coverage)
        for g in sorted(sh.get_parts(diff),key=lambda p:-p.area)[:20]:
            if g.area>.01:print(round(g.area,3),np.round(g.bounds,2),flush=True)
        print('Résidu horizontal',diff.area)
        if diff.area>1e-3:
            write_geom(sh.buffer(sh.buffer(diff,.02),-.02),'ecarts')
        reports['seams']=dict(area_m2=diff.area,apres_marge_2cm_m2=sh.buffer(diff,-.02).area,
            max_piece_m2=max((g.area for g in sh.get_parts(diff)),default=0.))
    (OUT/'controle.json').write_text(json.dumps(reports,indent=2),encoding='utf-8')
if __name__=='__main__':audit()

