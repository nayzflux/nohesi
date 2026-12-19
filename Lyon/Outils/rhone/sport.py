"""Esplanade du skatepark, profils croisés des bols et terrain de proximité."""
from gradins import *
from scipy.interpolate import LinearNDInterpolator,NearestNDInterpolator
import rasterio
from rasterio.windows import from_bounds
ORIENT=unit(np.array([.893,-.45]))
CROSS=np.array([-ORIENT[1],ORIENT[0]])
START=np.array([-50.53,-3.64])
def coord(u,v):
    return START+np.asarray(u)[...,None]*ORIENT+np.asarray(v)[...,None]*CROSS
def grid_faces(g,step):
    x,y,X,Y=g.bounds
    a,b=np.meshgrid(np.arange(x,X,step),np.arange(y,Y,step))
    tiles=sh.box(a.ravel(),b.ravel(),a.ravel()+step,b.ravel()+step)
    hits=sh.intersection(tiles,g)
    coords=sh.get_coordinates(sh.get_parts(sh.constrained_delaunay_triangles(hits)))
    return coords.reshape(-1,4,2)[:,:3]
def pigment():
    # Orthophoto 5 cm, recadrage exclusivement sur le béton des bols, pas de texture distribuée.
    with rasterio.open(ROOT/'Cache/releves/ortho.tif') as ds:
        win=from_bounds(XY[0]-15,XY[1]+35,XY[0]+5,XY[1]+52,ds.transform).round_offsets().round_lengths()
        pixels=ds.read([1,2,3],window=win).transpose(1,2,0)
        inv=~ds.window_transform(win)
    def colours(p):
        x,y=inv*(p[:,0]+XY[0],p[:,1]+XY[1])
        a=pixels[y.astype(int).clip(0,len(pixels)-1),x.astype(int).clip(0,pixels.shape[1]-1)]
        return np.clip(.92*a+9,24,235).astype(np.uint8)
    return colours
def ring(shape,center,vectors):
    rays=sh.linestrings(np.stack([np.broadcast_to(center,vectors.shape),center+vectors],axis=1))
    hits=sh.intersection(rays,shape.boundary)
    q=sh.get_coordinates(sh.get_geometry(hits,0))
    assert len(q)==len(vectors)
    return q
def bowl(m,outer,base,height,col):
    # Le fond plat est indépendant des deux rayons de raccordement.
    floor=sh.Polygon(base[:,:2])
    center=np.asarray(floor.centroid.coords)[0]
    theta=np.linspace(0,2*np.pi,320,endpoint=False)
    vectors=15*np.column_stack([np.cos(theta),np.sin(theta)])
    rim=ring(outer,center,vectors);low=ring(floor,center,vectors)
    top_z=height(rim)
    z0=np.median(base[:,2])
    # Quart d'ellipse tangent au fond et à la margelle.
    aa=np.linspace(0,np.pi/2,19)
    xy=low[:,None,:]+(rim-low)[:,None,:]*np.sin(aa)[None,:,None]
    h=z0+(top_z-z0)[:,None]*(1.-np.cos(aa))
    vertices=z3(xy,h)
    f=strip_indices(len(theta)+1,len(aa))%(vertices.shape[0]*vertices.shape[1])
    v=vertices.reshape(-1,3)
    m.mesh('concrete','ground',v,f,col(v),direction=Z)
    t=grid_faces(sh.Polygon(low),.14)
    v=z3(t.reshape(-1,2),z0)
    m.mesh('concrete','ground',v,np.arange(len(v)).reshape(-1,3),col(v),direction=Z)
    # Tube de coping en acier légèrement affleurant et reprise sous l'arête.
    lip=z3(rim,top_z-.012)
    bars(m,lip,np.roll(lip,-1,axis=0),.047,[122,119,108],sides=6,caps=False)
    return sh.Polygon(rim)
def court(m,height):
    # Lignes et deux buts placés d'après le levé vertical et les traces au sol.
    def mark(u,v,x,y):
        a,b=coord(u,v),coord(x,y)
        d=unit((b-a)[::-1]*[1,-1])*.033
        path=np.linspace(a,b,int(np.linalg.norm(b-a))//1+1)
        p=z3(path+d,height(path+d)+.008)
        q=z3(path-d,height(path-d)+.008)
        m.loft('paint','decor',p,q,[220,211,198])
    for u in (12.74,24.76):mark(u,.45,u,26.42)
    for v in (.45,13.43,26.42):mark(12.74,v,24.76,v)
    for v,sg in [(.42,-1),(26.42,1)]:
        xa,xb=coord(17.25,v),coord(20.25,v)
        z=np.mean(height(np.array([xa,xb])))
        a,b=z3(xa,z),z3(xb,z)
        top=Z*1.98
        depth=np.r_[CROSS*.82*sg,0.]
        color=[89,88,84]
        for x in [a,b]:
            bars(m,x-.06*Z,x+top,.044,color)
            bars(m,x+depth-Z*.05,x+depth+top,.035,color)
            bars(m,x+top,x+depth+top,.036,color)
            bars(m,x+depth,x,.034,color)
            bars(m,x+top*.68,x+depth,.028,color,sides=5)
        for offset in [np.zeros(3),depth]:
            bars(m,a+offset+top,b+offset+top,.043,color)
        rails=np.linspace(a,b,24)+depth
        bars(m,rails,rails+top,.010,[82,84,86],sides=4,caps=False)
        levels=np.linspace(depth,depth+top,8)
        bars(m,levels+a,levels+b,.010,[82,84,86],sides=4,caps=False)
    for u,v in [(19.3,40.5),(19.3,50.1)]:
        p=coord(u,v);c=z3(p,height(p).item())
        ex=np.r_[ORIENT*.53,0.];ey=np.r_[CROSS*1.5,0.]
        boxes(m,c+Z*.16,ex,ey,Z*.20,[141,136,127],'concrete','barrier')
        boxes(m,c+Z*.37,ex*1.04,ey*1.014,Z*.034,[104,107,105],'metal')
def make(m,parts):
    p=parts['S']
    rim=np.vstack([p[:,1],p[::-1,2]])
    linear=LinearNDInterpolator(rim[:,:2],rim[:,2])
    closest=NearestNDInterpolator(rim[:,:2],rim[:,2])
    def height(xy):
        h=linear(xy)
        return np.where(np.isfinite(h),h,closest(xy))
    plaza=sh.Polygon(rim[:,:2])
    colour=pigment()
    for i,j in [(153213,153461),(153214,152096)]:
        lip=sh.Polygon(fpc(i)[:,:2])
        hole=bowl(m,lip,fpc(j),height,colour)
        assert plaza.buffer(.10).contains(hole)
        plaza=plaza.difference(hole)
    p=grid_faces(plaza,2.)
    m.tri('concrete','ground',z3(p,height(p)),[174,164,151])
    court(m,height)
if __name__=='__main__':
    m=Meshes();make(m,sections())
    print([(a,sum(len(f) for v,f,c,uv in b)) for a,b in m.items.items()])


