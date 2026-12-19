"""Décors originaux calculés à partir des couleurs observées, sans reprojection photographique."""
import math,random
import numpy as np
from PIL import Image,ImageDraw
from panneaux import line
BRASS=(183,135,75)
GOLD=(219,178,101)
BONE=(229,208,161)
GARNET=(96,43,51)
PEACOCK=(25,70,78)
MINT=(102,139,133)
SKY=(125,169,185)
INK=(42,46,54)
def patina(img,seed=12,intensity=2.2):
    k=np.random.default_rng(seed)
    nx,ny=img.size
    data=np.asarray(img).astype('float32')
    grain=k.normal(0,intensity,(ny,nx,1)).astype('float32')
    large=Image.fromarray(k.normal(124,3,(max(1,ny//19),max(1,nx//19))).astype('uint8')).resize((nx,ny),Image.Resampling.BICUBIC)
    data+=grain+(np.asarray(large).astype('float32')[:,:,None]-124)*.7
    return Image.fromarray(np.uint8(np.clip(data,0,255)))
def sky(w,h,c0,c1):
    a=np.linspace(np.array(c0),np.array(c1),h)
    return Image.fromarray(np.uint8(np.repeat(a[:,None,:],w,axis=1)))
def wheel(d,x,y,r):
    for i in range(20):
        a=math.tau*i/20;xx=x+r*math.cos(a);yy=y+r*math.sin(a)
        d.line((x,y,xx,yy),BONE,2)
        d.rounded_rectangle((xx-r*.08,yy-r*.05,xx+r*.08,yy+r*.08),r*.025,GARNET,GOLD,2)
    d.ellipse((x-r,y-r,x+r,y+r),outline=GOLD,width=5)
    d.ellipse((x-r*.88,y-r*.88,x+r*.88,y+r*.88),outline=BONE,width=2)
    for k in [-1,1]:
        d.line((x+k*r*.45,y+r*1.14,x,y),BONE,8)
        d.line((x+k*r*.45,y+r*1.14,x,y),GOLD,3)
    d.ellipse((x-r*.085,y-r*.085,x+r*.085,y+r*.085),fill=BRASS,outline=BONE,width=3)
def river(w,h,mode):
    k=random.Random(274+mode)
    img=sky(w,h,SKY,(241,211,172))
    d=ImageDraw.Draw(img)
    for i in range(12):
        x=k.randrange(w);y=k.randrange(15,h//4)
        d.ellipse((x-35,y-6,x+35,y+6),(229,216,190))
    for j in range(2):
        pts=[(x,h*(.50-.09*math.sin(x/90.+j)-.04*k.random()))for x in range(-10,w+40,13)]
        d.polygon(pts+[(w,h),(0,h)],(76+j*26,106+j*17,116-j*15))
    for x in range(0,w,37):
        y=h*k.uniform(.44,.55)
        d.rectangle((x,y,x+37,h*.71),k.choice([BONE,(197,150,106),(188,121,86)]))
        d.polygon([(x-2,y),(x+18,y-8),(x+38,y)],GARNET)
        for i in range(3):
            for j in range(3):
                d.rectangle((x+4+11*i,y+4+j*10,x+8+11*i,y+10+j*10),PEACOCK)
    if mode==0:
        x=w*.55;y=h*.38
        d.rectangle((x-117,y+16,x+117,h*.69),BONE)
        d.polygon([(x-122,y+18),(x-109,y+2),(x+109,y+2),(x+122,y+18)],INK)
        d.pieslice((x-39,y-38,x+39,y+44),180,360,PEACOCK)
        d.rectangle((x-40,y,x+40,y+16),BRASS)
        d.rectangle((x-9,y-56,x+9,y-33),PEACOCK)
        d.line((x,y-56,x,y-70),INK,4)
        for i in range(-7,8):
            d.rounded_rectangle((x+15*i-4,y+29,x+15*i+4,y+47),4,PEACOCK)
            d.rounded_rectangle((x+15*i-5,y+54,x+15*i+5,h*.70),4,PEACOCK)
    elif mode==1:wheel(d,w*.53,h*.42,h*.236)
    else:
        for x in [w*.35,w*.65]:
            d.polygon([(x-12,h*.7),(x-6,h*.2),(x+6,h*.2),(x+12,h*.7)],BONE)
            d.line((x-5,h*.2,x+5,h*.2),BRASS,9)
            d.line((x,h*.2,x,h*.13),BRASS,3)
    d.rectangle((0,h*.69,w,h),(83,137,148))
    for i in range(280):
        x=k.randrange(w);y=k.uniform(h*.70,h)
        d.line((x,y,x+k.randint(8,52),y),k.choice([MINT,BONE,PEACOCK]),1)
    if mode==2:
        for i in [0,w*.35,w*.65]:
            xx=w*.35 if i==0 else w*.65 if i<w*.6 else w
            a,b=(h*.60,h*.2) if i==0 else (h*.2,h*.2 if xx<w else h*.6)
            pts=[]
            for j in range(40):
                t=j/39.;x=i+t*(xx-i);y=a+(b-a)*t+h*.29*4*t*(1-t)
                pts.append((x,y))
                if j%4==0:d.line((x,y,x,h*.708),BONE,2)
            d.line(pts,INK,4)
        d.line((0,h*.703,w,h*.703),GARNET,8)
    return img
def leaf(d,x,y,a,size,col):
    c=math.cos(a);s=math.sin(a)
    d.polygon([(x+size*(c*xx-s*yy),y+size*(s*xx+c*yy))for xx,yy in ((0,0),(.32,.23),(.72,.19),(1.,0),(.72,-.19),(.32,-.23))],col)
def motif(d,x,y,rad):
    for i in range(8):leaf(d,x,y,math.pi*i/4,rad,BRASS if i%2 else GOLD)
    d.ellipse((x-rad*.29,y-rad*.29,x+rad*.29,y+rad*.29),GARNET,outline=BONE,width=2)
def medallion(mode):
    img=Image.new('RGB',(640,320),INK)
    d=ImageDraw.Draw(img)
    d.rounded_rectangle((2,4,638,317),79,GARNET,GOLD,8)
    frame=(58,22,582,298)
    picture=river(524,276,mode)
    stencil=Image.new('L',picture.size)
    ImageDraw.Draw(stencil).ellipse((0,0,523,275),255)
    img.paste(picture,(58,22),stencil)
    d.ellipse(frame,outline=BRASS,width=8)
    d.ellipse((63,27,577,293),outline=GOLD,width=3)
    for s in [-1,1]:
        x=320+s*260
        for sign in [-1,1]:
            for i in range(5):
                x0=x-s*i*20;y0=160+sign*(84+10*i)
                leaf(d,x0,y0,(1.27+i*.32)*s*sign,38,GOLD if i%2 else BRASS)
        motif(d,x,160,40)
    for i in range(29):
        a=i*math.tau/29;x=320+294*math.cos(a);y=160+148*math.sin(a)
        d.ellipse((x-4,y-4,x+4,y+4),BONE)
    return patina(img,mode)
def shutter():
    w=476;h=720
    img=Image.new('RGB',(w,h),(60,55,53))
    d=ImageDraw.Draw(img)
    for j in range(0,h,9):
        d.line((0,j,w,j),(32,30,31))
        d.line((0,j+2,w,j+2),(80,73,71))
        d.line((0,j+7,w,j+7),(52,47,45))
    for x in [8,17,w-18,w-9]:
        d.line((x,0,x,h),(44,40,40),4)
    d.rectangle((0,h-23,w,h),(42,39,42))
    d.line((0,h-24,w,h-24),BRASS,2)
    for x in [66,w-66]:
        d.rounded_rectangle((x-15,h-37,x+15,h-20),4,INK,BRASS,2)
    return patina(img)
def booth():
    img=sky(580,450,(26,52,66),(49,103,114))
    d=ImageDraw.Draw(img)
    for t,col in [(6,GOLD),(12,MINT),(24,BONE),(30,BRASS)]:
        d.rounded_rectangle((t,t,579-t,449-t),19,outline=col,width=3)
    wheel(d,290,226,108)
    for x in [74,506]:
        for y in [74,376]:motif(d,x,y,35)
        for y in [151,192,233,274]:
            leaf(d,x,y,-.55,32,BRASS);leaf(d,x,y,-2.62,32,GOLD)
    line(img,'CARROUSEL',(115,46,465,99),BONE,'georgiab.ttf')
    line(img,'LYON',(155,362,425,398),GOLD,'georgiab.ttf')
    return patina(img,164)
def cloth(color,seed):
    h,w=512,298;v,u=np.mgrid[0:h,0:w];u=u/w;v=v/h
    amount=np.cos(u*math.pi*2)*4+np.sin(38*u+2*v)*1.6+np.sin(u*math.pi*62)*1.75
    amount-=14*np.exp(-np.minimum(u,1-u)*30)
    a=np.array(color)[None,None,:]+amount[:,:,None]
    return patina(Image.fromarray(np.uint8(np.clip(a,0,255))),seed=seed,intensity=1.45)
def ornament_tiles(scene):
    for i in range(3):scene.atlas.add('vue_'+str(i),medallion(i))
    scene.atlas.add('caisse',booth())
    scene.atlas.add('volet',shutter())
    scene.atlas.add('soie0',cloth((228,198,149),182))
    scene.atlas.add('soie1',cloth((196,157,157),243))

