"""Build original measured-scale deciduous trees in ENU for static instancing.

A common branching graph is sampled at three budgets. Branch tubes use
parallel-transport frames. The crown is made of oriented textured branch
sprays attached to terminal twigs, never a camera-facing plane or a sphere.
"""
import argparse, math
from dataclasses import dataclass
from time import perf_counter
import numpy as np
from sources import CACHE, save_json
from specimens import SPEC, SPECS, seed

PI=math.pi
TAU=math.tau
GOLD=PI*(3.-math.sqrt(5))
X=np.array([1.,0.,0.]); Y=np.array([0.,1.,0.]); UP=np.array([0.,0.,1.])
LODS=('modeles','lod1','lod2')
def axis(a): return math.cos(a)*X+math.sin(a)*Y
def normalized(v):
    x=np.asarray(v,dtype=np.float64)
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-14)
def mix(a,b,t): return a+(b-a)*t
def at(path,t):
    p=min(1.,max(0.,t))*(len(path)-1)
    i=min(int(p),len(path)-2)
    return mix(path[i],path[i+1],p-i)

@dataclass
class Segment:
    path: np.ndarray
    radii: np.ndarray
    order: str
    phi: float
    tone: float
    offset: float
    cut: bool=False

@dataclass
class Grove:
    primary: np.ndarray
    limb: np.ndarray
    twigs: list
    size: float
    heading: float
    luma: float
    elevation: float

def arc(origin,target,count,side,rng,offset,rough=.037):
    # The low-frequency bow guides growth. Coloured noise adds kinks to a
    # living branch without creating separate, disconnected cylinders.
    t=np.linspace(0,1,count)[:,None]
    p=mix(origin,target,t)
    length=np.linalg.norm(target-origin)
    unit=(target-origin)/max(length,1.e-12)
    # A short twig must not double back around an offset sized for the
    # whole crown. Preserve the lateral bow, bound longitudinal excursions.
    offset=offset-.96*unit*(offset@unit)
    offset*=min(1.,.205*length/max(np.linalg.norm(offset),1.e-10))
    perturb=rng.normal(size=p.shape)*length*rough
    perturb[1:-1]=.17*perturb[:-2]+.66*perturb[1:-1]+.17*perturb[2:]
    p+=(offset+perturb)*np.sin(PI*t)+np.sin(TAU*t)*side*length*rng.uniform(-.041,.041)
    return p

def tree(s):
    rng=np.random.default_rng(seed('ligneux.12.'+s.id))
    u=rng.uniform
    R=s.d*.5; r=s.dbh*.5; L=s.h-s.stem; low=s.habit=='low'
    bush=s.habit in ('broad','low','heart')
    plane=s.group=='Platanus'
    branches=[]; patches=[]
    def add(path,diam,order,cut=False):
        if len(diam)==2:
            t=np.linspace(0.,1.,len(path))
            diam=mix(diam[0],diam[1],t**.94)
        branches.append(Segment(path,np.array(diam),order,u(0,TAU),u(.9,1.05),u(0,4),cut))
        return path
    phi=u(0,TAU)
    D=axis(phi);P=axis(phi+PI*.5)
    lean=u(.018,.064)*s.stem*D
    # Buttressing and a continuous trunk start below the pavement. The shaft
    # is intentionally quiet under the raised canopy of an avenue tree.
    z=np.array([-.31,.0,.072,.16,.29,.45,.64,.83,1.])*s.stem
    z[:2]=[-.29,0.]
    t=np.maximum(z,0)/s.stem
    stem=z[:,None]*UP+t[:,None]**1.45*lean+P*r*.41*np.sin((t**1.7*1.10)[:,None]*PI)
    stem+=r*rng.normal(0,.046,stem.shape)*[1.,1.,0.]*t[:,None]
    leader0=stem[-1]; tilt=u(.026,.13)*R*axis(phi+u(-2,2))
    peak=leader0+tilt+UP*L*u(.76,.85)
    crown=arc(leader0,peak,14,P,rng,axis(phi+PI/2)*r*u(.65,1.6),.016)
    first=np.array([1.51,1.48,1.17,1.052,1.,.98,.97,.966,1.02])*r
    rad=r*np.interp(np.linspace(0,1,14),[0,.12,.32,.54,.73,.92,1],[1.02,.85,.67,.56,.42,.18,.064])
    add(np.vstack([stem,crown[1:]]),np.r_[first,rad[1:]],'shaft')
    count=int(rng.integers(5,9))
    for k in range(count):
        a=phi+k*TAU/count+u(-.25,.25)
        E=axis(a); S=axis(a+PI/2)
        extent=min(.63,r*u(1.95,2.85))
        root=np.array([
            E*r*.59+UP*r*u(1.8,3.8),
            E*r*.89+S*.04*r+UP*r*u(.64,1.1),
            E*r*1.18+S*.1*r+UP*r*.23,
            E*extent-S*.11*r-UP*r*.39])
        add(root,r*np.array([.32,.42,.37,.16]),'root')
    # Pruned branch scars around the first fork and on old avenue trunks.
    if s.h>8:
        for k in range(int(rng.integers(3,7) if plane else rng.integers(1,4))):
            a=phi+k*GOLD
            f=u(.5,.99)
            p=at(stem,f);E=axis(a)
            add(np.array([p+E*r*.46,p+E*r*.98+UP*r*.28,p+E*r*u(1.1,1.43)+UP*r*.45]),
                r*np.array([.33,.32,.213]),'scar',True)
    # A canopy envelope describes mature form. Each lateral limb owns a
    # staggered vertical sector and spreads asymmetrically into open space.
    def width(z):
        W=(max(.018,1.-((z-.485)/.485)**2))**.53
        if s.habit=='vase': W*=.89+.31*z
        elif s.habit=='heart': W*=1.24-.56*z
        elif s.habit=='broad': W*=1.205-.38*z
        elif s.habit=='low': W*=1.03
        elif s.habit=='upright': W*=1.115-.27*z
        elif s.habit=='column': W=math.sqrt(max(0,1-((z-.49)/.58)**4))
        return W
    for i in range(s.limbs+1):
        leader=i==s.limbs
        a=phi+i*GOLD+u(-.22,.22)
        E=axis(a);S=axis(a+PI/2)
        phase=i/(s.limbs-1) if not leader else 1.
        t0=(phase**1.19)*(.52 if not bush else .44)+u(-.035,.035)
        t0=max(.0,t0)
        if i==0: t0=0.
        end_z=.454+.362*phase+u(-.064,.066)
        end_r=(.79-.38*phase**2)*u(.87,1.09)*width(end_z)
        base=at(crown,t0)
        if leader:
            primary=crown
        else:
            end=leader0+R*end_r*E+UP*L*end_z
            spread=R*u(-.09,.09)*S
            if s.habit in ('vase','upright','column'):
                spread+=R*u(-.086,.034)*E+UP*L*u(-.038,.056)
            else:
                spread+=R*u(-.02,.11)*E+UP*L*u(-.066,.037)
            primary=arc(base,end,10,S,rng,spread,.039 if bush else .029)
            sr=r*(.526-.24*phase)*u(.91,1.12)
            add(primary,sr*np.array([1.11,1.,.946,.83,.78,.62,.48,.37,.21,.122]),'limb')
        # A terminal branch supports individual sprays. Secondary endpoints
        # are deliberately not arranged in complete rings around the tree.
        m=(7 if s.h>=8 else 6)+(0 if not leader else 1)
        extent=u(.728,1.108)
        for k in range(m):
            frac=k/(m-1)
            offset=(-1 if (k+i)%2 else 1)
            root_t=.254+frac*.726+u(-.058,.026)
            if leader: root_t=.60+.39*frac
            org=at(primary,root_t)
            az=a+offset*u(.16,.59)*(1-.35*frac)
            if leader:
                az=a+k*GOLD+u(-.3,.3)
                hz=.70+.178*frac+u(-.049,.039)
                radial=u(.13,.5)*width(hz)
            else:
                hz=t0+(.128+u(-.057,.040))*(1-frac)+frac*(end_z-t0+u(.01,.083))
                if bush: hz-=u(.0,.045)
                lift=.127 if plane else .057 if s.habit!='low' else 0.
                hz=max(.103,min(.90,lift+(1.-lift)*hz))
                radial=(.63+.256*math.sin(PI*frac*.87)+u(-.148,.176))*extent*width(hz)
                if frac>.87: radial=max(radial,end_r)*u(.95,1.085)
                if k==1 and i%2==1: radial*=.64
            E2=axis(az);S2=axis(az+PI/2)
            target=leader0+R*(radial*E2)+UP*L*hz
            if np.linalg.norm(target-org)<.075*L: target+=R*.15*E2+UP*L*.064
            sec=arc(org,target,6,S2,rng,R*u(-.065,.065)*S2+L*u(-.045,.027)*UP,.054)
            r2=r*(.19-.066*frac)*u(.79,1.11)
            add(sec,r2*np.array([1.14,.91,.72,.54,.36,.19]),'branch')
            shoots=[]
            lum=u(.93,1.09)
            size=(s.d**.76)*.142*(1.03 if s.d<6 else 1.)*s.density**.56
            count=int(rng.integers(5,8)) if s.h>=8 else int(rng.integers(4,7))
            for j in range(count):
                f=.31+.69*j/(count-1)+u(-.047,.042)
                org3=at(sec,f)
                angle=az+j*GOLD+offset*.74+u(-.25,.25)
                T=axis(angle)
                rise=u(-.072,.115) if j%3 else u(.021,.141)
                if s.habit=='heart' and hz<.3: rise-=.026
                z3=min(.934,max(.054,hz+rise))
                target3=target+T*R*u(.103,.246)+UP*L*(z3-hz)+E2*R*u(-.042,.119)
                if np.linalg.norm(target3-org3)<.055*R: target3+=T*.165*R
                twig=arc(org3,target3,4,T,rng,R*u(-.05,.05)*T+L*u(-.025,.028)*UP,.049)
                add(twig,[r2*u(.36,.52),min(.005,r2*.15)],'twig')
                shoots.append(twig)
            patches.append(Grove(primary,sec,shoots,size*u(.816,1.172),az,lum,hz))
    return branches,patches

class Mesh:
    def __init__(self):
        self.v=[]; self.f=[]; self.uv=[]; self.c=[]; self.normal=[]; self.n=0
    def extend(self,v,f,uv,c,n):
        self.v.append(v); self.f.append(f+self.n); self.uv.append(uv)
        self.c.append(c); self.normal.append(n); self.n+=len(v)
    def finish(self,material):
        return dict(vertices=np.vstack(self.v),faces=np.vstack(self.f).astype(np.int32),
              uv=np.vstack(self.uv).astype(np.float32),color=np.clip(np.rint(np.vstack(self.c)),0,255).astype(np.uint8),
              normals=normalized(np.vstack(self.normal)).astype(np.float32),
              role=np.array('decor'),material=np.array(material))

def wood(s,branches,lod):
    b=Mesh()
    budgets={
        'shaft':((18,22),(11,14),(7,8)),
        'limb':((9,9),(6,6),(3,3)),
        'branch':((5,6),(4,3),(3,2)),
        'twig':((3,4),(0,0),(0,0)),
        'scar':((9,3),(0,0),(0,0)),
        'root':((8,4),(5,3),(0,0)),
    }
    sets={}
    def strand(p):
        sides,rings=budgets[p.order][lod]
        if sides==0: return
        if p.order=='shaft' and lod==1: idx=[0,1,2,3,5,7,8,10,12,14,16,18,19,21]
        elif p.order=='shaft' and lod==2: idx=[0,1,3,6,8,12,17,21]
        else: idx=np.round(np.linspace(0,len(p.path)-1,rings)).astype(int)
        path=p.path[idx];rad=p.radii[idx]
        t=normalized(np.gradient(path,axis=0))
        # A stable frame across bends avoids twisted bark and sudden seams.
        w=np.empty_like(path)
        v=np.empty_like(path)
        initial=axis(p.phi)
        if abs(t[0]@initial)>.94: initial=UP
        for row,d in enumerate(t):
            vec=initial if row==0 else w[row-1]
            vec=vec-d*(vec@d)
            w[row]=vec/np.linalg.norm(vec)
        v=np.cross(t,w)
        theta=np.linspace(0,TAU,sides+1)[None,:,None]
        theta[:,1:-1]+=.14/sides*np.sin((theta[:,1:-1]*3)+p.phi)
        N=w[:,None,:]*np.cos(theta)+v[:,None,:]*np.sin(theta)
        depth=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
        flutes=.061 if p.order=='shaft' else .039
        wave=(.62*np.cos(theta*5.+p.phi+depth[:,None,None]*.81)
             +.75*np.cos(3*theta+p.phi-.42*depth[:,None,None]))
        pos=path[:,None,:]+N*rad[:,None,None]*(1.+flutes*wave)
        # Exact seam positions and identical smoothed normals on both sides.
        pos[:,-1]=pos[:,0]
        tangential=np.roll(pos[:,:-1],-1,axis=1)-np.roll(pos[:,:-1],1,axis=1)
        derivative=np.gradient(pos[:,:-1],axis=0)
        normal=normalized(np.cross(tangential,derivative))
        normal=np.concatenate([normal,normal[:,0:1]],axis=1)
        normal=normalized(.72*normal+.28*N)
        circumference=TAU*(.7*rad.mean()+.3*rad[0])
        if p.order=='shaft':
            period=.85 if s.group=='Platanus' else 1.
            circumference=max(1,round((s.dbh*PI)/period))*period if s.dbh>.16 else s.dbh*PI
        U=np.broadcast_to(theta[:,:,0]*circumference/TAU+p.phi,(rings,sides+1))
        V=np.broadcast_to((-depth-p.offset)[:,None],U.shape)
        lum=np.interp(pos[:,:,2],[-.3,0,.24,.8,s.stem+.1,s.stem+.4*(s.h-s.stem),s.h],
                      [.49,.69,.78,.92,.99,.858,.887])
        if p.order in ('twig','branch'): lum*=.73 if s.group=='Platanus' else .84
        if p.order=='root': lum*=.88
        lum=lum*p.tone*(1+.043*wave[:,:,0])
        colors=lum[:,:,None]*np.array(s.bark)
        if p.order=='scar': colors[-1]=np.array([135,105,73])*.90
        if (sides,rings) not in sets:
            ind=np.arange((sides+1)*rings).reshape(rings,-1)
            a1=ind[:-1,:-1].ravel();a2=a1+1;a3=a1+sides+1;a4=a3+1
            sets[(sides,rings)]=np.concatenate([np.stack([a1,a2,a3],1),np.stack([a2,a4,a3],1)])
        faces=sets[(sides,rings)]
        if lod==2 and p.order=='branch':
            # A closed triangular cone preserves each attachment at long
            # viewing distances with three triangles per secondary branch.
            base=pos[0]; tip=path[-1]
            vtx=np.vstack([base,tip])
            faces=np.array([[0,1,4],[1,2,4],[2,3,4]])
            uvs=np.vstack([np.column_stack([U[0],V[0]]),[U[1].mean(),V[1,0]]])
            c=np.vstack([colors[0],colors[1].mean(axis=0)])
            n=np.vstack([normal[0],t[-1]])
            b.extend(vtx,faces,uvs,c,n)
            return
        if p.cut:
            start=(rings-1)*(sides+1)
            faces=np.vstack([faces,np.array([[start,start+i,start+i+1] for i in range(1,sides-1)])])
        b.extend(pos.reshape(-1,3),faces,np.stack([U.ravel(),V.ravel()],1),colors.reshape(-1,3),normal.reshape(-1,3))
    for segment in branches: strand(segment)
    return b.finish('planebark' if s.group=='Platanus' else 'bark')

def leaves(s,patches,lod):
    rng=np.random.default_rng(seed('feuilles.4.'+s.id+str(lod)))
    sprays=[]
    for group in patches:
        if lod==0:
            for twig in group.twigs:
                n=int(rng.integers(4,7)) if s.h>=8 else int(rng.integers(4,6))
                for i in range(n):
                    pos=at(twig,min(1,.52+.48*i/(n-1)+rng.uniform(-.088,.065)))
                    sprays.append((pos,twig[-1]-twig[-2],group,i))
        elif lod==1:
            for i,twig in enumerate(group.twigs):
                # Medium distance groups sprays onto the same secondary limb.
                origin=at(group.limb,.675+.325*(i+1)/len(group.twigs))
                for j in range(2 if i%3 else 3):
                    sprays.append((origin,twig[-1]-origin,group,i*3+j))
        else:
            for i in range(4):
                origin=mix(group.limb[0],group.limb[-1],.848+.05*i)
                sprays.append((origin,group.twigs[i][-1]-origin,group,i))
    org=np.array([p[0] for p in sprays])
    aim=normalized(np.array([p[1] for p in sprays]))
    n=len(sprays)
    length=np.array([p[2].size for p in sprays])*rng.uniform(.83,1.15,n)*[1.,1.195,2.319][lod]
    elev=np.array([p[2].elevation for p in sprays])
    phase=np.array([p[2].heading+p[3]*GOLD for p in sprays])+rng.uniform(-.83,.83,n)
    rise=rng.uniform(-.88,.86,n)+.37*(elev-.42)
    direct=np.column_stack([np.cos(phase)*np.cos(rise),np.sin(phase)*np.cos(rise),np.sin(rise)])
    direction=normalized(aim*[.52,.68,.85][lod]+direct+UP*[0,.015,.163][lod])
    if lod:
        delta=np.linalg.norm(np.array([p[1] for p in sprays]),axis=1)
        length+=delta*[0,.127,.105][lod]
    halfwidth=length*rng.uniform(.39,.58,n)
    # Twists put some leaves edge-on and some facing the sky. Bend toward
    # gravity along the stem in the detailed mesh.
    width=normalized(np.cross(direction,UP))
    roll=rng.uniform(-1.30,1.30,n)[:,None]
    width=np.cos(roll)*width+np.sin(roll)*np.cross(direction,width)
    out=normalized(np.cross(width,direction))
    # Offset a fraction to conceal the atlas gutter at the stalk attachment.
    span=direction*length[:,None]
    origin=org-.043*span
    radial=origin+span*.43-UP*(s.stem+.46*(s.h-s.stem))
    radial[:,2]*=s.d/(s.h-s.stem)
    radial=normalized(radial+UP*s.d*.12)
    flip=(out*radial).sum(1)<-.16
    width[flip]*=-1
    out[flip]*=-1
    # UV coordinates in the imported game texture use the image top as V=0.
    tile=rng.choice(s.tiles,n)
    hue=np.array(s.tint)*rng.uniform([.96,.97,.935],[1.047,1.02,1.04],(n,3))
    hue*=np.array([p[2].luma for p in sprays])[:,None]
    base=np.arange(n)*(6 if lod==0 else 4)
    if lod==0:
        faces=base[:,None,None]+np.array([[0,1,2],[1,3,2],[2,3,4],[3,5,4]])
        steps=[0,.51,1.]
    else:
        faces=base[:,None,None]+np.array([[0,1,2],[1,3,2]])
        steps=[0,1.]
    pos=[];normals=[];uv=[];color=[]
    sag=rng.uniform(.041,.177,n)[:,None]*length[:,None]
    for t in steps:
        for i in (0,1):
            side=width*(halfwidth*(i*2-1))[:,None]
            p=origin+t*span+side+UP*(sag*math.sin(PI*t))
            normal=normalized(.38*out+.58*radial+.26*UP+.15*normalized(side)+.14*direction*(2*t-1))
            radius=np.linalg.norm(p[:,:2],axis=1)/(.5*s.d)
            height=(p[:,2]-s.stem)/(s.h-s.stem)
            # Approximate diffuse occlusion on inner foliage, leave the tips
            # close to white before multiplying the sRGB atlas in linear light.
            gain=np.clip(.725+.185*radius+.136*height+.093*t,.68,1.045)
            pos.append(p); normals.append(normal); color.append(gain[:,None]*hue)
            uv.append(np.column_stack([(tile%4+.001+.998*i)*.25,(tile//4+.999-.998*t)*.25]))
    mesh=Mesh()
    def flatten(rows): return np.stack(rows,axis=1).reshape(-1,rows[0].shape[1])
    mesh.extend(flatten(pos),faces.reshape(-1,3),flatten(uv),flatten(color),flatten(normals))
    return mesh.finish('leaf')

def fit(s,bark,foliage):
    pts=foliage['vertices']
    # Preserve the measured DBH below the first fork and fit the crown to its
    # nominal cardinal diameters so all three LODs share scale and pivot.
    span=np.ptp(pts,axis=0)
    factor=np.array([s.d/span[0],s.d/span[1],(s.h-s.stem)/(pts[:,2].max()-s.stem)])
    for mesh in bark,foliage:
        vertices=mesh['vertices']
        grow=np.clip((vertices[:,2]-s.stem)/(.21*(s.h-s.stem)),0,1)[:,None]
        grow=grow*grow*(3-2*grow)
        local=np.ones_like(vertices)+grow*(factor-1)
        local[:,2]=np.where(vertices[:,2]>=s.stem,factor[2],1.)
        origin=UP*s.stem
        vertices[:]=origin+(vertices-origin)*local
        mesh['normals']=normalized(mesh['normals']/local).astype(np.float32)
    # Keep the deliberately smooth foliage normals on the visible side of
    # every bent spray after fitting different horizontal and vertical scales.
    f=foliage['faces']; n=foliage['normals'].astype(float)
    a,b,c=foliage['vertices'][f].transpose(1,0,2)
    normals=normalized(np.cross(b-a,c-a))
    for _ in range(5):
        d=np.sum(normals*n[f].mean(axis=1),axis=1)
        bad=d<.046
        if not bad.any(): break
        delta=normals[bad]*(.075-d[bad,None])
        np.add.at(n,f[bad].ravel(),np.repeat(delta,3,axis=0))
        n=normalized(n)
    foliage['normals']=n.astype(np.float32)
    return [round(float(f),3) for f in factor]

def check(mesh):
    v=mesh['vertices'];f=mesh['faces'];norm=mesh['normals'];uv=mesh['uv']
    assert v.shape==norm.shape==mesh['color'].shape and v.shape[1]==3
    assert np.isfinite(v).all() and np.isfinite(uv).all() and np.isfinite(norm).all()
    assert f.min()==0 and f.max()==len(v)-1
    assert abs(np.linalg.norm(norm,axis=1)-1).max()<2e-6
    a,b,c=v[f].transpose(1,0,2)
    cross=np.cross(b-a,c-a)
    area=np.linalg.norm(cross,axis=1)*.5
    assert area.min()>1e-10
    winding=np.sum(normalized(cross)*norm[f].mean(axis=1),axis=1)
    return dict(vertices=len(v),triangles=len(f),min_area_cm2=round(float(area.min())*1e4,5),
                 opposite_pct=round(float(100*(winding<0).mean()),3))

def build(s):
    branches,patches=tree(s)
    metadata=dict(id=s.id,group=s.group,hauteur=s.h,diametre=s.d,hauteur_fut=s.stem,
                  diametre_tronc=s.dbh,forme=s.habit,lods={})
    for i,folder in enumerate(LODS):
        bark,leaf=wood(s,branches,i),leaves(s,patches,i)
        factors=fit(s,bark,leaf)
        folder_path=CACHE/folder/s.id
        folder_path.mkdir(exist_ok=True,parents=True)
        lod=dict(bark=check(bark),leaf=check(leaf),fit=factors)
        lod['triangles']=lod['bark']['triangles']+lod['leaf']['triangles']
        if lod['triangles']>[30000,5500,1200][i]: raise ValueError(f'{s.id} {folder} {lod}')
        metadata['lods'][folder]=lod
        for name,mesh in [('bark',bark),('leaf',leaf)]:
            temporary=folder_path/(name+'.tmp.npz')
            np.savez(temporary,**mesh)
            temporary.replace(folder_path/(name+'.npz'))
    return metadata

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ids',nargs='*')
    args=parser.parse_args()
    selected=[SPEC[k] for k in args.ids] if args.ids else SPECS
    models=[]
    for s in selected:
        start=perf_counter()
        m=build(s)
        print(s.id,[l['triangles'] for l in m['lods'].values()],round(perf_counter()-start,2),flush=True)
        models.append(m)
    if not args.ids: save_json(CACHE/'modeles.json',models,2)
if __name__=='__main__': main()

