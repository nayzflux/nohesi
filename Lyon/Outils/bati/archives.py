"""Accès partiel, contrôlé et réutilisable aux fichiers CityGML et aux atlas photographiques."""
from pathlib import Path
import argparse, io, json, os, re, struct, time, zipfile, zlib
import requests
from citydata import DATA,CACHE,atomic_json,atomic_bytes,record,catalog,locate

ARCHIVES=DATA/'inventaires'
PHOTOS=DATA/'photos'
JOURNAL=DATA/'plages.jsonl'
LIMIT=16_450_000_000
FIRST=[f'69383AL{i}' for i in range(72,79)]+[f'69387AB{i}' for i in (1,2,3,4,6,7,8,9)]
HTTP=requests.Session()
HTTP.headers.update({'Accept-Encoding':'identity','User-Agent':'LyonCityModel/1.0 (public data, selected CityGML surfaces)'})

def total_read():
    return sum(json.loads(s)['bytes'] for p in (DATA/'transferts.jsonl',JOURNAL) if p.exists() for s in p.read_bytes().splitlines())

def read_chunk(url,bounds,etag=None):
    if not url.startswith('https://data.grandlyon.com/files/grandlyon/imagerie/2018/maquette/'):raise ValueError(url)
    headers={'Range':'bytes='+bounds}
    if etag:headers['If-Match']=etag
    for attempt in range(4):
        try:
            time.sleep(.40)
            with HTTP.get(url,headers=headers,stream=True,timeout=(15,100)) as response:
                if response.status_code==429:
                    raise RuntimeError(f'Quota HTTP 429, reprendre ultérieurement {url}')
                response.raise_for_status()
                if response.status_code!=206: raise RuntimeError('Le serveur ne fournit pas la plage demandée')
                m=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',response.headers.get('Content-Range',''))
                if not m:raise ValueError('Plage absente')
                a,b,size=map(int,m.groups())
                if (bounds[0]!='-' and bounds!=f'{a}-{b}') or b-a+1>32_000_000:raise ValueError(bounds)
                new_tag=response.headers.get('ETag')
                if etag and new_tag!=etag:raise ValueError('ETag modifié')
                if total_read()+b-a+1>LIMIT:raise OverflowError('Limite de téléchargement globale atteinte')
                with JOURNAL.open('a',encoding='utf-8') as f:
                    f.write(json.dumps(dict(url=url,range=bounds,bytes=b-a+1))+'\n')
                data=response.content
                if len(data)!=b-a+1:raise IOError('Plage tronquée')
                return data,a,size,new_tag
        except (OSError,requests.RequestException):
            if attempt==3:raise
            time.sleep(2**(attempt+1))

class DirectoryReader(io.RawIOBase):
    def __init__(self,url):
        self.url=url
        self.buf,self.start,self.size,self.etag=read_chunk(url,'-1048576')
        self.pos=0
    def tell(self):return self.pos
    def seekable(self):return True
    def seek(self,offset,whence=0):
        self.pos=[0,self.pos,self.size][whence]+offset
        if self.pos<0:raise OSError('Offset négatif')
        return self.pos
    def read(self,n=-1):
        a=self.pos
        b=self.size if n<0 else min(self.size,a+n)
        if b<=a:return b''
        if a<self.start:
            data=read_chunk(self.url,f'{a}-{b-1}',self.etag)[0]
        else:
            data=self.buf[a-self.start:b-self.start]
        self.pos=b
        return data

def inventory(uid,fetch):
    path=ARCHIVES/(uid+'.json')
    if not path.exists():
        if not fetch:raise FileNotFoundError(path)
        q=catalog()[uid]
        url=q['lien_citygml'].replace('//download.','//')
        f=DirectoryReader(url)
        with zipfile.ZipFile(f,'r') as z:
            files=[dict(name=i.filename,offset=i.header_offset,size=i.file_size,packed=i.compress_size,crc=i.CRC,method=i.compress_type)
                    for i in z.infolist() if i.filename.lower().endswith(('.jpg','.gml','.jpeg'))]
        ARCHIVES.mkdir(exist_ok=True,parents=True)
        atomic_json(path,dict(url=url,etr=f.etag,size=f.size,files=files))
    return json.loads(path.read_bytes())

def photo_entries(db):
    return {Path(f['name']).stem:f for f in db['files'] if '_BATI_2018_appearance/' in f['name'] and f['name'].lower().endswith('.jpg')}

def groups(items,maximum=16000000,gap=25000):
    pending=[]
    start=end=0
    for item in sorted(items,key=lambda q:q['offset']):
        a=item['offset']
        b=a+item['packed']+1024
        if pending and (a-end>gap or b-start>maximum):
            yield start,end,pending
            pending=[]
        if not pending:start=a
        end=b
        pending.append(item)
    if pending:yield start,end,pending

def fetch_members(uid,db,items):
    id_for=lambda item:Path(item['name']).stem
    q=catalog()[uid]
    def path_for(item):
        if item['name'].endswith('.gml'):return DATA/q['file']
        name=id_for(item)
        if not re.fullmatch(r'[A-Za-z0-9_-]+',name):raise ValueError('Nom d’atlas inattendu '+name)
        return PHOTOS/uid/(name+'.jpg')
    missing=[i for i in items if not path_for(i).exists() or path_for(i).stat().st_size!=i['size']]
    for a,b,group in groups(missing):
        b=min(b,db['size'])
        chunks=[]
        while a+sum(map(len,chunks))<b:
            x=a+sum(map(len,chunks))
            y=min(x+16000000,b)
            chunks.append(read_chunk(db['url'],f'{x}-{y-1}',db['etr'])[0])
        block=b''.join(chunks)
        for item in group:
            start=item['offset']-a
            sig,vs,flags,method,tm,day,crc,size,uncomp,n,e=struct.unpack_from('<4s5H3I2H',block,start)
            if sig!=b'PK\x03\x04' or method!=0 or flags&1 or item['size']!=item['packed']:raise ValueError(item)
            pos=start+30+n+e
            data=block[pos:pos+item['size']]
            if len(data)!=item['size'] or zlib.crc32(data)!=item['crc']:raise ValueError('CRC invalide '+str(item))
            path=path_for(item)
            path.parent.mkdir(exist_ok=True,parents=True)
            atomic_bytes(path,data)
            if path.suffix=='.gml':
                record(path,q['lien_citygml'],direct_url=db['url'],member=item['name'],crc32=hex(item['crc']))
        print(uid,'+',len(group),'éléments,',len(block),'octets',flush=True)

def acquire_photos(names,fetch):
    for uid in sorted({s[:5] for s in names}):
        db=inventory(uid,fetch)
        photos=photo_entries(db)
        wanted=sorted(s for s in names if s.startswith(uid))
        print(uid,'catalogue',len(photos),'atlas',round(sum(f['size'] for f in photos.values())/1e6,1),'Mo, demandés',len(wanted),'absents',set(wanted)-set(photos),flush=True)
        items=[photos[k] for k in wanted if k in photos]
        if fetch:fetch_members(uid,db,items)
    print('Total téléchargé',round(total_read()/1e9,3),'Go',flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--fetch',action='store_true')
    a.add_argument('--catalogue',nargs='+')
    a.add_argument('--bati',nargs='+')
    a.add_argument('--photos',nargs='*')
    args=a.parse_args()
    if args.catalogue:
        for uid in args.catalogue:
            db=inventory(uid,args.fetch)
            print(uid,[(f['name'],f['size']) for f in db['files'] if f['name'].endswith('.gml')][:12])
            print('Photos',len(photo_entries(db)),sum(f['size'] for f in photo_entries(db).values()),flush=True)
    if args.bati:
        for uid in args.bati:
            db=inventory(uid,args.fetch)
            choices=[f for f in db['files'] if f['name'].upper().endswith('_BATI_2018.GML')]
            if len(choices)!=1:raise ValueError(choices)
            if args.fetch:fetch_members(uid,db,choices)
    if args.photos is not None:acquire_photos(args.photos or FIRST,args.fetch)

