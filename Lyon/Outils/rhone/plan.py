"""Plan de contrôle en Lambert-93. Toutes les cotes sont relatives à 843000,6519000."""
from nuage import *
import cv2,rasterio
def local(k):
    return json.loads((ROOT/f'Donnees/rhone/{k}.geojson').read_text('utf-8'))['features']
def basemap(bounds,px=3,ortho=False,labels=True):
    a,b,c,d=bounds
    h,w=round((d-b)*px),round((c-a)*px)
    im=np.zeros((h,w,3),np.uint8)
    im[:]=(39,32,28)
    if ortho:
        from rasterio.windows import from_bounds
        with rasterio.open(ROOT/'Cache/releves/ortho.tif') as ds:
            window=from_bounds(a+XY[0],b+XY[1],c+XY[0],d+XY[1],ds.transform)
            im=np.ascontiguousarray(ds.read([3,2,1],window=window,out_shape=(3,h,w),resampling=rasterio.enums.Resampling.average).transpose(1,2,0))
    def conv(xy):return np.rint((np.asarray(xy)-[a,d])*[px,-px]).astype('int32')
    def lines(coords,col,t=1):
        cv2.polylines(im,[conv(coords)],False,col,t,lineType=cv2.LINE_AA)
    def grid(step=25,col=(64,64,64),note=True):
        for x in range(a,c,step):
            if note:lines([(x,b),(x,d)],col)
            for y in range(b+step,d,step*4):
                cv2.putText(im,str(x),tuple(conv((x,y))),cv2.FONT_HERSHEY_SIMPLEX,.45,(200,220,220),1,cv2.LINE_AA)
        for y in range(b,d,step):
            if note:lines([(a,y),(c,y)],col)
            for x in range(a,c,step*4):
                cv2.putText(im,str(y),tuple(conv((x,y))),cv2.FONT_HERSHEY_SIMPLEX,.45,(200,200,220),1,cv2.LINE_AA)
    if labels:grid()
    return im,lines,grid
def plan(bounds,px,name,overlay=False):
    im,lines,grid=basemap(bounds,px,overlay,not overlay)
    box=sh.box(*bounds)
    def draw(geom,col,t=1):
        if not geom.intersects(box): return
        if geom.geom_type=='MultiPolygon':geom=geom.boundary
        for line in sh.get_parts(geom.intersection(box)):
            coords=sh.get_coordinates(line)
            if len(coords)>1:lines(coords,col,t)
    if not overlay:
        for f in load('limitevoiriepcrs'):draw(geometry(f),(70,75,90))
        for f in load('fpclignerupture'):
            props=f['properties']
            if props['type']=='MUR':draw(geometry(f),(0,128,255),2)
            elif props['type']=='ROUTE':draw(geometry(f),(90,210,210))
        for f in local('murpcrs'):draw(geometry(f),(0,240,128),2)
        for f in local('marcheescalierpcrs'): draw(geometry(f),(150,100,255))
        for f in load('fpcpont'):draw(geometry(f),(80,240,220),2)
        draw(water_body().boundary,(250,140,0),2)
    else:grid(step=25,note=False)
    cv2.imwrite(str(OUT/(name+'.png')),im)
if __name__=='__main__':
    plan((-375,-125,125,500),2,'plan')
    if (ROOT/'Cache/releves/ortho.tif').exists():
        plan((-375,-125,125,500),2,'plan-photo',True)
