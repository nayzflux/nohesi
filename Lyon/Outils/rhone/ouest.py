"""Quai Jules-Courmont, perré et escalier rive droite."""
from parement import *
from hautes import limits
from fleuve import body
from functools import lru_cache

WEST=np.array([-285.32,16.39])
X=unit(np.array([.894,-.447]))
Y=np.array([-X[1],X[0]])
def world(x,y):
    return WEST+np.array(x)[...,None]*X+np.array(y)[...,None]*Y
def local(p):
    return (p[:,:2]-WEST)@np.column_stack([X,Y])
@lru_cache
def steps():
    fc=json.loads((ROOT/'Donnees/rhone/marcheescalierpcrs.geojson').read_text('utf-8'))['features']
    return {f['properties']['gid']:sh.get_coordinates(geometry(f)) for f in fc if 12162650<f['properties']['gid']<12163450}
def edgepath(w):
    # Raccord de l'emmarchement au perré du plan communautaire.
    path=steps()[12162839][::-1].copy()
    top=local(w)
    coord=local(path)
    south=sorted(top[:29],key=lambda p:p[1]);north=sorted(top[34:],key=lambda p:p[1])
    sy,ny=coord[0,1],coord[-1,1]
    def meeting(y,side):return world(np.interp(y,*np.asarray(side)[:,::-1].T),y)
    path[0]=meeting(sy,south);path[-1]=meeting(ny,north)
    return path

def stairs(m,w):
    # 12 + 13 + 4 contremarches, paliers 1,20 m. Profils x=0,4 à 19m du nuage laser.
    step_ids=[12162667,*range(12162677,12162667,-1),12162667,12162658,12162661,12162660,12162659]
    lines=[]
    for i,k in enumerate(step_ids):
        a=steps()[k]
        if i==0:a=a[2:4][::-1]
        elif i==12:a=a[2:4][::-1]
        else:a=a[:2]
        # Fermer les joues sous le mur existant sans masquer un éventuel palier.
        u=local(a)
        u[0,1]=1.06*u[0,0]/7.24-.03
        u[1,1]=22.25+.74*u[1,0]/7.56+.03
        lines.append(world(u[:,0],u[:,1]))
    A=w[29:34].copy()
    # Les joues transversales sont décalées de quelques centimètres dans le FPC.
    lines[0]=np.array([lines[0][0],lines[0][-1]])
    pro=[np.linspace(*a,len(A)) for a in lines]
    curb=z3(pro[0],A[:,2])
    m.loft('concrete','ground',A,curb,[176,151,142])
    bases=np.r_[168.15-0.153*np.arange(13),166.314-0.154*np.arange(1,14),164.312-.158*np.arange(1,5)]
    out=np.r_[7.80,8.17,8.54,8.93,9.3,9.67,10.02,10.4,10.77,12.05,12.43,12.80,13.18]
    # Demi-tours en U du deuxième et du troisième palier, avant et après le repos de 1,2m.
    for x in out:
        s0=1.03-(x-7.80);s1=23.02+(x-7.80)
        x0=np.interp(s0,[-24.,1.06],[7.38,7.24])
        x1=np.interp(s1,[22.99,50.2],[7.56,7.20])
        path=world([x0,x,x+.06,x+.13,x1],[s0,s0,(s0+s1)*.5,s1,s1])
        pro.append(path)
    for i,p in enumerate(pro):
        if i==16:
            # La volée droite débouche sur la partie verticale du premier U.
            line=np.linspace(p[1],p[-2],len(A))
            m.loft('stone','ground',curb,z3(line,bases[i]),[170,158,142])
            curb=z3(p,bases[i])
        else:
            c=z3(p,curb[:,2])
            if i:m.loft('stone','ground',curb,c,[165,153,137] if i in (12,25) else [179,163,144])
            curb=c
        bottom=z3(p,bases[i+1])
        normal=np.diff(p,axis=0)[:,::-1]*[1,-1]
        m.loft('stone','barrier',bottom,curb,[140,126,113],z3(normal,0.))
        curb=bottom
    # Parement des parties latérales pour fermer les raccords en retour.
    rev=pro[-1]
    g=local(w)
    s0=np.flatnonzero(g[:,1]>local(edgepath(w))[0,1])[0]
    s1=np.flatnonzero(g[:,1]>local(edgepath(w))[-1,1])[0]
    edge=edgepath(w)
    ring=np.vstack([edge,w[s1-1:34:-1,:2][g[s1-1:34:-1,1]>local(rev)[-1,1]],rev[::-1],
        w[s0:29,:2][g[s0:29,1]<local(rev)[0,1]][::-1]])
    perron=sh.make_valid(sh.Polygon(ring))
    def apron(xy):return 163.68-.009*np.maximum((xy-WEST)@X-9.,0.)
    m.plane('stone','ground',perron,[164,149,134],apron)
    outer=z3(edge,apron(edge))
    m.loft('stone','barrier',z3(edge,161.8),outer,[101,98,86],None)
    cap=steps()[12162890][::-1].copy()
    top=z3(edge,apron(edge)+.035)
    inner=z3(cap,apron(cap)+.035)
    m.loft('stone','ground',inner,top,[200,185,167])
    m.loft('stone','barrier',outer,top,[132,119,107],None)
    m.loft('stone','barrier',inner,inner-Z*.08,[135,126,115],None)
    return edge

def westbank(m):
    w=limits()['west']
    q=np.flatnonzero(np.diff(w[:,1])>25)
    assert len(q)==1
    bridge=q.item()
    for a in [w[:30],w[33:bridge+1],w[bridge+1:]]:
        rise=np.interp(a[:,1],[-120,72,151,193,248,450],[.72,.74,.92,.92,.81,.82])
        wall(m,a,rise=rise)
    stairs(m,w)
    # Fermer le polygone côté lit, reprise de la limite sèche exactement.
    line=sh.LineString(w[:,:2])
    y0,y1=w[0,1],w[-1,1]
    g=sh.Polygon([*w[:,:2],(-105.,y1-.01),(-208.,y0+.02)])
    assert g.is_valid
    return g
if __name__=='__main__':
    m=Meshes();bank=westbank(m)
    print('aire ouest émergée',bank.difference(body()).area)
    print([(a,len(b)) for a,b in m.items.items()])

