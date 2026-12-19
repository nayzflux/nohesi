"""Index Panoramax IGN des prises de vue de référence sous Licence Ouverte.
Recherche par boîtes le long de la chaussée, téléchargement d'une sélection sur demande.
"""
import argparse, json, os, re, time, hashlib
from pathlib import Path
import numpy as np
import cv2, requests
from collections import Counter
import shapely as sh
from batie import ORIGIN, AXIS, CENTER, TRANS, INV, index, planes
from sources import get_json, PANORAMAX, DATA, CACHE, record

PHOTO=DATA/'ign'
LIC='https://alliance.numerique.gouv.fr/licence-ouverte-open-licence/'
WGS=INV
def gather(fetch=False):
    catalog={}
    for n,(x,y) in enumerate([(-450,245),(-380,235),(-310,200),(-250,170),(-250,125),(40,60),(110,40),(180,0),(250,-35),(305,-50)]):
        p=ORIGIN+[x,y]
        box=(*WGS.transform(*(p-[55,52])),*WGS.transform(*(p+[55,52])))
        bbox=','.join(f'{v:.7f}' for v in box)
        page=get_json(PHOTO/f'search-{n}.json',PANORAMAX+'search',fetch,
                      dict(bbox=bbox,limit=400),'Panoramax IGN, métadonnées des séquences publiques',LIC)
        for f in page['features']:
            prop=f['properties']
            if prop.get('license')!='etalab-2.0' or prop.get('pers:interior_orientation',{}).get('field_of_view')!=360:continue
            if 'view:azimuth' not in prop:continue
            source=prop.get('geovisio:producer')
            key=f['id']
            if not re.fullmatch('[a-f0-9-]{36}',key):continue
            pos=TRANS.transform(*f['geometry']['coordinates'][:2])
            catalog[key]=dict(pos=list(pos),date=prop['datetime'],producer=source,seq=f['collection'],
                az=prop['view:azimuth'],err=prop.get('quality:horizontal_accuracy'),
                res=prop['pers:interior_orientation']['sensor_array_dimensions'],
                updated=prop.get('updated'),id=key,url=f['assets']['hd']['href'])
        if fetch:time.sleep(.4)
    if not catalog:raise ValueError('Aucune vue trouvée')
    (PHOTO/'catalogue.json').write_text(json.dumps(catalog,ensure_ascii=False),encoding='utf-8')
    return catalog

def catalogue():
    return json.loads((PHOTO/'catalogue.json').read_bytes())

def photo(key,quality='sd',fetch=False):
    rows=catalogue()
    r=rows[key]
    assert re.fullmatch('[a-f0-9-]{36}',key)
    if quality not in ('sd','hd','thumb'):raise ValueError(quality)
    path=PHOTO/quality/(key+'.jpg')
    if not path.exists():
        if not fetch:raise FileNotFoundError(path)
        path.parent.mkdir(parents=True,exist_ok=True)
        url=PANORAMAX+'pictures/'+key+'/'+quality+'.jpg'
        if r['url']!=url.replace('/'+quality+'.jpg','/hd.jpg'):raise ValueError('Non-IGN resource')
        print('Relevé',key,quality,r['producer'],r['date'][:10],flush=True)
        with requests.get(url,timeout=(8,70),stream=True) as resp:
            resp.raise_for_status()
            target=path.with_suffix('.partial')
            with target.open('wb') as out:
                for chunk in resp.iter_content(64*1024):
                    if out.tell()+len(chunk)>48*1024**2:raise ValueError('Taille inattendue')
                    out.write(chunk)
            with target.open('rb') as f:
                if f.read(2)!=b'\xff\xd8':raise ValueError('Not JPEG')
            target.replace(path)
        record(path,url,'Panoramax IGN / '+r['producer'],LIC,captured=r['date'],updated=r['updated'],collection=r['seq'])
        time.sleep(.65)
    pixels=cv2.imread(str(path))
    if pixels is None:raise ValueError(path)
    return pixels

def summarise(rows):
    by=Counter(r['seq'] for r in rows.values() if AXIS.distance(sh.Point(r['pos']))<24)
    for k,n in by.most_common():
        rs=[r for r in rows.values() if r['seq']==k and AXIS.distance(sh.Point(r['pos']))<24]
        if n<3:continue
        pos=np.asarray([r['pos'] for r in rs])-ORIGIN
        az=np.asarray([r['az'] for r in rs])
        r=rs[0]
        print(k[:7],f"{r['producer']:18}",r['date'][:10],r['res'][0],r['err'],n,'bbox', np.rint(pos.min(axis=0)).astype(int), np.rint(pos.max(axis=0)).astype(int),'az',int(np.median(az)))

def depth_plane(wall,pixels,camera,pose=None,margin=1.,ppm=20):
    """Project a calibrated equirectangular view onto a vertical facade reference plane.
    X moves right, Y moves down. Pose [x,y,z,offset yaw deg,pitch deg,roll deg].
    """
    from scipy.spatial.transform import Rotation
    l=wall['length']; h=wall['top']-wall['base']
    wi,he=round(ppm*(l+2*margin)),round(ppm*(h+2*margin))
    x=(np.arange(wi)+.5)/ppm-margin
    z=wall['top']+margin-(np.arange(he)+.5)/ppm
    if pose is None:pose=[*camera['pos'],wall['base']+2.55,0,0,0]
    ex,ny,elev,dyaw,pitch,roll=pose
    pts=wall['left']+x[:,None]*wall['u']-[ex,ny]
    xyz=np.empty((he,wi,3)); xyz[:,:,:2]=pts; xyz[:,:,2]=(z-elev)[:,None]
    basis=Rotation.from_euler('ZXY',[1.32-camera['az']-dyaw,pitch,roll],degrees=True).as_matrix()
    local=xyz@basis
    hcam,wcam=pixels.shape[:2]
    u=((np.arctan2(local[:,:,0],local[:,:,1])/(2*np.pi)+.5)*wcam-.5).astype('f')
    v=((.5-np.arctan2(local[:,:,2],np.hypot(local[:,:,0],local[:,:,1]))/np.pi)*hcam-.5).astype('f')
    return cv2.remap(pixels,u,v,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fetch',action='store_true')
    a=p.parse_args()
    summarise(gather(a.fetch))
