"""Points de vue Panoramax IGN sous Licence Ouverte. Aucune image embarquée."""
from level import *
from acquire import get
from pyproj import Transformer
import hashlib, time

def grab(s,t,year):
    lon,lat=Transformer.from_crs(2154,4326,always_xy=True).transform(*world(s,t))
    back=Transformer.from_crs(4326,2154,always_xy=True)
    tag=f'vue-{s}-{t}-{year}'
    p=CACHE/(tag+'.jpg')
    if p.exists():return
    api='https://panoramax.ign.fr/api/search'
    url=api+f'?bbox={lon-.00028},{lat-.00023},{lon+.00028},{lat+.00023}&limit=100'
    res=json.loads(get(url))
    valid=[]
    for f in res['features']:
        props=f['properties']
        if props.get('license')!='etalab-2.0': continue
        if not props['datetime'].startswith(str(year)): continue
        pos=local(*back.transform(*f['geometry']['coordinates'][:2]))
        valid.append((np.linalg.norm(np.subtract(pos,(s,t))),f,pos))
    if not valid:
        print(tag,'absent');return
    dist,f,pos=min(valid,key=lambda val:val[0])
    props=f['properties']
    asset=f['assets']['hd']['href']
    print(tag,np.round(pos,2),str(props.get('geovisio:producer'))[:130],asset)
    assert asset.startswith('https://panoramax.ign.fr/api/pictures/')
    raw=get(asset)
    assert raw[:2]==b'\xff\xd8'
    p.write_bytes(raw)
    note=dict(source='Panoramax IGN',producer=props.get('geovisio:producer'),
              date=props['datetime'],azimuth=props.get('view:azimuth'),
              url=asset,query=url,license=props.get('license'),sha256=hashlib.sha256(raw).hexdigest(),
              location_st=pos,source_id=f['id'])
    (DATA/(tag+'.provenance.json')).write_text(json.dumps(note,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':
    for s,t,year in [(104,0,2026),(104,0,2023),(47,11,2026),(4,6,2026),(188,-3,2026),(188,30,2023),(186,-29,2023),
                     (194,0,2023),(194,121,2023),(193,-96,2023)]:
        try:grab(s,t,year)
        except Exception as e: print(str(e)[:150])
        time.sleep(1)
