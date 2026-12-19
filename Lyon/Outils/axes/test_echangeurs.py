"""Rejoue les six points témoins aux changements de niveau."""
from controle_axes import probe,load_tile
from generer import *

PROBES = [
    ('Bretelle 2 Porte de La Pape',845250.300,6523018.150,170.440),
    ('Laurent Bonnevay intérieur',848402.016,6519777.300,175.613),
    ('A43 vers Chambéry',849617.116,6515731.008,205.183),
    ('A450 vers A7, amont',842200.350,6512132.400,162.110),
    ('A450 vers A7, aval',842204.184,6512134.600,162.041),
    ('Bataille de Stalingrad',844495.208,6522140.566,169.298),
]


def main():
    out=CACHE/'echangeurs'
    for k in ('meshes','masques','dalles'):
        (out/k).mkdir(parents=True,exist_ok=True)
    g=Network(DEFAULT)
    appuis=Appuis()
    priorite=Priorite()
    remade={}
    checks=[]
    for label,e,n,h in PROBES:
        key=nom(e//TILE*TILE,n//TILE*TILE)
        if key not in remade:
            rec=cook(int(e//TILE)*TILE,int(n//TILE)*TILE,g,priorite,appuis,out)
            json_out(out/'dalles'/(key+'.json'),rec)
            v,f=load_tile(out,rec)
            remade[key]=v[f]
        dz,grade=probe(np.array([[e,n,h]]),remade[key])
        row=dict(site=label,tile=key,abs_dz_m=round(float(abs(dz[0])),5),slope=round(float(grade[0]),5))
        checks.append(row)
        print(row,flush=True)
    json_out(out/'controle.json',checks)
    if any(v['abs_dz_m']>.075 or v['slope']>.14 for v in checks):
        raise SystemExit(1)


if __name__=='__main__':
    main()

