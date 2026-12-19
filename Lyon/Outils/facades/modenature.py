"""Modénature extérieure. Corniches, refends, balcon d'attique, moulures et accessoires."""
import math
import numpy as np
import shapely as sh
from shapely.geometry import box
from maillage import tone
from menuiseries import cercle,triangle

def bits(m,y,xa=0.,xb=None,clearance=.04):
    # Intervalles maçonnés à l'altitude y, amputés des baies.
    if xb is None:xb=m.L
    out=[]
    for p in m.holes:
        x0,y0,x1,y1=p.bounds
        if y0-clearance<y<y1+clearance:
            out.append((x0-clearance,x1+clearance))
    x=xa
    for a,b in sorted(out):
        if a>x+.025 and x<xb:yield x,min(a,xb)
        x=max(x,b)
    if x<xb-.025:yield x,xb

def descente(m,x,h,y0=.0):
    c='655e54';d=.169
    if h-y0<1.:return
    m.tube(x,y0,h,d,.058,c)
    m.tube(x,y0,min(h,y0+1.55),d,.075,'484744')
    for y in np.arange(y0+.24,h,2.14):
        m.tube(x,y-.025,y+.025,d,.073,'444341')
        m.box(x-.04,y-.03,-.01,x+.04,y+.03,d,'4c4946','metal')
    m.scene.counter['descentes']+=1

def harpe(m,x0,x1,y0,y1,c,inc=1):
    if x1<=x0 or y1<y0:return
    steps=max(1,int((y1-y0)/.34)); dh=(y1-y0)/steps
    for i in range(steps):
        l=x0+(.11 if i%2 and inc<0 else 0);r=x1-(.11 if i%2 and inc>0 else 0)
        if r-l<.075:continue
        y=y0+dh*i
        m.box(l,y+.011,-.01,r,y+dh-.011,.078,tone(c,.945+(i%3)*.016))

def palmes(m,x,y,c,width):
    # Médaillon architectural à laurier stylisé. Aucun portrait n'est projeté.
    r=min(.236,width*.20)
    cercle(m,x,y,r,.131,tone(c,.82),20)
    cercle(m,x,y,r,.161,tone(c,1.02),20,.047)
    cercle(m,x,y,r*.605,.136,tone(c,.95),20)
    for sgn in (-1,1):
        def courbe(t):return x+sgn*(r*.69+t*width*.42),y-.08-.082*math.sin(math.pi*t)+t*.16
        for i in range(9):
            u,v=courbe(i/9)
            x1,y1=courbe((i+1)/9)
            m.beam(u,v,x1,y1,.099,.037,tone(c,.86),'stone',True)
            m.beam(u,v,u+sgn*.046,v+.097,.116,.047,tone(c,.99),'stone')

def fronton_angle(m,c):
    # L'égout du CityGML est légèrement incliné, le vrai fronton a une base horizontale.
    x=m.L/2;z=m.H-.205;r=m.L*.5
    m.relief([(0,z-.40),(m.L,z-.40),(m.L,z+.02),(0,z+.02)],-.37,.133,tone(c,.93))
    triangle(m,x,z,m.L+.43,1.98,.257,tone(c,.92))
    for lift in (.18,.274):
        m.beam(x-r-.17,z+lift,x,z+1.98+lift,.34,.12,tone(c,1.02),'stone',True)
        m.beam(x,z+1.98+lift,x+r+.17,z+lift,.34,.12,tone(c,1.02),'stone',True)
    y=z+.70
    cercle(m,x,y,.515,.272,tone(c,.63),32)
    cercle(m,x,y,.537,.346,tone(c,.91),32,.136)
    cercle(m,x,y,.433,.338,tone(c,1.02),32,.043)
    cercle(m,x,y,.348,.277,'696a61',32,mat='metal')
    for j in range(8):
        a=j*math.tau/8;m.beam(x,y,x+.34*math.cos(a),y+.34*math.sin(a),.292,.017,'9b9882')
    m.scene.counter['frontons_angle']+=1

def balustrade(m,y,l,r,c):
    m.box(l,y-.12,-.012,r,y+.03,.444,tone(c,.93))
    m.box(l,y+.72,.243,r,y+.81,.445,tone(c,.96),'stone',back=True)
    m.box(l-.03,y+.804,.218,r+.03,y+.852,.487,c,'stone',back=True)
    n=max(1,int((r-l)/.246));step=(r-l)/n
    for i in range(n):
        x=l+(i+.5)*step
        if i%12==0 or i==n-1:
            m.box(x-.11,y+.02,.206,x+.11,y+.78,.46,tone(c,.91),'stone',back=True)
            continue
        for bottom,top,rad in [(.02,.12,.064),(.12,.25,.041),(.25,.36,.069),(.36,.58,.051),(.58,.69,.031),(.69,.75,.062)]:
            m.tube(x,y+bottom,y+top,.349,rad,tone(c,.92+.02*(i%3)),'stone',6)
    m.scene.counter['balustrades']+=1

def modenature(m,p):
    c=p['stone'];L=m.L;H=m.H
    sx,sy=L/400,H/500
    def z(i):return H-sy*i
    l,r=np.array(p.get('local',(0,400)))*sx
    if p.get('corniche') is not None:
        corn=z(p['corniche'])
        for lo,hi,d,t in [(-.31,-.23,.118,.89),(-.23,-.145,.177,.97),(-.145,-.12,.245,.88),
                           (-.045,.019,.37,.91),(.019,.076,.42,1.03),(.076,.124,.385,.95)]:
            m.box(l,corn+lo,-.01,r,corn+hi,d,tone(c,t))
        for x in np.linspace(l+.21,r-.21,max(2,int((r-l)/.36))):
            m.box(x-.057,corn-.138,-.01,x+.057,corn-.038,.288,tone(c,.96))
        if p['rows'] and p['rows'][0]['form']=='D':
            # Bandes d'ardoise autour des lucarnes, toujours percées.
            slate=m.shape.intersection(box(l,corn+.125,r,H+.2))
            if m.holes:slate=slate.difference(sh.union_all(m.holes))
            m.panel(slate,.009,'51535a','roof')
            for x in np.arange(l+.27,r,.60):
                if not any(a<=x<=b for a,lo,b,hi in [pt.bounds for pt in m.holes if pt.bounds[3]>corn]):
                    strip=slate.intersection(box(x-.012,corn,x+.012,H))
                    if not strip.is_empty:m.panel(strip,.019,'787b7a','metal')
        m.scene.counter['corniches']+=1
    else:corn=H-.27
    for j,i in enumerate(p['frises']):
        y=z(i)
        if abs(y-corn)<.25:continue
        for a,b in bits(m,y,l,r,.06):
            if b-a<.08:continue
            m.box(a,y-.058,-.014,b,y+.031,.086,tone(c,.90))
            m.box(a-.006,y+.031,-.01,b+.006,y+.068,.131,tone(c,.99))
    if 'rustic' in p:
        t,b=p['rustic'];upper=z(t);lower=z(b)
        for i,y in enumerate(np.arange(lower+.037,upper-.028,.343)):
            for a,f in bits(m,y,l,r,.115):
                if f-a<.18:continue
                m.beam(a,y,f,y,.015,.025,tone(c,.57),'stone')
                m.beam(a,y+.024,f,y+.024,.017,.024,tone(c,1.034),'stone')
                for x in np.arange(a+(.51 if i%2 else .93),f-.024,.975):
                    m.beam(x,y,x,min(upper,y+.331),.014,.016,tone(c,.61),'stone')
    if 'pilasters' in p:
        top,bottom=p['pilasters']; y0=z(bottom);y1=z(top)
        for a,b in zip(p['xs'],p['xs'][1:]):
            x=.5*(a+b)*sx
            m.box(x-.143,y0,.0,x+.143,y1,.114,tone(c,.946))
            for xx in (x-.072,x,x+.072):
                m.box(xx-.022,y0+.20,.112,xx+.022,y1-.19,.138,tone(c,.891))
            for y in (y0,y1-.20):
                m.box(x-.176,y,-.012,x+.176,y+.16,.167,tone(c,.956))
                m.box(x-.21,y+.16,.006,x+.21,y+.20,.206,tone(c,.98))
    if 'central' in p:
        for i in p['central']:
            x=sx*i
            m.box(x-.079,z(p['rdc']),-.01,x+.079,corn-.16,.118,tone(c,.90))
    upper=z(p.get('corniche',3))-.328
    lower=z(p['rdc'])+.067
    if 'corners' in p:
        first=min(p['xs'])*sx; last=max(p['xs'])*sx
        width0=p['rows'][1]['width']*sx*.5 if len(p['rows'])>1 else .65
        harpe(m,l+.01,min(l+.62,first-width0-.12),lower,upper,c)
        if p['corners']!='angle':harpe(m,max(r-.62,last+width0+.12),r-.01,lower,upper,c,-1)
    for i in p.get('drains',[]):
        x=sx*i;top=max(H-.38,corn-.14)
        # Descente interrompue au bandeau quand elle surplomberait une vitrine.
        bot=lower if any(q.bounds[0]-.06<x<q.bounds[2]+.06 and q.bounds[1]<.3 for q in m.holes) else -.12
        descente(m,x,top,bot)
    if p.get('balustrade'):balustrade(m,z(p['balustrade']),.025,L-.025,c)
    if p.get('pediment'):fronton_angle(m,c)
    for x,y in p.get('medaillons',[]):
        if p.get('pediment'):palmes(m,sx*x,z(y),c,1.28)
        else:
            cercle(m,sx*x,z(y),.136,.068,tone(c,.84),14)
            cercle(m,sx*x,z(y),.132,.109,tone(c,.99),14,.042)
    # Soubassement et changements de parement, laissés libres aux entrées.
    for a,b in bits(m,.06,l,r,.04):
        if b-a>.095:
            m.box(a,-.42,-.01,b,.40,.056,tone(c,.681),'concrete')
            m.box(a,.37,.00,b,.45,.079,tone(c,.782))
    if 'moderne' not in p and p.get('rows'):
        for i,y in enumerate(np.arange(.48,z(p['rdc'])-.08,.49)):
            for a,b in bits(m,y,l,r,.059):
                if b-a>.19:m.beam(a,y,b,y,.009,.012,tone(c,.67),'stone')
