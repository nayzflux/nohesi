"""Contrôle du calage des passages sur l'orthophoto, à l'échelle de la bande peinte."""
from passages import *
from shapely import affinity
import rasterio,cv2 as cv
def score(mask,img,dx,dy):
    return float((mask*img[dy:dy+mask.shape[0],dx:dx+mask.shape[1]]).sum())

def recalage():
    bandes,zones=passages()
    result=[]
    montage=[]
    with rasterio.open(ROOT/'Cache/releves/ortho.tif') as ds:
        for i,z in enumerate(components(zones)):
            x,y=np.round(z.centroid.coords[0]).astype(int)
            m=Map((x-20,y-20,x+20,y+20),20)
            xy=np.tile(O,2)+m.box.bounds
            w=rasterio.windows.from_bounds(*xy,ds.transform)
            rgb=ds.read([3,2,1],window=w,out_shape=(3,m.h,m.w),boundless=True,resampling=rasterio.enums.Resampling.bilinear)
            image=np.ascontiguousarray(rgb.transpose(1,2,0))
            gray=cv.cvtColor(image,cv.COLOR_BGR2GRAY).astype(np.float32)
            signal=np.clip(gray-cv.GaussianBlur(gray,(0,0),5.),-55,55)
            mask=Map((x-13,y-13,x+13,y+13),20)
            mask.image[:]=0
            groupe=[q for q in bandes if z.covers(q.centroid)]
            for q in groupe:mask.draw(q,(255,255,255),1,1,True)
            kernel=mask.image[:,:,0].astype(np.float32)/255
            kernel/=np.sum(kernel)
            match=cv.matchTemplate(signal,kernel,cv.TM_CCORR)
            centre=match[140,140]
            yy,xx=np.mgrid[-140:141,-140:141]
            prior=match-.002*np.hypot(xx,yy)
            iy,ix=np.unravel_index(np.argmax(prior),match.shape)
            dx=(ix-140)*.05
            dy=(140-iy)*.05
            result.append(dict(centre=[int(x),int(y)],decalage=[float(dx),float(dy)],avant=round(float(centre),2),apres=round(float(match[iy,ix]),2)))
            print(i,x,y,'%.2f %.2f (%.1f -> %.1f)'%(dx,dy,centre,match[iy,ix]),flush=True)
            m.image=image
            for q in groupe:m.draw(affinity.translate(q,dx,dy),(20,203,251),2,.9)
            mini=cv.resize(m.image[90:-90,90:-90],(168,168),interpolation=cv.INTER_AREA)
            cv.putText(mini,str(i),(6,20),cv.FONT_HERSHEY_SIMPLEX,.46,(20,215,251),1,cv.LINE_AA)
            montage.append(mini)
    while len(montage)%5:montage.append(np.zeros_like(mini))
    cv.imwrite(str(CACHE/'passages-cales.jpg'),np.vstack([np.hstack(montage[i:i+5]) for i in range(0,len(montage),5)]))
    save(CACHE/'calage.json',json.dumps(result,ensure_ascii=False,indent=2).encode())
if __name__=='__main__':recalage()

