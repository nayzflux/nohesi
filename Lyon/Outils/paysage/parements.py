"""Masque planimétrique indépendant du LOD des triangles sous les ouvrages de rive."""
from grilles import *
import shapely as sh
from rasterio.features import rasterize
from quais import berges,courmont,transversal
from rasterio.transform import from_origin

# 655,36 mètres de côté. Le seuil 1/2 est l'isocourbe recherchée.
X0=842528.
Y0=6519508.
DIM=4096
PAS=.16
RAYON=.8
MARGE=.074
DEST=OUT/'materiaux'

def raster(poly):
    bb=sh.box(X0-RAYON,Y0-PAS*DIM-RAYON,X0+PAS*DIM+RAYON,Y0+RAYON)
    troncon=sh.intersection(bb,poly)
    m=rasterize([(troncon,1)],out_shape=(DIM,DIM),transform=from_origin(X0,Y0,PAS,PAS),dtype='uint8')
    sh.prepare(troncon)
    k=2*(int(np.ceil((RAYON+MARGE)/PAS))+2)+1
    bande=cv2.morphologyEx(m,cv2.MORPH_GRADIENT,np.ones((k,k),'uint8'))
    j,i=np.nonzero(bande)
    lines=sh.get_parts(sh.boundary(troncon))
    seg=[]
    for l in lines:
        pts=sh.get_coordinates(l)
        seg.append(np.stack([pts[:-1],pts[1:]],axis=1))
    index=sh.STRtree(sh.linestrings(np.concatenate(seg)))
    x,y=X0+(i+.5)*PAS,Y0-(j+.5)*PAS
    pair,d=index.query_nearest(sh.points(x,y),all_matches=False,return_distance=True)
    if len(d)!=len(x):raise ValueError('Échantillons de contour perdus')
    out=m*255
    dist=np.empty(len(d))
    dist[pair[0]]=d
    value=np.where(sh.intersects_xy(troncon,x,y),dist,-dist)+MARGE
    out[j,i]=np.rint(np.clip(value/(2*RAYON)+.5,0,1)*255).astype('uint8')
    # La texture de masque doit rester à zéro hors de l'emprise même en mode Clamp.
    marge=16
    out[:marge]=0;out[-marge:]=0;out[:,:marge]=0;out[:,-marge:]=0
    return out

def bilineaire(mask,xy):
    e,n=xy.T
    i=(e-X0)/PAS-.5
    j=(Y0-n)/PAS-.5
    if np.min(i)<0 or np.min(j)<0 or np.max(i)>=DIM-1 or np.max(j)>=DIM-1:
        raise ValueError('Hors emprise du masque')
    a=i.astype(int);b=j.astype(int)
    i-=a;j-=b
    return ((1.-j)*((1.-i)*mask[b,a]+i*mask[b,a+1])+j*((1.-i)*mask[b+1,a]+i*mask[b+1,a+1]))/255.

def produire():
    DEST.mkdir(parents=True,exist_ok=True)
    polygone=berges.fond()
    m=raster(polygone)
    ref=courmont()
    tests={'Courmont':dict(tests=len(ref),unmasked=int(np.sum(bilineaire(m,ref)<.5)))}
    for l,r in [(0,'Presquile'),(1,'Guillotiere')]:
        p=transversal(l,[.01,.04,.08,.15,.25,.5,1.]).reshape(-1,2)
        dedans=sh.intersects_xy(polygone,*p.T)
        tests[r]={'tests':int(dedans.sum()),'unmasked':int(np.sum(bilineaire(m,p[dedans])<.5))}
        dehors=transversal(l,[-.28,-.38,-.50]).reshape(-1,2)
        terres=~sh.intersects_xy(sh.buffer(polygone,.215),*dehors.T)
        tests[r]['outside_checks']=int(terres.sum())
        tests[r]['outside_spurious_holes']=int(np.sum(bilineaire(m,dehors[terres])>=.5))
    if any(v['unmasked'] or v.get('outside_spurious_holes',0) for v in tests.values()):
        raise ValueError(tests)
    ok,encoded=cv2.imencode('.png',m,[cv2.IMWRITE_PNG_COMPRESSION,6])
    if not ok:raise OSError('Échec encodage PNG')
    out=DEST/'T_ReculRhone.png'
    ecrire(out,encoded.tobytes())
    if not np.array_equal(cv2.imread(str(out),cv2.IMREAD_UNCHANGED),m):raise ValueError('PNG altéré')
    meta={'file':livrable(out),'crs':'EPSG:2154','size':[DIM,DIM],
          'top_left_l93_m':[X0,Y0],'ue_xy_cm':[round((X0-PROJECT_ORIGIN[0])*100),round((PROJECT_ORIGIN[1]-Y0)*100)],
          'side_cm':round(DIM*PAS*100),'texel_m':PAS,'signed_range_m':[-RAYON,RAYON],
          'outside_margin_m':MARGE,'uint8_cutoff':127.5,'white':'exclude landscape',
          'srgb':False,'mips':False,'sampler':'bilinear clamp','tests':tests}
    ecrire(DEST/'T_ReculRhone.json',meta)
    print(meta)

if __name__=='__main__':produire()
