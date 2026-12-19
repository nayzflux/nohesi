"""Index local des fils d'eau PCRS, indépendamment du quadrillage de terrain.

Le GeoJSON d'origine reste intact. Le cache d'index utilise le millimètre,
les codes de qualité et le millésime de levé, à côté de l'identifiant source.
"""
from __future__ import annotations
from maillage import *
from collecter import FOLDER,digest
from collections import Counter
import gzip
import argparse
import time

SCALE=1000.
MISSING=-2_000_000_000
RECORD=np.dtype([('ab','<i4',(2,3)),('gid','<i4'),('annee','<i2'),('xy','u1'),('z','u1')])


def toint(value):
    if value is not None and str(value).isdigit():
        return min(255,int(value))
    return 255


def records(data,totals):
    raw=json.loads(data)
    props=[f['properties'] for f in raw['features']]
    totals['objets']+=len(props)
    fields=np.array([[a['gid'],int((a.get('dateleve') or '0000')[:4]),toint(a.get('idprecisionplanimetrique')),
                      toint(a.get('idprecisionaltimetrique'))] for a in props],dtype='int32')
    try:
        geom=sh.get_parts(sh.from_geojson(data))
    except sh.errors.GEOSException:
        # Certains anciens relevés ont une géométrie nulle ou une ligne
        # incomplète. Les conserver dans la source, les ignorer dans l'index.
        entries=[json.dumps(f['geometry'],separators=(',',':')) if f.get('geometry') else None
                 for f in raw['features']]
        geom=sh.from_geojson(entries,on_invalid='ignore')
        totals['geometries_vides']+=int(sh.is_missing(geom).sum())
    assert len(geom)==len(props)
    lines,i=sh.get_parts(geom,return_index=True)
    p,k=sh.get_coordinates(lines,include_z=True,return_index=True)
    take=k[1:]==k[:-1]
    a,b,id0=p[:-1][take],p[1:][take],i[k[:-1][take]]
    length=np.linalg.norm(b[:,:2]-a[:,:2],axis=1)
    totals['segments_bruts']+=len(a)
    geographic=((np.abs(a[:,:2]-O)<[30000.,33000.]).all(axis=1)&
                (np.abs(b[:,:2]-O)<[30000.,33000.]).all(axis=1)&
                np.isfinite(length))
    valid=geographic&(length>.023)&(length<450.)
    totals['anomalies_xy']+=int((~geographic|(length>=450.)).sum())
    totals['tres_courts']+=int((geographic&(length<=.023)).sum())
    a,b,id0,length=a[valid],b[valid],id0[valid],length[valid]
    totals['longueur_m']+=float(length.sum())
    z=((a[:,2]>100.)&(a[:,2]<850.)&(b[:,2]>100.)&(b[:,2]<850.)&
       (np.abs(a[:,2]-b[:,2]) < np.maximum(.60,.40*length)))
    totals['z_indisponible']+=int((~z).sum())
    # Les géométries dépourvues d'altitude peuvent servir pour la planimétrie.
    a[~z,2]=0.;b[~z,2]=0.
    # Segments de 15 m maximum pour simplifier la recherche par boîte de voisinage.
    count=np.ceil(length/15.).astype('int32')
    idx=np.repeat(np.arange(len(count)),count)
    pack=np.empty(len(idx),dtype=RECORD)
    t0=(np.arange(len(idx))-np.repeat(np.cumsum(count)-count,count))/count[idx]
    t1=t0+1./count[idx]
    a,b=a[idx],b[idx]
    ab=np.stack((a+t0[:,None]*(b-a),a+t1[:,None]*(b-a)),axis=1)
    pack['ab']=np.rint((ab-O3)*SCALE).astype('int32')
    pack['ab'][~z[idx],:,2]=MISSING
    pack['gid'],pack['annee'],pack['xy'],pack['z']=fields[id0[idx]].T
    return pack


def pages(pilote):
    if pilote:
        p=ROOT/'Donnees/voirie/limitevoiriepcrs.geojson'
        meta=json.loads(p.with_name('limitevoiriepcrs.meta.json').read_bytes())
        raw=p.read_bytes()
        if digest(raw)!=meta['sha256']:
            raise ValueError(p)
        yield raw
    else:
        metadata=json.loads((FOLDER/'index.json').read_bytes())
        if metadata['license']!='lov2':
            raise ValueError('Licence à confirmer')
        for page in metadata['pages']:
            path=FOLDER/f"page_{page['offset']:07d}.json.gz"
            blob=path.read_bytes()
            if digest(blob)!=page['sha256']:
                raise ValueError(path)
            yield gzip.decompress(blob)


def build(pilote=False):
    begin=time.monotonic()
    blocks=defaultdict(list)
    totals=Counter()
    for i,raw in enumerate(pages(pilote),1):
        packed=records(raw,totals)
        center=packed['ab'][:,:,:2].astype('int64').sum(axis=1)//2
        cell=center//500000
        codes=(cell[:,0]+200)*512+cell[:,1]+200
        order=np.argsort(codes,kind='stable')
        for pos in np.split(order,np.flatnonzero(np.diff(codes[order]))+1):
            if len(pos):
                x,y=cell[pos[0]]
                name=f'E{843000+x*500}_N{6519000+y*500}'
                blocks[name].append(packed[pos])
        if i%5==1:
            print(f'PCRS {i}, {totals["objets"]:,} objets, {len(blocks)} dalles, {time.monotonic()-begin:.1f} s',flush=True)
    folder=CACHE/('pcrs-pilote' if pilote else 'pcrs')
    folder.mkdir(exist_ok=True,parents=True)
    index={}
    for name in sorted(blocks):
        v=np.concatenate(blocks[name])
        path=folder/(name+'.npz')
        temp=path.with_suffix('.partial')
        with temp.open('wb') as out:
            np.savez_compressed(out,pcrs=v)
        temp.replace(path)
        index[name]={'n':len(v),'bytes':path.stat().st_size}
    totals['segments_indexes']=sum(d['n'] for d in index.values())
    totals['octets']=sum(d['bytes'] for d in index.values())
    totals['longueur_m']=round(totals['longueur_m'],3)
    json_out(folder/'index.json',dict(crs='EPSG:2154',height='NGF IGN69',origin=O3.tolist(),
                                     scale=SCALE,nodata_z=MISSING,totals=dict(totals),tiles=index))
    print(dict(totals),f'{time.monotonic()-begin:.1f} s',flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--pilote',action='store_true')
    build(ap.parse_args().pilote)

