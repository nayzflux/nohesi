"""Notices publiques du catalogue Data Grand Lyon associé aux couches WFS."""
from acquisition import *
import xml.etree.ElementTree as ET
SEARCH='https://data.grandlyon.com/fr/indexer/elastic/_search/'
CAP=WFS+'?service=WFS&version=2.0.0&request=GetCapabilities'

def catalogue(path):
    if not path.exists():
        r=requests.get(CAP,timeout=60)
        r.raise_for_status()
        save(path,r.content)
    root=ET.parse(path)
    items={}
    for feature in root.iter():
        if not feature.tag.endswith('FeatureType'):continue
        row={f.tag.split('}')[-1]:f.text for f in feature}
        layer=(row.get('Name') or '.').split('.')[-1]
        if layer not in LAYERS:continue
        urls=[next(iter(f.attrib.values())) for f in feature if f.tag.endswith('MetadataURL') and f.attrib]
        url=next((u for u in urls if '/jeux-de-donnees/' in u),None)
        uuid=next((u.split('/')[-1] for u in urls if '/metadata/' in u),None)
        items[layer]={'title':row['Title'],'wfs':row['Name'],'url':url,'uuid':uuid,'slug':url.rstrip('/').split('/')[-1] if url else None}
    return items

def notices():
    items=catalogue(DATA/'cap.xml')
    req={'size':len(items),'query':{'terms':{'slug.keyword':[q['slug'] for q in items.values() if q['slug']]}},
         'collapse':{'field':'uuid.keyword'},'_source':['metadata-fr','slug','uuid','last_update']}
    response=requests.post(SEARCH,json=req,timeout=45)
    response.raise_for_status()
    hits=response.json()['hits']['hits']
    for hit in hits:
        src=hit['_source']
        for k,it in items.items():
            if src.get('slug')!=it['slug']:continue
            meta=src['metadata-fr']
            it.update(license=meta.get('license'),date=src.get('last_update'),
                      production=meta.get('orgName'),conditions=meta.get('useLimitation'))
            print(k,it.get('license'),it.get('date'))
    # Les anciens jeux FPC ont été archivés le 15/01/2026 sur data.gouv.fr.
    # Leur identifiant national reste résolu, avec la licence et le producteur.
    import unicodedata
    for k,it in items.items():
        if it.get('license'):continue
        txt=unicodedata.normalize('NFKD',it['title']).replace("'","").encode('ascii','ignore').decode('ascii').lower()
        slug=re.sub('[^0-9a-z]+','-',txt)
        url='https://www.data.gouv.fr/api/1/datasets/'+slug+'/'
        dst=DATA/(k+'.metadata.json')
        if not dst.exists():
            reply=requests.get(url,timeout=25)
            reply.raise_for_status()
            save(dst,reply.content)
        national=json.loads(dst.read_bytes())
        if national['slug']!=slug:raise ValueError('Notice nationale incohérente')
        it.update(license=national['license'],archive=national['archived'],date=national['last_modified'],
                  production=national['organization']['name'],national=url,
                  sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
        print(k,it['license'],it['date'])
    report={'source':CAP,'catalogue':SEARCH,'request':req,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'items':items}
    save(DATA/'notices.json',json.dumps(report,indent=2,ensure_ascii=False).encode())
if __name__=='__main__':notices()

