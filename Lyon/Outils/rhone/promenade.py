"""Promenades de rive gauche, chemin cycles et lame d'eau des terrasses."""
from gradins import *
from fleuve import body
from scipy.interpolate import PchipInterpolator
from functools import lru_cache

@lru_cache
def edge():
    coords=sh.get_coordinates(body())
    q=coords[(coords[:,0]>-120.)&(coords[:,1]>-70)&(coords[:,1]<520.)]
    q=q[np.argsort(q[:,1])]
    return q
def water_x(y):
    # Tronçon supérieur du Rhône modélisé en rive gauche.
    r=edge()
    return np.interp(y,r[:,1],r[:,0])
def height_shore(y):
    return np.interp(y,[-25,12,60,78,100,136,182,205,230,256,280,300,307],
                    [163.47,163.49,163.48,163.49,163.52,163.54,163.54,163.61,163.71,163.80,163.88,163.938,163.974])
def bridge_link(parts):
    a=parts['S1'][-1,0];b=parts['N0'][0,0]
    line=np.array([a,[-15.04,70.63,163.91],[-17.83,75.93,163.90],
        [-15.87,82,163.89],[-13.55,87,163.88],[-11.26,93,163.89],
        [-9.46,98,163.91],[-6.74,104.7,163.93],b])
    return refine(line,1.35)
def shore_path(a):
    s=a[:,1]
    y=s+np.interp(s,[-10,25,65,84,108,148,200,258.25,300.46],
        [5.4,6.1,7.6,6.8,6.55,7.2,5.15,4.76,3.8])
    edge_x=water_x(y)
    offset=np.interp(y,[-8,60,110,150,182,260,300,308],[.39,.42,.49,.95,1.22,1.33,1.48,1.52])
    ground=z3(np.c_[edge_x+offset,y],height_shore(y))
    foot=z3(np.c_[edge_x,y],161.77)
    return foot,ground
def band(a,b,dist,h=None):
    f=np.broadcast_to(dist,len(a))/np.linalg.norm(b[:,:2]-a[:,:2],axis=1)
    p=a+(b-a)*f[:,None]
    return p if h is None else z3(p,h)
def edge_wall(m,low,p):
    dz=p[:,2]-low[:,2]
    base=z3(low,162.33)
    wet=base+(p-base)*.28
    lip=p-.11*Z
    for a,b,col in [(low,base,[81,78,71]),(base,wet,[91,93,74]),(wet,lip,[135,129,117]),(lip,p,[154,141,121])]:
        m.loft('stone','barrier',a,b,col,[-1.,0.,0.])
def near(m,a):
    low,p=shore_path(a)
    edge_wall(m,low,p)
    t=a[:,1];w=np.linalg.norm(p[:,:2]-a[:,:2],axis=1)
    z=p[:,2]
    v=np.interp(t,[-9,15,54,75,105,117,185,203,246,258.25],[3.25,3.41,4.42,4.82,5.8,6.29,6.31,6.10,6.15,6.2])
    d=np.minimum(v,w-5.8)
    h=z+np.interp(t,[-9,60,100,150,200,250],[.071,.102,.127,.164,.174,.167])
    p1=band(p,a,.29,z+.003)
    p2=band(p,a,.91,z+.015)
    p3=band(p,a,d-.66,h-.014)
    p4=band(p,a,d-.32,h-.005)
    p5=band(p,a,d,h)
    p6=band(p,a,d+3.46,h+.061)
    p7=band(p,a,d+3.98,h+.072)
    for x,y,c,mat in [
        (p,p1,[133,121,111],'stone'),(p1,p2,[181,168,152],'concrete'),
        (p2,p3,[191,182,167],'concrete'),(p3,p4,[146,134,116],'paving'),
        (p4,p5,[163,149,137],'paving'),(p5,p6,[105,99,94],'asphalt'),
        (p6,p7,[156,142,125],'paving')]:
        tread(m,x,y,c,mat)
    # Joints transversaux relevés sur la promenade, pas approximé à 3,60 m.
    length=chain(p3)
    if length[-1]>4.:
        stations=np.arange(1.62,length[-1]-.02,3.60)
        increments=stations[:,None]+[-.009,.009]
        cuts=[]
        for path in [p1,p2,p3]:
            q=np.stack([np.interp(increments,length,col) for col in path.T],axis=-1)
            cuts.append(q+Z*.005)
        v=np.stack(cuts,axis=1)
        f=np.arange(len(v))[:,None,None]*6+strip_indices(3,2)
        m.mesh('stone','decor',v,f,[119,109,96],direction=Z)
    return p,p7
def grate(m,left,right):
    # Franchissement sur caillebotis avec longerons et bandes antidérapantes.
    tread(m,left,right,[75,78,79],'metal')
    tint=[130,132,131]
    for v in np.linspace(.035,.965,4):
        p=left*(1-v)+right*v
        bars(m,p[0]+Z*.015,p[-1]+Z*.015,.021,tint,sides=5)
    width=np.linalg.norm(left[-1]-right[-1])
    for u in np.linspace(0,1,int(width)+1):
        p=left*(1-u)+right*u
        bars(m,p[0]+Z*.021,p[-1]+Z*.021,.017,[156,154,144],sides=5)
    for a,b in zip(np.linspace(0,1,6)[:-1],np.linspace(0,1,6)[1:]):
        p=left[0]*(1-a)+left[-1]*a
        q=right[0]*(1-a)+right[-1]*a
        bars(m,p+Z*.018,q+Z*.018,.021,tint,sides=5)
def basin(m,p,a,left,right,name):
    ll=left.copy();rr=right.copy()
    if name in ('N0','NC','S1'):
        grate(m,left,right)
        return
    wet=name in ('N','N2')
    if name=='N':
        h=np.full(len(p),163.729)
    elif name=='N2':
        h=163.818+np.maximum(0,(a[:,1]-211)*.007)
    else:
        h=np.full(len(p),163.542)
    # Le fond du bassin est toujours plus bas que ses deux rives, y compris au raccord nord.
    if name not in ('N','N2'):
        h=np.minimum(h,np.minimum(left[:,2],right[:,2])-.028)
    ll[:,2]=h;rr[:,2]=h
    for u,v,normal in [(ll,left,[1.,0,0]),(rr,right,[-1.,0,0])]:
        m.loft('stone','barrier',u,v,[145,133,117],normal)
    if name=='N':
        tread(m,ll,rr,[77,92,91],'basin')
    elif name=='N2':
        k=np.searchsorted(a[:,1],211.)+1
        ll[:k,2]=rr[:k,2]=163.818
        tread(m,ll[:k],rr[:k],[84,98,94],'basin')
        tread(m,ll[k-1:],rr[k-1:],[130,126,113],'concrete')
    else:
        k=max(1,int(np.searchsorted(a[:,1],46.)))
        tread(m,ll[:k+1],rr[:k+1],[153,145,131],'concrete')
        tread(m,ll[k:],rr[k:],[97,102,94],'basin')
    for k,j in [(0,1),(-1,-2)]:
        out=p[j]-p[k]
        m.loft('stone','barrier',np.array([ll[k],rr[k]]),np.array([left[k],right[k]]),[158,141,125],out)
def apron(m,p,a,name,boulders):
    if name=='pont':
        curb=band(a,p,1.1,a[:,2]-.01)
        low=z3(curb,curb[:,2]-.14)
        tread(m,p,low,[178,166,151])
        m.loft('stone','barrier',low,curb,[133,124,111],[-1.,0.,0.])
        tread(m,curb,a,[146,137,123],'paving')
        for s in (4.,13.,23.,31.):
            start=sample(p,s);end=sample(low,s)
            d=unit(sample(p,s+.2)-start)*.016
            tread(m,np.array([start-d,start+d])+Z*.005,np.array([end-d,end+d])+Z*.005,[101,96,86],'stone')
        return
    w=np.linalg.norm(a[:,:2]-p[:,:2],axis=1)
    north=name[0]=='N'
    if north:
        right_width=np.interp(a[:,1],[108,156,178,200,204,258],[1.68,1.86,2.62,3.54,2.68,5.90])
        left_width=np.interp(a[:,1],[108,151,202,230,258],[.14,.28,.35,5.8,11.44])
        if name=='N2':
            frame=np.array([[.987,.16],[-.16,.987]])
            x,s=((a[:,:2]-[32.23,203.82])@frame).T
            start=(p[:,:2]-[32.23,203.82])@frame[:,0]
            right_width=x-(-2.70+.015*s)
            left_width=-15.58+.210*s-start
    else:
        right_width=np.interp(a[:,1],[-9,-4,30,65],[1.25,1.61,1.72,1.87])
        left_width=np.full(len(a),.21)
    right_width=np.minimum(w*.4,right_width)
    left_width=np.minimum(w-right_width-.38,left_width)
    left=band(p,a,left_width,p[:,2]+.012)
    if name=='N2':
        # La piste de raccord se relève avant de rejoindre la rampe mesurée.
        left[:,2]=np.maximum(left[:,2]+np.clip((s-23.)/33.,0.,1.)*.57,163.86)
    elif name=='N':
        left[:,2]=np.maximum(left[:,2],163.766)
    right=band(a,p,right_width,a[:,2]-.016)
    tread(m,p,left,[161,149,132],'stone')
    tread(m,right,a,[149,140,126],'paving')
    basin(m,p,a,left,right,name)
    if name=='N2':
        # Branchement montant du chemin au nord du miroir.
        k=np.searchsorted(s,36.)
        if k<len(a)-1:
            target=np.interp(s,[36.,43.,47.,52.,56.],[-14.3,-10.65,-9.03,-6.72,-4.55])
            ratio=np.clip((target-start)/np.maximum(.05,left_width),.006,.995)[:,None]
            aa=(p+(left-p)*ratio)[k:]+Z*.006
            dd=np.linalg.norm((aa-p[k:])[:,:2],axis=1)
            ww=np.minimum(2.07,np.maximum(.015,dd-.08))
            bb=band(aa,p[k:]+Z*.006,ww)
            m.loft('asphalt','decor',aa,bb,[107,102,98])
            boulders['jonction']=np.array([bb[-1],aa[-1]])


    # Fermer le dessous des caillebotis avec une joue de rive. La face de
    # l'îlot intérieur est portée par le bassin correspondant.
    if name in ('N0','NC','S1'):
        for i,j in [(0,1),(-1,-2)]:
            edge=np.stack([p[i],left[i],right[i],a[i]])+unit(p[j]-p[i])*.012
            m.loft('stone','barrier',edge-Z*.28,edge,[111,101,93],edge[0]-p[j])
    boulders[name]=(left,right)
def make(m,parts):
    lake={}
    paths={}
    for name in ('S0','S','S1','pont','N0','N','NC','N2'):
        a=parts[name][:,0] if name!='pont' else bridge_link(parts)
        shore,p=near(m,a)
        apron(m,p,a,name,lake)
        paths[name]=(shore,p,a)
    return paths,lake
if __name__=='__main__':
    m=Meshes();p=sections()
    paths,lake=make(m,p)
    for name,(shore,b,a) in paths.items():
        w=np.linalg.norm(a[:,:2]-b[:,:2],axis=1)
        print(name,round(w.min(),1),round(w.max(),1),shore[0].round(1),shore[-1].round(1))





