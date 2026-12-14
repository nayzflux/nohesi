"""Fetch only the 8 appearance sheets for the two Fourvière structures."""
import re
import struct
import zlib
from pathlib import Path
from facade_common import CITYGML
from survey_textures import Stream, url

district = 'LYON_5EME_2018'
sites = ['09_PASSERELLE_4_VENTS','63_TOUR_METALLIQUE']


def fetch():
    requested = set()
    for site in sites:
        path = CITYGML/district/(site+'.gml')
        for ref in re.findall(r'<app:imageURI>([^<]+)</app:imageURI>',path.read_text('utf8')):
            if not re.fullmatch(site+r'_Appearance/[0-9A-Za-z_]+\.(jpg|png)',ref):
                raise ValueError(f'Unexpected image reference in {site}')
            requested.add(ref)
    root = CITYGML/'appearance'/district
    pending = {n for n in requested if not (root/n).is_file()}
    if not pending:
        return
    stream = Stream(url+district+'.zip')
    with stream.response:
        while pending:
            header = stream.read(30)
            if header[:4]!=b'PK\x03\x04':
                break
            flag,method,_,_,crc,size,_,n,m = struct.unpack('<HHHHIIIHH',header[6:])
            path = Path(stream.read(n).decode('cp437').replace('\\','/'))
            stream.skip(m)
            rel = path.parent.name+'/'+path.name
            if flag&8 or method!=0:
                raise ValueError('Unsupported archive layout '+rel)
            if rel not in pending:
                stream.skip(size)
                continue
            if size > 96*1024*1024:
                raise ValueError('Oversize texture '+rel)
            content = stream.read(size)
            if len(content)!=size or zlib.crc32(content)!=crc:
                raise IOError('Corrupt image '+rel)
            dest = root/rel
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(content)
            pending.remove(rel)
            print(rel, size, 'bytes, archive offset',stream.count>>20,'MiB',flush=True)
    if pending:
        raise IOError(f'Missing sheets {pending}')


if __name__=='__main__':
    fetch()
