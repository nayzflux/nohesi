"""Tôlerie, faces et pictogrammes redessinés en coordonnées métriques.
Les textes reflètent les mentions lisibles des prises de vues et du plan.
"""
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from volume import *
CREME=(233,230,217)
INK=(28,31,34)
BLEU=(17,64,145)
BICYC=(15,93,76)
RED=(185,28,44)
YELLOW=(245,201,57)
SILVER=(146,149,144)
BACK=(131,138,139)
@lru_cache(None)
def font(name,size):
    for f in [name,'arialbd.ttf','DejaVuSans-Bold.ttf']:
        try:return ImageFont.truetype(f,size)
        except OSError:pass
    return ImageFont.load_default(size=size)
def line(img,msg,bbox,col=INK,name='arialbd.ttf',pad=.03,stretch=1.38):
    """Texte rasterisé sur un rectangle avec une déformation horizontale bornée."""
    if not msg:return
    x,y,x1,y1=bbox
    w,h=round((x1-x)*(1-pad*2)),round((y1-y)*(1-pad*2))
    t=font(name,160)
    a,b,c,d=t.getbbox(msg);buf=Image.new('L',(max(c-a+4,1),max(d-b+4,1)))
    ImageDraw.Draw(buf).text((2-a,2-b),msg,255,font=t)
    tw=min(w,round(buf.width*h/buf.height*stretch))
    if tw<1 or h<1:return
    tile=buf.resize((tw,h),Image.Resampling.LANCZOS)
    px=round((x+x1-tw)/2);py=round((y+y1-h)/2)
    img.paste(col,(px,py,px+tw,py+h),tile)
def bike(d,x,y,s,c):
    """Pictogramme vélo, centre en (x, y)."""
    r=.18*s;k=round(.04*s)
    for dx in [-.27,.27]:
        xc=x+dx*s;yc=y+.1*s
        d.ellipse((xc-r,yc-r,xc+r,yc+r),outline=c,width=k)
    def chain(pts):
        d.line([(x+a*s,y+b*s)for a,b in pts],c,k,joint='curve')
    chain([(-.27,.10),(-.12,-.1),(.2,-.1),(0,.1),(-.27,.10)])
    chain([(0,.1),(-.13,-.2)])
    chain([(-.19,-.2),(-.07,-.2)])
    chain([(.27,.1),(.15,-.26),(.25,-.26)])
def road_icon(img,kind,x,y,h,c):
    d=ImageDraw.Draw(img);r=h/2
    if kind=='park':
        line(img,'P',(x-r,y-r,x+r,y+r),YELLOW,'arialbd.ttf')
    elif kind=='hopital':
        d.rectangle((x-r*.8,y-r*.25,x+r*.8,y+r*.25),RED)
        d.rectangle((x-r*.25,y-r*.8,x+r*.25,y+r*.8),RED)
    elif kind=='auto':
        for s in [-1,1]:
            d.polygon([(x+s*.85*r,y+r),(x+s*.45*r,y+r),(x+s*.17*r,y-r),(x+s*.37*r,y-r)],c)
        d.rectangle((x-r,y-r*.55,x+r,y-r*.34),c)
        for t in [-.77,.77]:d.rectangle((x+r*t-2,y-r*.55,x+r*t+2,y+r*.1),c)
    elif kind=='cycle':bike(d,x,y,1.3*h,c)
def dirface(scene,msg,side,w,h,style='urbain',icon=''):
    arrow=1 if side.startswith('R') else -1
    key='direction|%s|%s|%.2f|%.2f|%s|%s'%(msg,side,w,h,style,icon)
    if key in scene.atlas.textures:return key
    W,H=round(w*360),round(h*360)
    bg,fg={'urbain':(CREME,INK),'auto':(BLEU,CREME),'park':(INK,CREME),'muet':((183,181,172),(152,151,143)),
           'cycle':(BICYC,CREME)}[style]
    im=Image.new('RGB',(W,H),bg);d=ImageDraw.Draw(im)
    shoulder=round(H*.45)
    if side in ['R','L']:
        poly=[(8,7),(W-shoulder-4,7),(W-9,H//2),(W-shoulder-4,H-8),(8,H-8),(8,7)]
        if arrow<0:poly=[(W-1-x,y)for x,y in poly]
        d.line(poly,fg,width=4,joint='curve')
        left,right=(14,W-shoulder-10)if arrow>0 else(shoulder+10,W-14)
    else:
        d.rounded_rectangle((5,5,W-6,H-6),radius=12,outline=fg,width=4)
        left,right=15,W-15
        t=W-H*.4 if arrow>0 else H*.4
        d.line((t-H*.21,H*.5,t+H*.21,H*.5),fg,8)
        d.line((t-arrow*H*.03,H*.3,t+arrow*H*.19,H*.5,t-arrow*H*.03,H*.7),fg,8)
        if arrow>0:right-=H*.68
        else:left+=H*.68
    if icon:
        sym_right=(icon=='auto' and side=='L') or (icon=='cycle' and arrow<0)
        sym_h=H*(.56 if icon!='hopital'else .67)
        pos=right-sym_h*.64 if sym_right else left+sym_h*.64
        road_icon(im,icon,pos,H/2,sym_h,fg)
        if sym_right:right-=sym_h*1.35
        else:left+=sym_h*1.35
    lines=msg.split('|')
    if len(lines)>1:
        for i,m in enumerate(lines):line(im,m,(left,(.14+.39*i)*H,right,(.46+.39*i)*H),fg,'arialbd.ttf',.02)
    else:line(im,msg,(left,H*.22,right,H*.77),fg,'arialbd.ttf',.015,1.65)
    return scene.atlas.add(key,im)
def planks(node,rows,zmax=4.0,width=1.8):
    """Flèches superposées, position donnée au pied du fût."""
    node.pole(0,0,-.32,zmax+.07,.056,COAL,n=12)
    node.pole(0,0,zmax+.06,zmax+.098,.062,STEEL,n=12)
    node.pole(0,0,-.03,.095,.086,BLACK,n=10)
    z=zmax
    for side,msg,style,icon in rows:
        h=(.46 if '|' in msg else .305)
        if style=='cycle':h=.325
        if style=='muet':h=.388
        w=width
        sx=1 if side.startswith('R')else -1
        xc=(w*.154*sx) if side in ['R','L']else .04
        cz=z-h/2
        if side in ['R','L']:
            a=h*.45
            ring=np.array([[-w/2,-h/2],[w/2-a,-h/2],[w/2,0],[w/2-a,h/2],[-w/2,h/2]])
            if sx<0:ring=ring[::-1]*[-1,1]
        else:ring=rounded(w,h,.026,k=2)
        ring=ring+[xc,cz]
        node.slab(ring,-.116,-.032,BACK,role='decor')
        key=dirface(node.scene,msg,side,w,h,style,icon)
        node.screen(ring,-.118,key,role='decor')
        for j in [-1,1]:
            node.box(xc,-.016,cz+j*h*.29,w*.88,.034,.026,PALE,role='decor')
            node.box(0,.026,cz+j*h*.29,.13,.076,.035,SILVER,role='decor')
        z-=h+.054
def roundface(scene,code):
    key='signal_'+code
    if key in scene.atlas.textures:return key
    size=384;im=Image.new('RGB',(size,size),CREME);d=ImageDraw.Draw(im)
    d.ellipse((8,8,375,375),fill=RED if code=='B1' else BLEU)
    if code=='B1':
        d.rectangle((51,161,333,223),CREME)
    elif code=='B2a':
        d.ellipse((8,8,375,375),fill=CREME,outline=RED,width=39)
        d.line((235,286,235,159,113,159),INK,width=28,joint='curve')
        d.polygon([(124,99),(124,220),(69,159)],INK)
        d.line((76,76,308,308),RED,width=35)
    elif code=='B21':
        d.line((108,276,108,193,118,171,139,160,242,160),CREME,width=35,joint='curve')
        d.polygon([(227,90),(303,160),(227,230)],CREME)
    elif code=='B27':
        d.rounded_rectangle((59,126,320,242),21,fill=CREME)
        for i in range(5):d.rectangle((71+49*i,144,111+49*i,185),BLEU)
        for i in [104,270]:d.ellipse((i-24,212,i+24,260),CREME,outline=BLEU,width=5)
    elif code=='B22':bike(d,192,190,276,CREME)
    else:raise KeyError(code)
    return scene.atlas.add(key,im)
def rectface(scene,code):
    key='signal_'+code
    if key in scene.atlas.textures:return key
    im=Image.new('RGB',(320,320),CREME);d=ImageDraw.Draw(im)
    if code=='C113':
        d.rounded_rectangle((11,11,308,308),18,fill=BLEU)
        bike(d,160,160,298,CREME)
    elif code=='saufVelo':
        im=Image.new('RGB',(512,192),CREME);d=ImageDraw.Draw(im)
        d.rounded_rectangle((8,8,503,183),16,outline=INK,width=5)
        line(im,'SAUF',(25,49,225,139))
        bike(d,355,98,216,INK)
    elif code=='gauche':
        d.rounded_rectangle((6,6,313,313),18,outline=INK,width=8)
        d.line((72,252,252,72),INK,width=26)
        d.line((72,135,72,252,189,252),INK,width=26,joint='curve')
    else:raise KeyError(code)
    return scene.atlas.add(key,im)
def disque(node,code,z=2.86,diam=.61,offset=.13):
    ring=circle(32)*diam*.5+[0,z]
    node.slab(ring,-offset,-offset+.032,BACK,role='decor')
    node.screen(ring,-offset-.0015,roundface(node.scene,code),role='decor')
    for s in [-1,1]:node.box(0,-offset+.047,z+s*diam*.2,diam*.7,.031,.023,SILVER,role='decor')
def carre(node,code,z=2.62,w=.57,h=None,offset=.087):
    if h is None:h=w
    node.box(0,-offset+.016,z,w,.032,h,BACK,r=.022,role='decor')
    node.decal(0,-offset-.002,z,w,h,rectface(node.scene,code),r=.022,role='decor')
def m12(node,z=1.85,d=.37):
    ring=np.array([[-d*.5,d*.289],[0,-d*.577],[d*.5,d*.289]])+[0,z]
    node.slab(ring,-.09,-.068,BACK,role='decor')
    key='M12'
    if key not in node.scene.atlas.textures:
        im=Image.new('RGB',(312,270),CREME);d=ImageDraw.Draw(im)
        d.polygon([(0,0),(311,0),(156,269)],RED)
        d.polygon([(40,22),(271,22),(156,225)],CREME)
        bike(d,149,73,125,(226,167,41))
        d.polygon([(126,123),(157,123),(157,107),(185,130),(157,152),(157,136),(126,136)],(219,159,37))
        node.scene.atlas.add(key,im)
    node.screen(ring,-.092,key,role='decor')
def directions(site):
    def w(side,label,style='urbain',icon=''):return side,label,style,icon
    def p(side,label):return w(side,label,'park','park')
    def pile(name,x,y,bear,z,rows,width=1.84):
        anchor=site.place(name,x,y,bear,'direction','LiDAR et vues IGN',role='barrier',info=[r[1] for r in rows])
        planks(anchor,rows,z,width)
    pile('Bellecour-Nord',749.83,192.86,133,4.08,[
       w('L','BELLECOUR|VIEUX LYON'),p('L','BELLECOUR'),p('L','SAINT GEORGES'),w('L','Office de Tourisme')])
    pile('Bellecour-Sud',733.75,178.32,41,4.36,[
       w('R','BELLECOUR|VIEUX LYON'),w('R','Office de Tourisme'),p('R','BELLECOUR'),p('R','SAINT GEORGES'),p('L','ANTONIN PONCET')],1.96)
    for name,e,n,a,side in [('Grolée',775.08,186.31,181,'R'),('République',787.1,182.08,247,'L')]:
        pile(name,e,n,a,3.83,[w(side,'CROIX-ROUSSE'),p(side,'GROLÉE'),p(side,'RÉPUBLIQUE')],1.81)
    pile('Guillotière',783.98,154.27,334,2.88,[w('L','GUILLOTIÈRE')],1.79)
    pile('Piscine',790.56,153.51,341,3.02,[w('R','Piscine|du Rhône')],2.20)
    pile('Lyon-Centre',1044.30,82.19,188,3.35,[w('L','LYON-CENTRE'),p('L','ANTONIN PONCET')],1.77)
    for name,e,n,az,side in [('Quai-Côté-Rhône',1033.68,57.31,63,'L'),('Quai-Côté-Raspail',1045.89,52.60,340,'R')]:
        pile(name,e,n,az,4.86,[w(side,'A 6  PARIS|A 7  MARSEILLE','auto','auto'),w(side,'','muet'),
            w(side,'LA CONFLUENCE'),w(side,'UNIVERSITÉS'),w(side,'Gare Perrache'),w(side,'St Joseph St Luc','urbain','hopital')],1.93)
    pile('Préfecture',1048.76,53.92,343,3.54,[
        w('L','GUILLOTIÈRE|LA PRÉFECTURE'),w('L','Commissariat de Police'),p('L','FOSSE AUX OURS')],1.83)
    pile('Vélo-Nord',1051.51,91.54,22,3.18,[
        w('Rc','VIEUX LYON|BELLECOUR','cycle','cycle'),w('Lc','GRANGE BLANCHE|GUILLOTIÈRE','cycle','cycle')],1.25)
    pile('Vélo-Gambetta',1094.61,53.98,123,3.55,[
        w('Rc','PART-DIEU','cycle','cycle'),w('Lc','GERLAND','cycle','cycle'),w('Rc','BELLECOUR','cycle','cycle')],1.39)
    for i,x,y,b,code,z,d in [
        ('B2a-Bellecour',727.13,181.88,288,'B2a',2.52,.62),
        ('B27-Courmont',788.45,190.71,198,'B27',2.58,.58),('B27-Gambetta',1086.87,37.65,294,'B27',2.92,.59),
        ('Vélo-Pont-O',791.60,157.25,287,'C113',2.52,.56),('Vélo-Pont-E',1033.68,84.87,111,'C113',2.53,.56)]:
        m=site.place(i,x,y,b,'signal','LiDAR et vues IGN'if i!='B27-Courmont'else'Vue IGN',role='barrier')
        m.pole(0,0,-.25,z+.15,.041,STEEL,n=8)
        if code=='C113':carre(m,code,z,d)
        else:disque(m,code,z,d,.09)
        if code=='B27':
            if i=='B27-Gambetta':carre(m,'gauche',z-.57,.40)
            else:carre(m,'C113',z-.64,.51)

