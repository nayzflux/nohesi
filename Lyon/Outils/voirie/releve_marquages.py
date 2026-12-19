"""Extraction hors-ligne des bandes blanches sur l'orthophoto 5 cm de la Métropole."""
from emprises import *
import rasterio, rasterio.windows, cv2 as cv
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

def candidats(route):
    result=[]
    sh.prepare(route)
    with rasterio.open(ROOT/'Cache/releves/ortho.tif') as ds:
        if abs(ds.res[0]-.05)>1e-5 or ds.crs.to_epsg()!=2154:raise ValueError('Orthophoto attendue à 5 cm en Lambert-93')
        for y in range(-300,400,100):
            for x in range(-700,700,100):
                if not sh.intersects(route,box(x,y,x+100,y+100)):continue
                w=rasterio.windows.from_bounds(x-8+O[0],y-8+O[1],x+108+O[0],y+108+O[1],ds.transform).round_offsets().round_lengths()
                h=ds.read([1,2,3],window=w,boundless=True)
                b=ds.window_transform(w)
                lum=cv.cvtColor(h.transpose(1,2,0),cv.COLOR_RGB2GRAY)
                local=cv.blur(lum,(27,27))
                bright=(lum>=np.maximum(62,local*1.14+8))
                # Une fermeture de 5 cm relie les marques de peinture érodées.
                mask=cv.morphologyEx(bright.astype(np.uint8),cv.MORPH_CLOSE,np.ones((3,3),np.uint8))
                contours,_=cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)
                for c in contours:
                    if len(c)<3 or cv.contourArea(c)<42:continue
                    box2d=cv.minAreaRect(c)
                    (u,v),(L,W),rot=box2d
                    if L<W:L,W=W,L;rot+=90
                    if L<19 or L>550 or W>15 or W<.8:continue
                    q=(b.c-O[0]+(u+.5)*.05,b.f-O[1]-(v+.5)*.05)
                    if not (x<=q[0]<x+100 and y<=q[1]<y+100):continue
                    if not route.covers(Point(q)):continue
                    rot=(-rot)%180
                    ratio=cv.contourArea(c)/max(1,L*W)
                    if ratio<.38:continue
                    result.append([*q,(L+1)*.05,(W+1)*.05,rot,ratio])
    return np.array(result)

def groupes(bandes):
    i,j=cKDTree(bandes[:,:2]).query_pairs(1.75,output_type='ndarray').T
    angle=np.deg2rad(bandes[:,4])
    v=bandes[j,:2]-bandes[i,:2]
    axis=np.c_[np.cos(angle),np.sin(angle)]
    du=np.abs((v*axis[i]).sum(axis=1))
    dv=np.abs((v*axis[i,::-1]*[1,-1]).sum(axis=1))
    mask=(np.abs(np.cos(angle[i]-angle[j]))>.994)&(du<1.1)&(dv>.69)&(dv<1.45)
    count,labels=connected_components(coo_matrix((np.ones(mask.sum()),(i[mask],j[mask])),shape=(len(angle),len(angle))),directed=False)
    return [bandes[labels==k] for k,n in enumerate(np.bincount(labels)) if n>=3]

def analyser():
    route=wc('chaussees')
    c=candidats(route)
    np.save(CACHE/'candidats.npy',c)
    print('candidats',len(c))
    bandes=c[(c[:,2]>1.8)&(c[:,2]<8)&(c[:,3]>.3)&(c[:,3]<.76)&(c[:,5]>.57)]
    print('bandes',len(bandes))
    groupes_pietons=groupes(bandes)
    print('traversées',len(groupes_pietons))
    result=[]
    for g in sorted(groupes_pietons,key=lambda f:np.mean(f[:,0])):
        x,y=np.mean(g[:,:2],axis=0)
        l,w,angle=np.median(g[:,2:5],axis=0)
        print('%6.2f %6.2f %5.2f %4.2f %6.2f %2d'%(x,y,l,w,angle,len(g)))
        result.append(dict(bandes=np.round(g,4).tolist(),centre=[round(x,3),round(y,3)],longueur=round(l,3),largeur=round(w,3),angle=round(angle,3)))
    save(CACHE/'traversees-mesurees.json',json.dumps(result,ensure_ascii=False,indent=2).encode())

if __name__=='__main__':analyser()

