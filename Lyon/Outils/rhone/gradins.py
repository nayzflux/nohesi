"""Gradins du bas-port de la Guillotière. Décomposition des six lignes de pente FPC."""
from parement import *
from hautes import fpc,limits,cat

def paths(*refs,n=30):
    # Même station relative sur toutes les lignes de rupture, sommets sources inclus.
    d=[chain(a) for a in refs]
    stations=np.sort(np.r_[np.linspace(0,1,n+1),np.concatenate([t/t[-1] for t in d])])
    k=np.r_[True,np.diff(stations)>.0004]
    t=stations[k]
    t[-1]=1.
    return np.stack([sample(a,t*s[-1]) for a,s in zip(refs,d)],axis=1)
def from_refs(refs,h,n=30):
    q=paths(*refs,n=n)
    s=chain(q[:,-1]);s/=s[-1]
    for i,control in enumerate(h):
        c=np.atleast_1d(control)
        q[:,i,2]=np.interp(s,np.linspace(0.,1.,len(c)),c)
    return q
def segment(v):
    return np.array([v[0],v[-1]])
def fine(p,q):
    return np.linspace(p,q,4)
def sections():
    top=limits()['east']
    # Aductions coté skatepark et plateaux. Les Z non fiables du filaire sont
    # remplacés par des repères de coupe du nuage à s=5,25,48 et 70 m.
    south=from_refs([fpc(152327)[::-1],fpc(152908),fpc(152310),top[:15]],
        [[163.72,163.73,163.74,163.75],[166.66,166.78,167.59,167.97],[167.09,167.15,168.05,168.29]])
    s0=np.array([fpc(152355)[-1],fpc(152663)[0],south[0,2,:],top[0]])
    s0[:,2]=south[0,:,2]
    s0[2,:2]=fpc(152673)[-2,:2]
    s0[3,:2]=fpc(152673)[1,:2]
    s0[3,2]=170.05
    s1=np.array([fpc(152272)[0],fpc(152822)[-1],fpc(152822)[0],top[15]])
    s1[:,2]=south[-1,:,2]
    s1[-1,2]=top[15,2]
    # Les trois rangées sont interrompues par deux escaliers transversaux.
    north=from_refs([fpc(151802)[::-1],fpc(153325),fpc(153452)[::-1],fpc(153269),fpc(152409)[::-1],top[59:77]],
        [[163.93,163.95,164.005,164.03],165.145,[165.26,165.255],167.39,[167.44,167.425]])
    n0=np.array([fpc(152272)[-1],fpc(151862)[-1],fpc(151862)[0],fpc(152402)[-1],fpc(152404)[-1],top[58]])
    n0[:,2]=north[0,:,2]
    n0[-1]=top[58]
    # Les relevés FPC et PCRS des nez de marche et des murs sont séparés de 20-40 cm.
    # Prolonger la dernière marche sous le parement de la joue, sans déplacer le nez principal.
    for q,start,stop in [(s1,top[15],top[24]),(n0,top[58],top[51])]:
        v=unit(stop[:2]-start[:2])
        q[:-1,:2]=start[:2]+((q[:-1,:2]-start[:2])@v)[:,None]*v
    # Le troisième gradin se résorbe dans la montée vers le quai Augagneur.
    v=fpc(153252)
    topper=top[77:95]
    c=topper[topper[:,1]<=261]
    u=np.array([np.interp(256.7,topper[:,1],p) for p in topper.T])
    c=cat(c[c[:,1]<256.7],u)
    half=from_refs([fpc(152978)[::-1],fpc(153351)[:12],v[:11],v[:21:-1],fpc(152641)[:10],c],
        [[164.03,164.17,164.41,164.66],165.145,[165.26,165.26],167.39,[167.425,167.45]],25)
    # Contrôles de l'extrémité en fuseau. Le premier palier disparaît puis les deux autres.
    rows=[half[-1]]
    for y,xy,zc in [
        (264.,[46.58,46.94,48.88,53.66,56.82],[164.85,165.14,165.38,167.39,167.46]),
        (271.,[47.97,48.13,49.92,54.15,57.32],[165.81,165.86,165.95,167.39,167.46]),
        (280.,[50.92,51.10,52.65,54.79,58.03],[166.70,166.75,166.83,167.39,167.46]),
        (289.,[54.47,54.56,55.23,55.40,58.77],[167.33,167.36,167.37,167.39,167.46]),
        (294.,[55.53,55.69,56.19,56.38,59.25],[167.89,167.9,167.91,167.92,167.95]),
        (300.46,[56.,56.1,56.2,56.3,61.79],[168.42,168.42,168.44,168.47,168.55]),
    ]:
        topxyz=np.array([np.interp(y,topper[:,1],b) for b in topper.T])
        rows.append(np.vstack([np.c_[xy,np.full(5,y),zc],topxyz]))
    tail=np.asarray(rows)
    return dict(S0=fine(s0,south[0]),S=south,S1=fine(south[-1],s1),
                N0=fine(n0,north[0]),N=north,NC=fine(north[-1],half[0]),N2=half,N3=tail)
def tread(m,a,b,colour,material='concrete'):
    m.loft(material,'ground',a,b,colour)
def flight(m,a,b,count,small=False,stations=None):
    # Les volées larges du théâtre combinent assises en pierre et girons en béton fin.
    dz=b[:,2]-a[:,2]
    rise=np.maximum(0,dz)
    gap=np.linalg.norm(a[:,:2]-b[:,:2],axis=1)
    if small:
        rough=np.round(np.median(rise)/.144).astype(int)
        count=max(3,int(rough))
    for j in range(count):
        q=j/(count-1) if stations is None else stations[:,j,None]
        p=a*(1-q)+b*q
        if small:
            lo=a[:,2]+dz*j/count
            hi=a[:,2]+dz*(j+1)/count
        else:
            lo=a[:,2]+np.minimum(rise,np.maximum(j*.42,rise*j/count))
            hi=a[:,2]+np.minimum(rise,np.maximum((j+1)*.42,rise*(j+1)/count))
        if j==count-1:hi=b[:,2]
        low=z3(p,lo)
        high=z3(p,hi)
        if j:
            # Couche de couronnement claire au nez de la marche.
            d=np.linalg.norm((low-last)[:,:2],axis=1)
            u=np.clip((.078 if small else .42)/np.maximum(.001,d),0.,1.)
            limit=last+(low-last)*u[:,None]
            tread(m,last,limit,[206,196,177] if small else [204,198,182],'stone')
            tread(m,limit,low,[190,180,167] if small else [162,155,142],'concrete')
            # Fermer les joues sous les changements de giron et les accès latéraux.
            for k,side in [(0,1),(-1,-2)]:
                t=z3([last[k],low[k]],min(a[k,2]-.1,lo[k]-.12))
                m.loft('stone','barrier',t,np.asarray([last[k],low[k]]),[145,133,117],a[k]-a[side])
        # Les nez suivent le sens sud-nord. Leur gauche est la face basse,
        # y compris au retour transversal du palier devant le miroir.
        direction=unit(np.cross(Z,np.diff(p,axis=0)))
        m.loft('stone','barrier',low,high,[164,154,136] if small else [142,133,117],direction)
        last=high
def rails(m,q,reverse=False):
    # Montants en inox et lisse à 93 cm, sur un seul côté des escaliers de distribution.
    for j in range(0,q.shape[1],2):
        k=1 if reverse else 2
        b=q[k,j];t=q[k,j+1]
        delta=unit((q[2 if k==1 else 1,j]-b)*[1.,1.,0.])*.20
        axis=unit((t-b)*[1,1,0])
        base=b+delta-axis*.23
        end=t+delta+axis*.23
        foot=np.linspace(b+delta,t+delta,max(3,int(np.linalg.norm(t-b)/2.0)+1))
        colour=[123,123,116]
        bars(m,base+Z*.93,end+Z*.93,.031,colour)
        bars(m,base+Z*.72,end+Z*.72,.018,colour)
        bars(m,foot-Z*.06,foot+Z*.93,.024,colour)
def make(m,parts,profiles=None):
    if profiles is None:
        f=OUT/'marches.npz'
        profiles=dict(np.load(f,allow_pickle=False)) if f.exists() else {}
    for name,q in parts.items():
        small=name in ('S0','S1','N0','NC')
        south=name[0]=='S'
        for i in range(0,q.shape[1],2):
            a,b=q[:,i],q[:,i+1]
            n=(10,8)[i//2] if south else (3,5,8)[i//2]
            flight(m,a,b,n,small,profiles.get(f'{name}_{i}'))
            if i>=2 and name!='S':tread(m,q[:,i-1],q[:,i],[190,169,141] if not small else [173,165,148])
        if small:rails(m,q,name=='S0')
    h=limits()['east']
    # Les deux retours bâtis de la tête du pont, avec culée indépendante sous tablier.
    for a in [h[15:47],h[47:59]]:
        wall(m,a[::-1],bottom=163.28,rise=.88,wet=False)
    # Palier arboré au débouché du terrain, devant le centre nautique.
    s0=parts['S0'][0,1:3]
    landing=south_return(parts)
    tread(m,s0,landing,[178,161,142])
    boundary=np.vstack([s0[0],landing,s0[1]])
    m.loft('stone','barrier',z3(boundary,163.62),boundary,[136,121,102],None)
    return parts
def south_return(parts):
    a=parts['S0'][0,1:3]
    b=np.array([fpc(153287)[1],fpc(151710)[1]])
    b[:,:2]=a[:,:2]+(b[:,:2]-a[:,:2])*(1.85/np.linalg.norm((b-a)[:,:2],axis=1))[:,None]
    b[:,2]=[166.91,167.21]
    return b

if __name__=='__main__':
    m=Meshes();p=make(m,sections())
    for k,q in p.items():
        g=sh.Polygon(np.vstack([q[:,0,:2],q[::-1,-1,:2]]))
        print(k,q.shape,round(g.area,2),sh.is_valid_reason(g),q[0].round(1).tolist())



