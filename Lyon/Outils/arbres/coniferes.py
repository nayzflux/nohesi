"""Two additional evergreen silhouettes, using the existing foliage and bark slots.

Generation is independent from the 20 pilot models. Dense clusters use
the fine pinnate sprays of the shared mask as an approximation of needles.
"""
import numpy as np
from sources import CACHE,save_json
from specimens import Specimen,seed,FE
from modeles import X,Y,UP,PI,TAU,GOLD,LODS,axis,at,mix,arc,Segment,Grove,wood,leaves,fit,check
NEEDLE=[
    Specimen('cedre_etage','cone',16,8.2,2.1,.414,'tiered',14,1.05,FE,(146,194,249),(101,90,78)),
    Specimen('pin_etale','pine',15.8,9.7,7.3,.437,'open',10,1.03,FE,(183,211,228),(113,86,67))
]
def whorls(s):
    rng=np.random.default_rng(seed('conifere.1.'+s.id))
    u=rng.uniform
    pine=s.group=='pine'
    branches=[];patches=[]
    def add(path,radii,order):
        branches.append(Segment(path,np.array(radii),order,u(0,TAU),u(.9,1.04),u(0,4)))
    r=s.dbh*.5;R=s.d*.5;L=s.h-s.stem
    phi=u(0,TAU)
    top=(s.h-.62)*UP+axis(phi)*s.h*(.048 if pine else .015)
    z=np.r_[-.29,0,.15,.37,.79,1.32,np.linspace(1.7,top[2],16)]
    t=np.maximum(z,0)/top[2]
    trunk=UP*z[:,None]+t[:,None]**1.4*axis(phi)*np.linalg.norm(top[:2])
    trunk+=(.35 if pine else .14)*np.sin(2.4*PI*t[:,None])*t[:,None]*axis(phi+PI*.5)
    shaft=r*np.interp(t,[0,.012,.05,.09,.31,.52,.71,.89,1.],[1.5,1.19,1.06,1.,.839,.68,.49,.28,.036])
    add(trunk,shaft,'shaft')
    for j in range(6):
        E=axis(phi+j*GOLD+u(-.14,.14))
        path=np.array([UP*.53+E*r*.52,UP*.24+E*r*.89,UP*.063+E*r*1.35,-UP*.095+E*r*2.7])
        add(path,r*np.array([.38,.42,.29,.12]),'root')
    for i in range(s.limbs):
        t=i/(s.limbs-1)
        az=phi+i*GOLD+u(-.126,.133)
        E=axis(az);S=axis(az+PI*.5)
        z0=s.stem+L*t*(.58 if pine else .844)
        origin=np.array([np.interp(z0,z,trunk[:,k]) for k in range(3)])
        spread=u(.78,1.14)*((.84+.24*np.sin(PI*t)-.48*t*t) if pine else (1-.76*t**1.28))
        end_h=(.45+.40*t+u(-.076,.071)) if pine else (.073+.829*t+u(-.022,.028))
        target=origin+R*spread*E+UP*(s.stem+L*end_h-z0)
        bend=-(L*.066 if pine else L*.029)*UP+S*R*u(-.082,.078)
        limb=arc(origin,target,10,S,rng,bend,.026)
        basal=r*((.484-.21*t) if pine else (.30-.214*t))
        add(limb,basal*np.array([1.13,1.,.932,.82,.71,.63,.52,.39,.27,.11]),'limb')
        count=7 if pine else 5
        for j in range(count):
            f=(j+1)/count
            base=at(limb,.14+.72*f)
            st=1 if (i+j)%2==0 else -1
            az2=az+u(.31,.77)*st
            E2=axis(az2)
            dist=R*(.27+.714*f)*spread
            endpoint=origin+E2*dist+UP*(target[2]-origin[2])
            endpoint+=UP*L*(u(-.132,.099) if pine else u(-.031,.057))
            if not pine:endpoint+=UP*.36*(1-f)
            sec=arc(base,endpoint,6,S,rng,UP*u(-.23,.12),.026)
            add(sec,basal*np.array([.42,.34,.25,.19,.125,.054]),'branch')
            shoots=[]
            for k in range(5):
                branch=at(sec,.31+.64*k/4)
                az3=az2+k*GOLD+u(-.4,.4)
                tip=endpoint+axis(az3)*R*u(.084,.22)*(.96 if pine else 1.-.41*t)
                tip+=UP*u(-.33,.68)
                twig=arc(branch,tip,4,E2,rng,UP*u(-.14,.1),.027)
                add(twig,basal*np.array([.115,.087,.047,.021]),'twig')
                shoots.append(twig)
            size=u(.84,1.04)*(.96 if pine else (1.01-.18*t))
            patches.append(Grove(limb,sec,shoots,size,az2,u(.91,1.09),end_h))
    # A small central terminal shoot closes the leader.
    for i in range(3):
        base=at(trunk,.87+.022*i);E=axis(i*GOLD)
        sec=arc(base,top+E*u(.12,.43),6,E,rng,E*.08,.02)
        add(sec,r*np.array([.18,.15,.11,.08,.04,.021]),'branch')
        tips=[]
        for j in range(5):
            tip=top+axis(j*GOLD)*u(.25,.55)+UP*u(-.56,.36)
            t=arc(at(sec,.52+.096*j),tip,4,E,rng,E*.01,.04)
            add(t,r*np.array([.057,.039,.025,.013]),'twig')
            tips.append(t)
        patches.append(Grove(trunk,sec,tips,.705,i*GOLD,1.,.96))
    return branches,patches

def build():
    meta=[]
    for s in NEEDLE:
        b,p=whorls(s)
        entry=dict(id=s.id,group=s.group,hauteur=s.h,diametre=s.d,hauteur_fut=s.stem,diametre_tronc=s.dbh,
                   forme=s.habit,lods={})
        for i,k in enumerate(LODS):
            bark=wood(s,b,i);leaf=leaves(s,p,i)
            fit_params=fit(s,bark,leaf)
            rec=dict(bark=check(bark),leaf=check(leaf),fit=fit_params)
            rec['triangles']=rec['bark']['triangles']+rec['leaf']['triangles']
            assert rec['triangles']<[30000,5500,1300][i]
            assert rec['bark']['opposite_pct']==0 and rec['leaf']['opposite_pct']==0
            entry['lods'][k]=rec
            dest=CACHE/k/s.id
            dest.mkdir(exist_ok=True,parents=True)
            for name,m in [('bark',bark),('leaf',leaf)]:
                tmp=dest/(name+'.tmp.npz')
                np.savez(tmp,**m)
                tmp.replace(dest/(name+'.npz'))
            print(s.id,k,rec['triangles'],fit_params)
        meta.append(entry)
    save_json(CACHE/'coniferes.json',meta,2)
if __name__=='__main__':build()

