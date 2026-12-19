"""Planches de diagnostic des raccords du fleuve, en orthophoto avec repères métriques."""
from hautes import *
import rasterio,cv2
from rasterio.windows import Window

EXT=OUT/'extension'
SHEETS=EXT/'diagnostic'
FRAMES={
 'berge-e':((-18.0064,-20.4956),(.887,-.462)),
 'berge-o':((-345.9437,-119.8175),(.906,-.424)),
 'wilson-e':((71.95,477.96),(.999,.050)),
 'wilson-o':((-130.95,488.14),(.999,.050)),
 'mise-eau':((24.,312.),(1.,-.1)),
 'bols':((-50.53,-3.64),(.893,-.45)),
}
def frame(k):
    ref,dx=FRAMES[k]
    u=np.array(dx)/np.linalg.norm(dx)
    return np.array(ref),np.stack([u,[-u[1],u[0]]])
def world(k,p):
    o,m=frame(k)
    return o+np.asarray(p)@m
def local(k,p):
    o,m=frame(k)
    return (np.asarray(p)[...,:2]-o)@m.T
def ortho(p):
    t=Transformer.from_crs(2154,3946,always_xy=True)
    e,n=t.transform(p[...,0]+XY[0],p[...,1]+XY[1])
    rgb=np.zeros((*p.shape[:-1],3),dtype='u1')
    for tile in sorted(LAS.glob('*_5cm_CC46.tif')):
        with rasterio.open(tile) as ds:
            b=ds.bounds
            i=(e>=b.left)&(e<b.right)&(n>=b.bottom)&(n<b.top)
            if not np.any(i):continue
            u,v=~ds.transform*(e[i],n[i])
            x,y=int(max(0,u.min()-1)),int(max(0,v.min()-1))
            endx,endy=int(min(ds.width,u.max()+2)),int(min(ds.height,v.max()+2))
            win=Window(x,y,endx-x,endy-y)
            pixels=ds.read([3,2,1],window=win).transpose(1,2,0)
            rgb[i]=pixels[(v-y).astype('i4'),(u-x).astype('i4')]
    return rgb
def sheet(name,k,bounds,scale=5,trace=True):
    SHEETS.mkdir(parents=True,exist_ok=True)
    x,y,X,Y=bounds
    nx,ny=int((X-x)*scale),int((Y-y)*scale)
    a,b=np.meshgrid(x+(.5+np.arange(nx))/scale,Y-(.5+np.arange(ny))/scale)
    photo=ortho(world(k,np.stack([a,b],axis=-1)))
    def conv(p):return np.rint((np.asarray(p)-[x,Y])*[scale,-scale]).astype('int32')
    if trace:
        for i,path in lines().items():
            pts=local(k,path)
            if not sh.LineString(pts).intersects(sh.box(*bounds)):continue
            if i in (152742,153135,152042):c=(25,218,252)
            elif i in (152668,152265,152268):c=(224,24,235)
            elif i in (152285,152993):c=(213,222,25)
            else:c=(42,140,242)
            cv2.polylines(photo,[conv(pts)],False,c,1,cv2.LINE_AA)
        cv2.polylines(photo,[conv(local(k,sh.get_coordinates(water_body())))],False,(235,90,35),2,cv2.LINE_AA)
    for s in range(x,X,5):
        for t in range(y,Y,5):
            pos=tuple(conv((s,t)))
            cv2.drawMarker(photo,pos,(38,215,252),markerType=0,markerSize=int(scale+1))
            if t%20==0 and s%10==0:cv2.putText(photo,str(s),pos,cv2.FONT_HERSHEY_SIMPLEX,.35,(28,145,244),1,cv2.LINE_AA)
            if s==x+5 and t%10==0:cv2.putText(photo,str(t),pos,cv2.FONT_HERSHEY_SIMPLEX,.40,(180,255,255),1,cv2.LINE_AA)
    cv2.imwrite(str(SHEETS/f'{name}.jpg'),photo,[cv2.IMWRITE_JPEG_QUALITY,94])
    print(name,photo.shape,flush=True)
if __name__=='__main__':
    sheet('ouest','berge-o',(-35,-220,20,20),6)
    sheet('est','berge-e',(-70,-465,25,15),3)
    sheet('est1','berge-e',(-65,-195,15,20),7)
    sheet('est2','berge-e',(-65,-335,15,-150),7)
    sheet('est3','berge-e',(-65,-465,15,-300),7)
    sheet('wilson-o','wilson-o',(-25,-25,25,40),11)
    sheet('wilson-e','wilson-e',(-65,-30,20,40),11)
    sheet('cale','mise-eau',(-20,-20,25,35),12)
    sheet('esplanade','bols',(-5,-5,45,95),9)
