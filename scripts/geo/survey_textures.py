"""Fetch only the municipal BATI texture sheets cited by local CityGML.

Read each district ZIP sequentially, discarding TIN, repeated GML, etc.
Only city-owned open-data sheets are processed. No Google imagery is cached.
"""
import re
import struct
import sys
import time
import zlib
from pathlib import Path
from facade_common import CITYGML, city_part
from fetch_citygml import Stream

districts=['1ER','2EME','3EME','4EME','5EME','6EME','7EME','8EME','9EME']
url='https://download.data.grandlyon.com/files/grandlyon/imagerie/2018/maquette/'


def fetch(area, sheets=None):
    name=city_part(area)
    district=name+'_2018'
    source=CITYGML/district/(name+'_BATI_2018.gml')
    folder=CITYGML/'appearance'/district
    folder.mkdir(parents=True,exist_ok=True)
    names=set(re.findall(rb'<app:imageURI>[^<]+/([^/<]+\.jpg)</app:imageURI>',source.read_bytes()))
    pending={k.decode() for k in names if not (folder/k.decode()).is_file()
             and (sheets is None or k.decode() in sheets)}
    if not pending:
        return
    print(district,len(pending),'texture sheets requested',flush=True)
    started=time.monotonic()
    stream=Stream(url+district+'.zip')
    count=0
    with stream.response:
        while pending:
            header=stream.read(30)
            if header[:4]!=b'PK\x03\x04':
                break
            flag,method,_,_,crc,size,_,n,m=struct.unpack('<HHHHIIIHH',header[6:])
            name=Path(stream.read(n).decode('cp437')).name
            stream.skip(m)
            if flag&8 or method!=0:
                raise ValueError('Unsupported archive layout '+name)
            if name in pending and re.fullmatch(r'[a-zA-Z0-9._-]+\.jpg',name):
                if size>128*1024*1024:
                    raise ValueError('Oversize texture '+name)
                content=stream.read(size)
                if len(content)!=size or zlib.crc32(content)!=crc or content[:2]!=b'\xff\xd8':
                    raise IOError('Invalid JPG '+name)
                tmp=folder/(name+'.part')
                tmp.write_bytes(content)
                tmp.rename(folder/name)
                pending.remove(name)
                count+=1
                if count%250==0:
                    print(area,count,'sheets',stream.count>>20,'MiB',round(time.monotonic()-started),'s',flush=True)
            else:
                stream.skip(size)
            if name.endswith('.jpg') and '_TIN_' in name:
                break
    print(district,len(names)-len(pending),'stored,',len(pending),'missing,',stream.count>>20,'MiB streamed',flush=True)
    if pending:
        print('Missing examples',sorted(pending)[:3],flush=True)


if __name__=='__main__':
    errors=[]
    for district in sys.argv[1:] or districts:
        for attempt in range(2):
            try:
                fetch(district)
                break
            except Exception as error:
                print(district,str(error),flush=True)
                if attempt:
                    errors.append(district)
                else:
                    time.sleep(3)
    if errors:
        raise RuntimeError(errors)
