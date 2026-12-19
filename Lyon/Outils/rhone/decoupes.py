"""Contrôle métrique orienté dans les axes du bâti à partir de l'ortho Grand Lyon."""
from plan import *
from rasterio.windows import from_bounds
def rectify(ori,ex,ey,bounds,name,px=9):
    u,v,w,h=bounds
    nx,ny=int((w-u)*px),int((h-v)*px)
    x,y=np.meshgrid(np.linspace(u,w,nx),np.linspace(h,v,ny))
    e=x*ex[0]+y*ey[0]+ori[0]+XY[0]
    n=x*ex[1]+y*ey[1]+ori[1]+XY[1]
    with rasterio.open(ROOT/'Cache/releves/ortho.tif') as ds:
        win=from_bounds(e.min()-1,n.min()-1,e.max()+1,n.max()+1,ds.transform).round_offsets().round_lengths()
        im=np.ascontiguousarray(ds.read([3,2,1],window=win).transpose(1,2,0))
        c,r=~ds.window_transform(win)*(e,n)
        out=cv2.remap(im,c.astype('f4')-.5,r.astype('f4')-.5,cv2.INTER_LINEAR)
    def conv(xy):return np.rint((np.asarray(xy)-[u,h])*[px,-px]).astype('int32')
    for s in range(u,w,5):
        for t in range(v,h,5):
            p=tuple(conv((s,t)));cv2.drawMarker(out,p,(55,183,250),markerType=0,markerSize=6)
            if (t%20==0):cv2.putText(out,str(s),p,cv2.FONT_HERSHEY_SIMPLEX,.36,(20,110,220),1,cv2.LINE_AA)
            if (s==u+5 and t%20!=0):cv2.putText(out,str(t),p,cv2.FONT_HERSHEY_SIMPLEX,.36,(170,240,240),1,cv2.LINE_AA)
    cv2.imwrite(str(OUT/(name+'.png')),out)
axes={
    'est-sud':((-50.53,-3.64),(.893,-.45),(-25,-15,45,90)),
    'est-1':((.61,113.05),(.955,-.296),(-30,-10,45,105)),
    'est-2':((32.23,203.82),(.987,-.16),(-40,-10,40,120)),
    'ouest':((-285.32,16.39),(.894,-.447),(-15,-25,30,45)),
    'ouest-nord':((-200.,190.),(.965,-.262),(-25,-10,15,120)),
    'culée-est':((-18.29,76.71),(.928,-.3726),(-25,-25,55,60))
}
if __name__=='__main__':
    for name,(ori,ex,bounds) in axes.items():
        rectify(ori,ex,(-ex[1],ex[0]),bounds,name,11)
