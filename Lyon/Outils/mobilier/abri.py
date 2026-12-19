"""Abri AB00012, deux directions de parking et trois supports d'affiches.
Lettres et dessins originaux, plan du quartier à partir des tracés métropolitains.
"""
import json
from PIL import Image,ImageDraw
from volume import *
from sources import R
from panneaux import line
from ornements import patina,sky,river
from tremies import yzprism
RED=(173,35,54)
IVORY=(233,230,212)
DARK=(35,39,42)
ALU=(173,174,166)
IRON=(59,67,68)
TINT=(175,215,208)
CITY=(41,75,90)
def neighbourhood():
    """Plan statique sans horaires ni informations voyageurs inventés."""
    w,h=768,462
    img=Image.new('RGB',(w,h),(229,227,217));d=ImageDraw.Draw(img)
    def xy(pt):
        x,y=pt[:2]
        return round((x-842468)*.68),round((6519363-y)*.68)
    def source(layer):
        p=R/'Donnees'/'voirie'/(layer+'.geojson')
        return json.loads(p.read_bytes())['features']
    for feat in source('fpcplandeau'):
        for poly in feat['geometry']['coordinates']:
            for i,ring in enumerate(poly):d.polygon([xy(p)for p in ring],(128,187,209) if not i else (229,227,217))
    roads=source('adraxevoie')
    for th,c in [(4,(201,197,182)),(2,(249,247,233))]:
        for feat in roads:
            wide=feat['properties'].get('nom')in['Cours Gambetta','Quai Jules Courmont','Quai Gailleton',
                'Quai Claude Bernard','Quai Victor Augagneur','Pont de la Guillotière','Rue de la Barre']
            for pts in feat['geometry']['coordinates']:
                d.line([xy(p)for p in pts],c,th+int(wide)*2)
    for x,y,title in [(92,82,'BELLECOUR'),(454,71,'PRÉFECTURE'),(457,274,'GUILLOTIÈRE'),(212,154,'Hôtel-Dieu')]:
        line(img,title,(x-52,y-6,x+52,y+6),CITY)
    d.rectangle((0,0,124,99),CITY)
    line(img,'LYON',(8,14,113,43),IVORY)
    line(img,'Plan de quartier',(7,61,118,76),IVORY)
    x,y=xy((843182.0,6519016.734))
    d.ellipse((x-12,y-12,x+12,y+12),RED,IVORY,3)
    d.ellipse((x-4,y-4,x+4,y+4),IVORY)
    d.rectangle((0,356,w-1,h-1),(241,241,233))
    line(img,'Guillotière – Gabriel Péri',(10,373,329,399),CITY)
    line(img,'D',(18,419,36,444),CITY)
    line(img,'T1',(54,419,90,444),CITY)
    for j,key in enumerate(['C9','C12']):
        m=388+182*j
        d.rectangle((m,380,m+68,419),RED)
        line(img,key,(m+6,387,m+62,412),IVORY)
        line(img,'Bellecour',(m+74,388,m+174,406),CITY)
        d.line((m,432,m+174,432),CITY,2)
    return patina(img)
def poster(theme):
    """Affiches fictives de préférence aux campagnes commerciales photographiées."""
    w,h=384,558
    skycol=(32,78,100)if theme==0 else(146,49,48)
    img=sky(w,h,skycol,(29,50,59));d=ImageDraw.Draw(img)
    poster=river(356,318,theme)
    img.paste(poster,(14,135))
    line(img,'LYON',(18,29,364,104),IVORY,'georgiab.ttf')
    d.rectangle((14,135,369,452),outline=IVORY,width=2)
    line(img,'AU FIL DU RHÔNE'if theme==0 else 'SUR LES QUAIS',(32,480,350,506),IVORY)
    d.line((16,18,368,18),IVORY,2)
    d.line((16,539,368,539),IVORY,2)
    return patina(img,214+theme)
def stopplate():
    im=Image.new('RGB',(512,288),(232,229,220));d=ImageDraw.Draw(im)
    d.rectangle((0,0,511,49),RED)
    d.rectangle((0,0,140,49),DARK)
    line(im,'BUS',(19,9,119,38),IVORY)
    for j,title in enumerate(['C9','C12']):
        y=60+j*57
        d.rectangle((10,y,104,y+50),RED)
        line(im,title,(13,y+8,101,y+40),IVORY)
        line(im,'Bellecour A. Poncet',(119,y+11,489,y+38),DARK)
    d.rectangle((10,177,104,219),(209,181,70))
    line(im,'D  T1',(15,184,99,212),DARK)
    line(im,'Correspondances',(119,184,472,211),DARK)
    line(im,'Guillotière – Gabriel Péri',(13,238,499,275),DARK)
    return im
def lettering(scene):
    key='arrêt_Gabriel_Péri'
    im=Image.new('RGB',(768,92),DARK)
    line(im,'Guillotière – Gabriel Péri',(9,15,759,77),(238,236,230))
    scene.atlas.add(key,im)
    scene.atlas.add('dessertes',stopplate())
    scene.atlas.add('quartier',neighbourhood())
    for i in [0,1]:scene.atlas.add('ville'+str(i),poster(i))
    return key
def advertisement(n):
    n.box(0,0,1.20,1.326,.187,2.025,ALU,r=.042)
    n.box(0,0,.094,1.223,.096,.337,IRON)
    n.box(0,0,2.224,1.311,.152,.025,IRON)
    for i,a in enumerate((180,0)):
        b=n.child(bearing=a,role='decor')
        b.box(0,-.099,1.22,1.224,.013,1.823,DARK,r=.021)
        b.decal(0,-.108,1.22,1.182,1.764,'ville'+str(i),'screen')
        b.box(0,-.10,.25,.107,.012,.018,IRON)
def bus(site):
    name=lettering(site.scene)
    # Centre du toit dans les retours LiDAR à 172,04 m NGF.
    n=site.pcrs('EM3',206.55,'abribus',rx=-.4762,ry=.2008,
        info={'nom':'Guillotière – Gabriel Péri','identifiant':'AB00012',
            'toit_m':[3.87,1.83],'levé':'LiDAR, vues IGN de juin et août 2026'})
    for x in [-1.34,1.34]:
        n.box(x,.632,1.174,.119,.133,2.604,IRON)
        n.box(x,.632,.042,.192,.192,.235,DARK)
        n.box(x,.038,2.323,.092,1.521,.115,IRON,role='decor')
    n.box(0,.655,.186,3.456,.042,.054,IRON)
    n.box(0,.655,2.269,3.456,.055,.048,IRON,role='decor')
    for x,w in [(-1.532,.335),(0,2.577),(1.528,.329)]:
        n.box(x,.655,1.221,w,.016,2.073,TINT,'glass',role='decor')
    advertisement(n.child(-1.677,.036,0,270))
    p=n.child(1.693,.034,0,90)
    for x in [-.621,.621]:p.box(x,0,1.21,.039,.045,2.167,IRON)
    for z in [.152,2.274]:p.box(0,0,z,1.274,.042,.032,IRON)
    p.box(0,0,1.21,1.206,.015,2.103,TINT,'glass',role='decor')
    # Assise suspendue avec longerons et lames longitudinales.
    for x in [-.836,.836]:
        n.box(x,.436,.347,.113,.48,.132,IRON)
        n.box(x,.618,.235,.133,.107,.488,IRON)
    n.box(0,.404,.365,2.127,.37,.11,IRON)
    for j in range(7):
        n.box(0,.213+j*.054,.452,2.225,.046,.071,ALU,r=.013,k=1,role='decor')
    n.box(0,.597,1.421,1.480,.071,.939,IRON,r=.023,role='decor')
    n.decal(0,.556,1.421,1.442,.893,'quartier',role='decor')
    n.child(0,.636,1.421,0).decal(0,0,0,1.445,.893,'quartier',role='decor')
    # Toit mince en tôle, aile inclinée, joint et nez frontal poli.
    roof=n.child(role='decor')
    yzprism(roof,-1.933,1.933,np.array([[-.911,2.418],[.89,2.35],[.932,2.414],[-.911,2.49]]),0,0,ALU,'metal')
    roof.box(0,-.914,2.456,3.871,.052,.109,PALE,r=.028)
    roof.box(0,-.79,2.389,3.180,.07,.014,(234,223,199),'light')
    roof.box(.473,-.834,2.566,1.543,.084,.187,DARK,r=.019)
    roof.decal(.473,-.878,2.566,1.51,.171,name)
    for x in [.235,1.095]:roof.box(x,.033,2.565,.063,.071,.226,IRON)
    roof.box(.665,.033,2.928,1.184,.095,.688,DARK,r=.03)
    roof.decal(.665,-.017,2.928,1.136,.639,'dessertes',r=.018)
    # Drapeau secondaire lisible pour un conducteur venant de l'est.
    side=roof.child(1.591,.032,0,90)
    for x in [-.267,.267]:side.box(x,0,2.57,.047,.05,.255,ALU)
    side.box(0,0,2.936,1.058,.092,.62,DARK,r=.014)
    for az in (180,0):side.child(bearing=az).decal(0,-.049,2.936,1.018,.574,'dessertes',r=.013)
def billboard(n,index):
    n.stack(0,0,[(-.126,.165),(.068,.165),(.092,.115),(.937,.112)],IRON,n=10)
    n.box(0,0,1.742,1.377,.212,2.022,IRON,r=.089)
    n.box(0,0,2.711,1.397,.222,.056,PALE,r=.021,role='decor')
    for j,az in enumerate([180,0]):
        m=n.child(bearing=az,role='decor')
        m.box(0,-.111,1.743,1.296,.035,1.941,DARK,r=.04)
        m.decal(0,-.132,1.743,1.237,1.826,'ville'+str((j+index)%2),'screen')
        m.box(0,-.129,.798,.22,.006,.02,PALE)
def parking(site):
    n=site.place('Parking-Gambetta',1196.55,11.12,125,'direction','LiDAR et vues IGN',role='barrier',
                 info=['Fosse aux Ours','Antonin Poncet'])
    n.pole(0,0,-.17,3.612,.058,DARK,n=10)
    n.box(0,0,.02,.28,.28,.044,PALE)
    for j,label in enumerate(['FOSSE AUX OURS','ANTONIN PONCET']):
        p=n.child(0,0,3.474-j*.642,bearing=190 if not j else 180,role='decor')
        p.box(-.847,-.118,0,2.102,.139,.534,ALU,r=.054)
        p.box(-.847,-.195,0,2.037,.044,.501,DARK,r=.044)
        for z in [-.133,.133]:p.box(-.84,-.038,z,1.812,.055,.053,STEEL)
        im=Image.new('RGB',(780,192),DARK);d=ImageDraw.Draw(im)
        d.rounded_rectangle((5,5,774,186),17,outline=ALU,width=2)
        d.rectangle((124,93,642,158),(50,56,52))
        line(im,label,(108,20,655,81),IVORY,'georgia.ttf')
        yellow=(234,207,54)
        line(im,'P',(12,34,112,148),yellow)
        if j==0:
            d.line((678,129,737,58),yellow,11)
            d.line((685,58,737,58,737,110),yellow,11)
        else:
            d.line((656,98,702,49,745,98),yellow,11)
            d.line((702,50,702,146),yellow,11)
        key=p.scene.atlas.add('P-Ville-'+str(j),im)
        p.decal(-.847,-.22,0,2.008,.485,key,r=.042)
def furniture(site):
    bus(site);parking(site)
    for key,b,d in [('EM1',95,1),('EM2',19,0),('EM4',115,1)]:
        billboard(site.pcrs(key,b,'affichage urbain'),d)
