"""Transfer botanical records by exact survey ID and packed trunk position."""
import base64
from collections import Counter, defaultdict
import json
from pathlib import Path
import zlib

from canopy_sources import CACHE, inventory


def main():
    raw=Path('src/map/tiles.js').read_text(encoding='utf8')
    trunks=Counter()
    for data in json.loads(raw.split('export default ')[1]).values():
        points=json.loads(zlib.decompress(base64.b64decode(data)))[5]
        for kind,x,z,h,*_ in points:
            if kind=='tree' and isinstance(h,(float,int)):
                trunks[x,z]+=1
    src=json.loads(Path('.geo/trees.json').read_bytes())['features']
    existing={f['id']:f for f in src}
    # The game's decimal-metre rounding is Python's round, including
    # tie-to-even. Do not assign new records to unrelated nearby trees.
    forms={'Libre':1,'Semi-Libre':2,'Maintien en volume réduit':3}
    locations={'Trottoir ou domaine piétonnier':1,'Lieu de stationnement':2,
               'Espace vert':3,'Accotement ou noues':4,'TPC ou rond-point':5}
    jobs=defaultdict(list)
    stats=Counter()
    for rec in inventory():
        f=existing.get(rec['id'])
        if not f or f['geometry']['coordinates']!=rec['geometry']['coordinates']:
            stats['unmatched']+=1
            continue
        props=rec['properties']
        genus=props['genre']
        if (not genus or genus in ('Emplacement libre','Souche','Non défini') or
                not props['hauteurtotale_m'] or props['architecture']=='Sans arbre'):
            stats['vacantOrUnknown']+=1
            continue
        lon,lat=f['geometry']['coordinates']
        x=round((lon-4.83365)*77800*10)
        z=round((45.7578-lat)*111140*10)
        if not trunks[x,z]:
            stats['absent']+=1
            continue
        taxon=(genus,props['espece'] or '',props['variete'] or '')
        bole=min(15,max(0,round(props['hauteurfut_m'] or 0)))
        form=forms.get(props['architecture'],0)
        setting=locations.get(props['localisation'],0)
        jobs[x,z].append((taxon,bole,form,setting))

    codes={}
    tiles=defaultdict(bytearray)
    counts=Counter()
    for (x,z),records in sorted(jobs.items()):
        if trunks[x,z]!=1 or len(records)!=1:
            stats['ambiguous']+=1
            continue
        taxon,bole,form,setting=records[0]
        code=codes.setdefault(taxon,len(codes))
        if code>=1024:
            raise ValueError('Too many distinct botanical labels')
        counts[taxon[0]]+=1
        i,j=x//2400,z//2400
        position=(x-2400*i)|((z-2400*j)<<12)
        flags=code|(bole<<10)|(form<<14)|(setting<<16)
        tiles[i*1000+j]+=position.to_bytes(3,'little')+flags.to_bytes(3,'little')
        stats['genus']+=1
        stats['species']+=int(bool(taxon[1]))
        stats['cultivar']+=int(bool(taxon[2]))
        stats['bole']+=int(bool(bole))
    if stats['genus']<40000 or stats['unmatched']>len(src)*.05:
        raise ValueError('Inventory and trunk cache no longer agree')
    packed={key:base64.b64encode(val).decode() for key,val in sorted(tiles.items())}
    header='// Métropole de Lyon · abrarbre · Licence Ouverte 2.0 · scripts/geo/canopy_species.py\n'
    labels=json.dumps(list(codes),ensure_ascii=False,separators=(',',':'))
    content=header+'export const taxa='+labels+'\nexport default '+json.dumps(packed,separators=(',\n',':'))+'\n'
    Path('src/map/canopy-species.js').write_text(content,encoding='utf8',newline='\n')
    report=dict(stats,labels=len(codes),genera=len(counts),tiles=len(tiles),bytes=len(content.encode()),
                gzip=len(zlib.compress(content.encode(),9,wbits=31)))
    print(report,counts.most_common(10))
    report['inventory']=dict(counts)
    (CACHE/'species-report.json').write_text(json.dumps(report,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
