"""Extract only requested internal overviews of the public MNS 2023 COG.

Keep original Deflate tiles. Only the GeoTIFF directory is reindexed in a
standalone BigTIFF, with pixel scale and tie point adjusted to the overview.
No full-resolution download, incomplete TIFF cache or network-backed GDAL.
"""
import argparse,hashlib,struct,time
from pathlib import Path
import numpy as np
import requests,rasterio
from sources import save_json,load
from territoire_sources import OUT,LAYERS
URL='https://data.grandlyon.com/files/grandlyon/imagerie/mnt2023/relief/MNS2023_Altitude_50cm.tif'
ETAG='"6899d89d-18833207a"'
TOTAL=6580019322
HEADER=325001
LIMIT=1_405_000_000  # 95 MB margin for probes and failed network requests
CHUNK=32*1024**2
def block(session,start,end):
    headers={'Accept-Encoding':'identity','If-Match':ETAG,'Range':f'bytes={start}-{end-1}'}
    with session.get(URL,headers=headers,stream=True,timeout=(15,105)) as response:
        if (response.status_code!=206 or response.headers.get('ETag')!=ETAG or
            response.headers.get('Content-Range')!=f'bytes {start}-{end-1}/{TOTAL}'):
            raise RuntimeError(f'MNS source changed or HTTP range unsupported: {response.status_code}')
        blob=response.content
        if len(blob)!=end-start:raise ValueError('MNS range length')
        return blob
def ifd(header,at):
    n=struct.unpack_from('<Q',header,at)[0]
    items={}
    for i in range(n):
        pos=at+8+20*i
        key,typ,count,value=struct.unpack_from('<HHQQ',header,pos)
        items[key]=(typ,count,value,pos)
    off=at+8+20*n
    return items,off,struct.unpack_from('<Q',header,off)[0]
def extract_header(source,centre):
    if source[:4]!=b'II+\x00':raise ValueError('BigTIFF little-endian required')
    root=struct.unpack_from('<Q',source,8)[0]
    main,end,second=ifd(source,root)
    overview,_,fourth=ifd(source,second)
    if not centre:overview,_,_=ifd(source,fourth)
    assert (main[256][2],main[257][2])==(59456,86469)
    assert main[324][0]==overview[324][0]==16 and main[325][0]==overview[325][0]==4
    for key in (258,259,262,277,284,317,322,323,339):assert main[key][:3]==overview[key][:3]
    height=overview[257][2];width=overview[256][2]
    dx=.5*main[256][2]/width
    dy=.5*main[257][2]/height
    cols=(width+511)//512;rows=(height+511)//512
    a,b=(24,48) if centre else (0,rows)
    n=overview[324][1];assert n==cols*rows
    offsets=np.frombuffer(source,dtype='<u8',offset=overview[324][2],count=n)[a*cols:b*cols]
    counts=np.frombuffer(source,dtype='<u4',offset=overview[325][2],count=n)[a*cols:b*cols]
    assert np.all(np.diff(offsets)==counts[:-1]+8)
    start=int(offsets[0])-4
    stop=int(offsets[-1])+int(counts[-1])+4
    new_height=min(height,b*512)-a*512
    header=bytearray(source[:second])
    header[16:root]=bytes(root-16)
    struct.pack_into('<Q',header,end,0)
    struct.pack_into('<Q',header,main[256][3]+12,width)
    struct.pack_into('<Q',header,main[257][3]+12,new_height)
    struct.pack_into('<ddd',header,main[33550][2],dx,dy,0.)
    xyz=struct.unpack_from('<dddddd',source,main[33922][2])
    struct.pack_into('<dddddd',header,main[33922][2],0.,0.,0.,xyz[3],xyz[4]-a*512*dy,0.)
    offsets_start=(len(header)+7)//8*8
    counts_start=offsets_start+len(offsets)*8
    payload=(counts_start+len(counts)*4+7)//8*8
    struct.pack_into('<QQ',header,main[324][3]+4,len(offsets),offsets_start)
    struct.pack_into('<QQ',header,main[325][3]+4,len(counts),counts_start)
    header.extend(bytes(offsets_start-len(header)))
    header.extend((offsets-np.uint64(start)+np.uint64(payload)).astype('<u8').tobytes())
    header.extend(counts.tobytes())
    header.extend(bytes(payload-len(header)))
    return bytes(header),start,stop,(new_height,width)
def acquire(online=False,centre=False):
    OUT.mkdir(exist_ok=True,parents=True)
    name='mns_1m_centre' if centre else 'mns_2m'
    dest=OUT/(name+'.tif')
    meta=dest.with_suffix('.json')
    if dest.exists() and meta.exists():
        info=load(meta)
        with dest.open('rb') as f:assert info['sha256']==hashlib.file_digest(f,'sha256').hexdigest()
        print(name,'verified',info['bytes'])
        return
    if not online:raise SystemExit('Missing MNS overview. Run with --fetch.')
    with requests.Session() as session:
        raw_header=block(session,0,HEADER)
        header,start,stop,shape=extract_header(raw_header,centre)
        # 2 m data fit even if all WFS pages still have to be fetched.
        # 1 m data require all WFS pages and the 2 m raster accounted for.
        if centre:
            total=sum(load(OUT/(k+'.json'))['transferred_bytes'] for k in LAYERS)
            total+=load(OUT/'mns_2m.json')['transferred_bytes']
            if total+HEADER+stop-start>LIMIT:raise SystemExit('Requested overview would exceed download budget')
        temp=dest.with_suffix('.part')
        if not temp.exists():temp.write_bytes(header)
        with temp.open('rb') as f:assert f.read(len(header))==header
        p=start+temp.stat().st_size-len(header)
        if p<start or p>stop:raise ValueError('Wrong partial overview length')
        with temp.open('ab') as stream:
            while p<stop:
                end=min(stop,p+CHUNK)
                piece=block(session,p,end);stream.write(piece)
                p=end
                print(name,round((p-start)/1e6,1),'/',round((stop-start)/1e6,1),'MB',flush=True)
                time.sleep(.2)
        assert temp.stat().st_size==len(header)+stop-start
        with rasterio.open(temp) as src:
            assert src.crs.to_epsg()==3946 and src.shape==shape and src.dtypes==('float32',)
            bounds=tuple(src.bounds)
            central=src.read(1,window=((shape[0]//2-128,shape[0]//2+128),(shape[1]//2-128,shape[1]//2+128)))
            assert np.isfinite(central).all() and (central>120).any()
        with temp.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
        temp.replace(dest)
        save_json(meta,dict(source='https://www.data.gouv.fr/datasets/modele-numerique-de-surface-2023-de-la-metropole-de-lyon',
            url=URL,etag=ETAG,producer='Métropole de Lyon',updated='2025-08-11',licence='Licence Ouverte 2.0',
            source_bytes=TOTAL,transferred_bytes=stop-start+HEADER,source_block_range=[start,stop],
            bytes=dest.stat().st_size,shape=shape,bounds=bounds,crs='EPSG:3946',vertical='NGF IGN69',sha256=sha),2)
        print(dest,shape,bounds)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fetch',action='store_true')
    p.add_argument('--centre',action='store_true')
    args=p.parse_args()
    acquire(args.fetch,args.centre)

