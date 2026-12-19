"""Murs maçonnés, couronnements et serrurerie. Trajet orienté, dehors à droite."""
from hautes import normals
from surface import *
def offsets(v):
    v=np.asarray(v)
    n=normals(v)
    tangent=unit(np.diff(v[:,:2],axis=0))
    right=tangent[:,::-1]*[1,-1]
    out=n/np.sum(n*np.vstack([right,right[-1]]),axis=1).clip(.63,1.)[:,None]
    return z3(out,0.)
def ribbon(m,path,rings,close=True):
    # Le profil va du pied côté fleuve au sol de la chaussée en passant par le couronnement.
    n=offsets(path)
    section=[]
    for dx,h,mat,role,col in rings:
        q=path+np.asarray(dx)[...,None]*n
        q[:,2]=h
        if section:
            m.loft(mat,role,section[-1],q,col,None)
        section.append(q)
    if close:
        for i,j in [(0,1),(-1,-2)]:
            v=np.array([q[i] for q in section])
            x=(v[:,:2]-v[:1,:2])@unit(n[i,:2])
            p=sh.Polygon(np.c_[x,v[:,2]])
            if not p.is_valid:p=sh.buffer(p,0)
            tri=triangles(p)
            t=v[0]+tri[:,:,0,None]*unit(n[i])
            t[:,:,2]=tri[:,:,1]
            m.tri('stone','barrier',t,[159,147,132],path[i]-path[j])
    return section

def wall(m,top,bottom=161.7,rise=.82,wet=True,full=True):
    top=np.asarray(top)
    h=top[:,2]
    base=np.broadcast_to(bottom,h.shape)
    cap=h+rise
    # Bande foncée de marnage et assises sous le cordon.
    colours=[
        (.26,base,'stone','barrier',[80,82,73]),
    ]
    if wet:
        colours.extend([
            (.245,np.minimum(h-.55,162.48),'stone','barrier',[69,80,74]),
            (.22,np.minimum(h-.54,162.76),'stone','barrier',[99,100,84]),
            (.19,np.minimum(h-.53,163.08),'stone','barrier',[118,111,95]),
        ])
    colours.extend([
        (.035,h-.49,'stone','barrier',[145,132,116]),
        (.12,h-.43,'stone','barrier',[121,111,98]),
        (.15,h-.395,'stone','barrier',[177,162,140]),
        (.15,h-.26,'stone','barrier',[185,171,150]),
        (.109,h-.235,'stone','barrier',[169,156,135]),
        (.105,h-.11,'stone','barrier',[166,153,132]),
        (.055,h-.078,'stone','barrier',[146,130,114]),
    ])
    if full:
        colours.extend([
            (.043,h+.035,'stone','barrier',[177,163,144]),
            (.063,h+.049,'stone','barrier',[165,153,132]),
            (.063,h+.129,'stone','barrier',[192,176,154]),
            (.015,h+.169,'stone','barrier',[193,179,164]),
            (.015,cap-.193,'stone','barrier',[177,164,145]),
            (.059,cap-.157,'stone','barrier',[144,135,118]),
            (.082,cap-.129,'stone','barrier',[174,164,144]),
            (.082,cap-.03,'stone','barrier',[199,190,170]),
            (.05,cap,'stone','barrier',[210,198,181]),
            (-.507,cap,'stone','barrier',[208,199,184]),
            (-.536,cap-.03,'stone','barrier',[196,185,165]),
            (-.536,cap-.131,'stone','barrier',[180,172,156]),
            (-.474,cap-.165,'stone','barrier',[148,135,119]),
            (-.465,h+.141,'stone','barrier',[181,167,151]),
            (-.508,h+.107,'stone','barrier',[178,162,143]),
            (-.508,h-.26,'stone','barrier',[161,146,127]),
        ])
    else:
        colours.extend([
            (.045,h-.025,'stone','barrier',[185,172,153]),
            (.02,h,'stone','barrier',[210,200,189]),
            (-.33,h,'stone','ground',[194,184,167]),
            (-.33,h-.22,'stone','barrier',[161,146,127]),
        ])
    ribbon(m,top,colours)
    # Joints minces entre couvertines. Le pas est une hypothèse de restitution.
    if full:
        u=offsets(top)
        s=chain(top);q=np.arange(.88,s[-1]-.05,1.42)
        if len(q):
            a=z3(top,cap+.002)
            L=sample(a+.049*u,q)
            R=sample(a-.509*u,q)
            tangent=unit(sample(a,q+.01)-sample(a,q-.01))*.006
            p=np.stack([L-tangent,L+tangent,R+tangent,R-tangent],axis=1)
            t=p[:,[[0,1,2],[0,2,3]]]
            m.tri('stone','decor',t,[124,116,106])

def bars(m,start,end,radius,col,mat='metal',role='decor',sides=8,caps=True):
    a,b=np.atleast_2d(start),np.atleast_2d(end)
    d=unit(b-a)
    seed=np.where((np.abs(d[:,2])>.94)[:,None],[0,1.,0.],Z)
    u=unit(np.cross(d,seed))
    v=np.cross(d,u)
    theta=2*np.pi*np.arange(sides)/sides
    rim=(u[:,None,:]*np.cos(theta)[None,:,None]+v[:,None,:]*np.sin(theta)[None,:,None])*np.array(radius)[...,None,None]
    points=np.concatenate([a[:,None,:]+rim,b[:,None,:]+rim],axis=1)
    idx=np.arange(sides)
    after=(idx+1)%sides
    f=np.vstack([np.c_[idx,after,after+sides],np.c_[idx,after+sides,idx+sides]])
    if caps:
        r=np.arange(1,sides-1)
        c=np.c_[np.zeros(len(r),int),r,r+1]
        f=np.vstack([f,c[:,::-1],c+sides])
    faces=np.arange(len(a))[:,None,None]*(sides*2)+f
    m.mesh(mat,role,points,faces,col)

def boxes(m,centers,ex,ey,ez,col,mat='metal',role='decor'):
    vec=np.asarray([[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]])
    ex,ey,ez=np.broadcast_arrays(np.atleast_2d(ex),np.atleast_2d(ey),np.atleast_2d(ez))
    base=np.stack([ex,ey,ez],axis=1)
    if np.min(np.linalg.det(base))<=0:raise ValueError('axes des boîtes mal orientés')
    p=np.asarray(centers).reshape(-1,1,3)+vec@base
    q=np.array([[0,3,2,1],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]])
    f=q[:,[[0,1,2],[0,2,3]]].reshape(-1,3)
    m.mesh(mat,role,p,np.arange(len(p))[:,None,None]*8+f,col)
