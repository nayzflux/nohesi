"""Extraire le survol RVB à 40 cm du COG Grand Lyon sans télécharger l'image à 5 cm.

Ce lecteur est volontairement lié au BigTIFF little-endian 2023 et à son ETag.
Les blocs JPEG, leurs masques et les aperçus suivants restent bit pour bit d'origine.
"""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import shutil
import struct
import time

import numpy as np
import rasterio as rio
import requests
from archives_ign import check,signatures

ROOT = Path(__file__).resolve().parents[2]
STORE = ROOT / 'Donnees' / 'terrain'
OUTPUT = STORE / 'Ortho2023_CC46_40cm.tif'
URL = ('https://data.grandlyon.com/files/grandlyon/imagerie/ortho2023/ortho/'
       'tiff/Vue_ensemble_5cm_CC46/Ortho2023_Dalle_unique_5cm_CC46.tiff')
SOURCE = 'https://www.data.gouv.fr/datasets/orthophotographie-2023-de-la-metropole-de-lyon'
ETAG = '"67d7e36e-a56017d3a"'
N = 44_392_611_130
CHUNK = 8*2**20

def fetch(session, start, end):
    """Intervalle demi-ouvert. Refuser toute réponse intégrale ou d'une autre date."""
    assert 0 < end-start <= CHUNK
    for attempt in range(4):
        try:
            headers = {'If-Match':ETAG, 'Accept-Encoding':'identity', 'Range':f'bytes={start}-{end-1}'}
            with session.get(URL, headers=headers, timeout=(15, 80), stream=True) as response:
                if response.status_code == 429:
                    raise RuntimeError('Débit limité. Réessayer plus tard. Retry-After='+str(response.headers.get('Retry-After')))
                response.raise_for_status()
                if (response.status_code != 206 or response.headers.get('ETag') != ETAG
                    or response.headers.get('Content-Range') != f'bytes {start}-{end-1}/{N}'
                    or int(response.headers['Content-Length']) != end-start):
                    raise ValueError('Objet ou plage HTTP différents du COG attendu.')
                block = response.content
                if len(block) != end-start:
                    raise requests.RequestException('Bloc incomplet')
                return block
        except requests.RequestException as exc:
            if attempt == 3 or (exc.response is not None and exc.response.status_code < 500):
                raise
            time.sleep(3*(2**attempt))

def ifds(data):
    """Énumérer les répertoires accessibles par leur pointeur suivant."""
    if data[:8] != b'II+\x00\x08\x00\x00\x00':
        raise ValueError('Format BigTIFF inconnu')
    pos = struct.unpack_from('<Q', data, 8)[0]
    seen = set()
    while pos:
        if pos in seen:
            raise ValueError('Cycle dans les IFD')
        seen.add(pos)
        nb = struct.unpack_from('<Q', data, pos)[0]
        tags = {}
        for j in range(nb):
            address = pos+8+20*j
            key, dtype, n, value = struct.unpack_from('<HHQQ', data, address)
            tags[key] = (address, dtype, n, value)
        link = pos+8+20*nb
        yield pos, link, tags
        pos = struct.unpack_from('<Q', data, link)[0]

def relocate(session):
    src = fetch(session, 0, 16384)
    levels = list(ifds(src))
    planes = [[e for e in levels if e[2][277][-1]==bands] for bands in [3,1]]
    rgb, mask = planes
    if len(rgb)!=12 or len(mask)!=12 or rgb[3][2][256][-1]!=73750 or rgb[3][2][257][-1]!=107500:
        raise ValueError('Pyramide COG inattendue.')
    # Début de la première table conservée. Les IFD et balises de géolocalisation la précèdent.
    first_ifd_end = rgb[0][2][324][-1]
    first_table = rgb[3][2][324][-1]
    shift = first_table-first_ifd_end
    prev_table = rgb[2][2][324][-1]
    count = rgb[2][2][324][-2]
    prev = np.frombuffer(fetch(session, prev_table, prev_table+8*count), '<u8')
    # Chaque tuile a un préfixe et un suffixe GDAL de 4 octets.
    next_data = int(prev[prev!=0].min())-4
    first_data = min(rgb[-1][2][324][-1],mask[-1][2][324][-1])-4
    if (first_ifd_end != 10320 or first_table != 61044720 or
        first_data != 62023440 or next_data != 696319356):
        raise ValueError('Ordre des tuiles COG inattendu')
    out = bytearray(src[:first_ifd_end]+fetch(session, first_table, first_data))
    # Les balises géodésiques sont uniquement dans l'IFD principal, que l'on conserve.
    # Remplacer ses balises de structure et compression par celles du survol.
    for plane in planes:
        primary, child = plane[0][2], plane[3][2]
        for tag in primary.keys() & child.keys() - {254}:
            address = primary[tag][0]
            replacement = child[tag][0]
            out[address:address+20] = src[replacement:replacement+20]
    struct.pack_into('<Q',out,mask[0][1],rgb[4][0])
    struct.pack_into('<Q',out,rgb[-1][1],mask[4][0])
    res_x,res_y,res_z = struct.unpack_from('<ddd',src,rgb[0][2][33550][-1])
    if not (abs(res_x-.05)<1e-10 and abs(res_y-.05)<1e-10):
        raise ValueError('Résolution inattendue')
    struct.pack_into('<ddd',out,rgb[0][2][33550][-1],8*res_x,8*res_y,res_z)
    # La nouvelle arborescence ignore les IFD de 5, 10 et 20 cm.
    for _,_,tags in ifds(out):
        for tag in (324,325):
            address, typ, n, ptr = tags[tag]
            if n==1 and tag==325:
                continue  # taille inline, et non pointeur
            if tag==324 and typ!=16:
                raise ValueError('Adresses de tuiles sur 64 bits attendues.')
            struct.pack_into('<Q',out,address+12,ptr-shift)
            if tag==324 and n>1:
                table = np.frombuffer(out,dtype='<u8',count=n,offset=ptr-shift)
                valid = table>0
                if not ((table[valid]>=first_data+4).all() and (table[valid]<next_data).all()):
                    raise ValueError('Tuile absente de la plage de données.')
                table[valid] -= shift
    return bytes(out), first_data, next_data

def validate(path):
    with rio.open(path) as ds:
        if (ds.crs.to_epsg()!=3946 or ds.shape!=(107500,73750) or ds.count!=3 or
            not np.allclose(ds.res,(.4,.4)) or len(ds.overviews(1))!=8 or
            not np.allclose(ds.bounds,(1831000,5152000,1860500,5195000),atol=.01,rtol=0)):
            raise ValueError('Géoréférencement de l’orthophoto invalide.')
        thumb=ds.read(out_shape=(3,640,440),masked=True)
        if thumb.count()<thumb.size*.25 or thumb.std()<10:
            raise ValueError('Aperçu sans contenu')
        sample=ds.read(window=rio.windows.Window(26000,52000,1024,1024),masked=True)
        if sample.count()<sample.size*.50 or sample.std()<10:
            raise ValueError('Échantillon sans contenu')
        return dict(crs='EPSG:3946',width=ds.width,height=ds.height,
                    resolution_m=ds.res[0],overviews=ds.overviews(1),bbox=list(ds.bounds))

def checksum(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def acquire(online=False):
    STORE.mkdir(exist_ok=True,parents=True)
    metadata = OUTPUT.with_suffix('.json')
    if OUTPUT.exists():
        info = validate(OUTPUT)
        sig=check(OUTPUT)
        if metadata.exists() and json.loads(metadata.read_bytes())['sha256']!=sig['sha256']:
            raise ValueError('Empreinte de cache incorrecte.')
        return info
    if not online:
        raise FileNotFoundError('Utiliser --fetch pour récupérer le survol Grand Lyon.')
    if shutil.disk_usage(STORE).free < 15*2**30:
        raise OSError('Espace disque insuffisant')
    with requests.Session() as session:
        session.headers['User-Agent']='LyonMetropole3D/0.1 (independent geographical study)'
        header, first, end = relocate(session)
        target = OUTPUT.with_suffix('.partial')
        if not target.exists():
            target.write_bytes(header)
        with target.open('rb') as data:
            if data.read(len(header))!=header:
                raise ValueError('Cache partiel incohérent.')
        start = target.stat().st_size-len(header)+first
        if start<first or start>end:
            raise ValueError('Longueur de cache incorrecte')
        with target.open('ab') as stream:
            for current in range(start,end,CHUNK):
                fin=min(end,current+CHUNK)
                stream.write(fetch(session,current,fin))
                stream.flush()
                print(f'Survol 40 cm : {(fin-first)*1e-6:.1f} / {(end-first)*1e-6:.1f} Mo',flush=True)
        info = validate(target)
        info.update(source=SOURCE,url=URL,etag=ETAG,source_bytes=N,data_range=[first,end-1],
                    retrieved_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                    producer='Métropole de Lyon / CRAIG, GEOFIT, été 2023 et Mont Verdun septembre 2024',
                    license='Licence Ouverte 2.0',bytes=target.stat().st_size,sha256=checksum(target))
        if info['sha256']!=signatures()[OUTPUT.name]['sha256']:
            raise ValueError('Survol différent de la version de référence')
        metadata.write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
        target.replace(OUTPUT)
        return info

if __name__ == '__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--fetch',action='store_true')
    print(acquire(args.parse_args().fetch))
