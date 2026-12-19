"""Assemblage des deux rives, sans dépendance au moteur ou aux chemins d'utilisateur."""
from surface import *
import gradins,ouest,nord,promenade,sport,fleuve,details
from hautes import limits

def bank_east(parts,paths):
    s=parts['S0'][0]
    h=limits()['east']
    shore=paths['S0'][0][0,:2]
    # Les deux fermetures restent en eau. Le plan du photomaillage source conserve les ouvrages voisins.
    q=sh.Polygon(np.vstack([s[:2,:2],gradins.south_return(parts)[:,:2],s[2:,:2],h[:,:2],[-70.,h[-1,1]],[-100.,shore[1]],shore]))
    assert q.is_valid,sh.is_valid_reason(q)
    return q
def make():
    m=Meshes()
    fleuve.water_mesh(m)
    banks=[ouest.westbank(m)]
    parts=gradins.sections()
    gradins.make(m,parts)
    sport.make(m,parts)
    paths,lakes=promenade.make(m,parts)
    nord.make(m,parts,paths,lakes)
    banks.append(bank_east(parts,paths))
    return m,banks,parts,paths,lakes
def publish(m,banks,objects=None):
    counts=m.export()
    fleuve.mask(name='masque-eau')
    mask=fleuve.mask(banks)
    values=dict(components=counts,details=objects,mask_m2=float(mask.area),body_m2=fleuve.body().area,
                bank_m2=[g.difference(fleuve.body()).area for g in banks])
    f=OUT/'bilan.json'
    f.write_text(json.dumps(values,indent=2),encoding='utf-8')
    print('TOTAL',sum(v['triangles'] for v in counts.values()),'triangles')
    print('quais hors eau',values['bank_m2'])
    print('masque',values['mask_m2'])
if __name__=='__main__':
    m,banks,parts,paths,lakes=make()
    items=details.decorate(m,paths)
    print(items)
    publish(m,banks,items)





