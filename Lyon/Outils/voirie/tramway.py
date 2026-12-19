"""Rails noyés du tramway T1 à la traversée de la place Gabriel-Péri."""
from projection import *
from peinture import bande

def tramway(support,road):
    axe=voie_tram()
    plate=axe.buffer(3.2,cap_style='flat',quad_segs=3).intersection(road)
    # Largeurs de gorge et de champignon estimées. Entraxe des files mesuré
    # sur les quatre axes PCRS à chaque extrémité de l'interruption du levé.
    xy=sh.get_coordinates(axe.segmentize(.5))
    tangent=np.gradient(xy,axis=0)
    tangent/=np.linalg.norm(tangent,axis=1)[:,None]
    norm=tangent[:,::-1]*[1,-1]
    ecart=np.interp(xy[:,1],[-53.2,21.5],[1.498,1.460])
    demi=np.interp(xy[:,1],[-53.2,21.5],[.752,.749])
    metal=[];gorge=[];guidage=[]
    for voie in [-1,1]:
        centre=xy+(ecart*voie)[:,None]*norm
        for rail in [-1,1]:
            pos=centre+(demi*rail)[:,None]*norm
            metal.append(bande(LineString(pos),.064))
            contre=pos-.051*rail*norm
            gorge.append(bande(LineString(contre),.038))
            metal.append(bande(LineString(contre-.026*rail*norm),.012))
    # Les voies sont roulables au croisement et leurs rails ne créent aucun ressaut de collision.
    lo,hi=axe.project(Point(234.5,-35.)),axe.project(Point(245.,-11.))
    for sign in [-1,1]:
        trait=substring(axe,lo,hi).offset_curve(3.27*sign)
        for t in np.arange(0.,trait.length,1.45):
            guidage.append(bande(substring(trait,t,min(t+.57,trait.length)),.16))
    support.draper('tram-plateforme',polygones(plate),[113,108,102],.0035,'asphalt',variation=1.5)
    support.draper('tram-rails',metal,[162,158,148],.011,'metal',variation=3.0)
    support.draper('tram-gorges',gorge,[43,41,38],.007,'metal',variation=.8)
    support.draper('tram-guidage',guidage,[188,182,169],.0145,'paint',variation=2.5)
    print('Plateforme tram (m, m²)',round(axe.intersection(plate).length,2),round(plate.area,2))
    export('tram.geojson',[(plate,{'role':'tram'})])
    return plate
if __name__=='__main__':
    tramway(Support.lire(),wc('chaussees'))

