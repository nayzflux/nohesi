"""Fin du théâtre de plein air, rampe du bas-port et jardin côté Wilson."""
from promenade import *
def rail(m,p):
    stations=np.linspace(0,chain(p)[-1],max(1,round(chain(p)[-1]/2.25))+1)
    posts=sample(p,stations)
    bars(m,posts-.04*Z,posts+.95*Z,.027,[83,83,78])
    for h in (.28,.55,.915):
        bars(m,posts[1:]+h*Z,posts[:-1]+h*Z,.031 if h>.8 else .012,[98,97,88],caps=False)
def inclined(m,parts,paths,lakes):
    end=parts['N3']
    a=refine(end[:,0],1.6)
    s=chain(a)/chain(a)[-1]
    bank_y=a[:,1]+np.interp(a[:,1],[258.25,300.46],[4.76,3.8])
    edge_x=water_x(bank_y)
    d=np.interp(bank_y,[260,300,308],[1.33,1.48,1.52])
    bank=z3(np.c_[edge_x+d,bank_y],height_shore(bank_y))
    foot=z3(np.c_[edge_x,bank_y],161.77)
    edge_wall(m,foot,bank)
    # Face inclinée entre la piste et la rampe en diagonale.
    upper=fpc(153450)
    crest=sample(upper,s*chain(upper)[-1])
    crest[:,2]=np.interp(s,[0,.15,.4,.7,1],[164.59,165.09,166.11,167.29,168.42])
    base=fpc(152220)[:16:-1]
    base=base[base[:,1]<=305.52]
    base=sample(base,s*chain(base)[-1])
    base[:,2]=np.interp(s,[0,.5,1.],[164.51,164.80,164.965])
    ramp=band(crest,a,np.minimum(2.48,np.linalg.norm(crest[:,:2]-a[:,:2],axis=1)*.52))
    tread(m,crest,ramp,[108,103,99],'asphalt')
    tread(m,ramp,a,[154,141,127],'stone')
    m.loft('stone','barrier',base,crest,[130,118,102],[-1.,0.,.1])
    # Bandes transversales visibles sur l'allée.
    t=np.arange(1.,chain(crest)[-1],5.45)
    d1=chain(crest)
    for pos in t:
        x=np.array([pos-.155,pos+.155])
        p=sample(crest,x)+Z*.008
        b=np.column_stack([np.interp(x,d1,k) for k in a.T])+Z*.008
        m.loft('stone','decor',p,b,[208,194,173])
    rail(m,crest[s>.22])
    z=bank[:,2]
    walk=band(bank,base,3.9,z+.10)
    path=band(bank,base,6.20+6.6*s,z+.165+.41*s)
    path2=band(bank,base,9.66+6.6*s,z+.226+.41*s)
    tread(m,bank,walk,[192,185,173])
    tread(m,walk,path,[149,140,126],'stone')
    tread(m,path,path2,[104,99,94],'asphalt')
    tread(m,path2,base,[166,154,137],'stone')
    # Le palier triangulaire suit l'inflexion du pied de rampe (FPC 153450).
    old=parts['N2'][-1,0]
    start=bank[0]
    full=np.array([start,walk[0],path[0],path2[0],base[0],crest[0],ramp[0],a[0]])
    ratio=(full[:,0]-start[0])/(old[0]-start[0])
    before=start+(old-start)*ratio[:,None]
    before[1]=band(start[None,:],old[None,:],3.9,start[2]+.1)[0]
    before[2]=band(start[None,:],old[None,:],6.2,start[2]+.167)[0]
    before[3]=band(start[None,:],old[None,:],9.66,start[2]+.228)[0]
    tread(m,before[:3],full[:3],[168,156,135],'stone')
    tread(m,before[2:4],full[2:4],[104,99,94],'asphalt')
    p7=paths['N2'][1][-1]
    near,far=lakes['jonction']
    left,right=[q[-1] for q in lakes['N2']]
    connector=np.vstack([before[3],p7,near,near,far,left,right,old])
    turning=sample(np.vstack([ramp[0],a[0]]),np.array([.60,2.50]))
    arrival=np.vstack([full[3],path2[0]+unit(base[0]-path2[0])*.5,
                        base[0],crest[0],ramp[0],turning,a[0]])
    tread(m,connector[:3],arrival[:3],[159,148,133],'stone')
    m.loft('stone','barrier',connector[2:4],arrival[2:4],[132,117,103],[-1.,0.,0.])
    tread(m,connector[3:5],arrival[3:5],[107,102,98],'asphalt')
    tread(m,connector[4:],arrival[4:],[164,152,134],'stone')
    return np.array([bank[-1],walk[-1],path[-1],path2[-1],base[-1],crest[-1],a[-1],end[-1,-1]])
def park(m,join):
    # Coordonnées des points de rupture du talus au nord de la grande terrasse.
    road=limits()['east'][94:]
    others=fpc(152268)[30:63]
    edgeleft=fpc(152220)[:16]
    height=road[-1,1]
    a=np.unique(np.r_[np.arange(306,476,1.75),308.,312.,314.51,315.,321.,327.,333.,335.,341.,347.,350.,385.,387.35,390.,450.,460.,470.,height])
    a.sort()
    def left(x,z):return z3(np.c_[np.broadcast_to(x,len(a)),a],z)
    def interp(src,col):return np.interp(a,src[:,1],src[:,col])
    def at(ys,xs):return np.interp(a,ys,xs)
    # Le plan incliné d'accostage est localement sous la cote de retenue.
    x=water_x(a)
    h=at([306,308,320,334,351,399,451,460,470,height],[163.99,164.02,164.06,164.065,164.075,164.13,164.15,164.06,163.82,163.52])
    xx=at([306,314.5,315,335,385,425,460,height],[24.64,25.44,26.26,27.87,31.,34.5,37.,39.5])
    bank=left(xx,h)
    foot=left(x,161.77)
    lower=left(np.minimum(xx-.15,x+.26),at([306,308,312,328,335,344,349,364,420,460,470,height],
        [163.75,162.33,162.24,162.43,162.94,163.41,163.84,163.86,163.89,163.91,163.22,162.91]))
    edge_wall(m,foot,lower)
    deep=bank-.09*Z
    runout=left(bank[:,0]-.25,lower[:,2]+.16)
    tread(m,lower,runout,[151,137,123],'stone')
    m.loft('stone','barrier',runout,bank,[129,118,104],[-1.,0.,0.])
    # Desserte du port et promenade cyclable.
    walk=left(xx+3.46,h+.09)
    cx=at([306,320,350,380,415,450,470,height],[39.35,41.11,44.38,47.87,51.57,55.25,57.4,58.4])
    ha=at([306,320,356,385,425,448,460,470,height],[164.57,164.59,164.71,164.83,164.9,164.94,164.82,164.61,164.32])
    path=left(cx-1.74,ha-.035);path2=left(cx+1.74,ha+.035)
    slope=left(at([306,322,340,380,387,430,477],[50.12,53.01,53.86,55.70,56.02,59.3,62.9]),
               at([306,324,345,380,389,432,450,460,470,height],[164.96,164.99,164.99,165.08,165.10,165.18,165.1,164.9,164.69,164.49]))
    crest=left(at([306,321,353,387,430,477],[53.72,56.18,56.2,56.09,59.35,62.91]),
        at([306,321,341,365,385,389,432,450,460,470,height],[168.42,168.38,167.42,166.25,165.265,165.1,165.18,165.1,164.9,164.69,164.49]))
    upper=left(at([306,322,341,365,385,389,432,450,460,470,height],[57.38,62.85,63.15,63.18,63.28,63.36,65.12,66.,66.42,67.26,69.48]),
        at([306,321,341,365,385,389,432,450,460,470,height],[168.51,168.45,167.58,166.46,165.485,165.30,165.39,165.35,165.19,164.99,164.8]))
    top=left(interp(road,0),interp(road,2))
    arr=[np.vstack([start,q]) for start,q in zip(join,[bank,walk,path,path2,slope,crest,upper,top])]
    m.loft('stone','barrier',np.stack([z3(join[0],161.77),foot[0]]),arr[0][:2],[146,133,117],[-1.,0.,0.])
    for i,(mat,colour) in enumerate([('concrete',[188,178,164]),('grass',[101,112,72]),('asphalt',[102,97,92]),('stone',[161,149,134]),('stone',[136,122,107]),('concrete',[167,151,134]),('stone',[139,125,109])]):
        u,v=arr[i],arr[i+1]
        if i==4:
            m.loft(mat,'barrier',u,v,colour,[-1.,0.,.2])
            rail(m,crest[a<379.])
        elif i==6:
            m.loft(mat,'barrier',u,v,colour,[-1.,0.,.2])
        elif i==1:
            cut=int(np.searchsorted(a,318.))+1
            tread(m,u[:cut+1],v[:cut+1],[164,149,128],'stone')
            tread(m,u[cut:],v[cut:],colour,mat)
        else:tread(m,u,v,colour,mat)
    return arr

def make(m,parts,paths,lakes):
    join=inclined(m,parts,paths,lakes)
    return park(m,join)

if __name__=='__main__':
    import promenade
    m=Meshes();data=sections();paths,lakes=promenade.make(m,data)
    print([a[0].round(2).tolist() for a in make(m,data,paths,lakes)])







