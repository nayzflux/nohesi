"""Conserve les licences, la version des métadonnées et les liens publics exacts."""
from acquire import get,DATA,LIC
import datetime,json,time
from pathlib import Path

SLUGS=['ponts-de-la-metropole-de-lyon','pcrs-de-la-metropole-de-lyon-limite-de-voirie',
       'nuage-de-points-lidar-2023-de-la-metropole-de-lyon',
       'dalles-dorthophotographie-2023-de-la-metropole-de-lyon']

def run():
    report=[]
    for tag in SLUGS:
        url='https://www.data.gouv.fr/api/1/datasets/'+tag+'/'
        data=json.loads(get(url))
        entry={k:data[k] for k in ['title','page','license','id','last_modified','extras'] if k in data}
        entry['publisher']=data.get('organization',{}).get('name')
        entry['url']=url
        entry['checked']=datetime.datetime.now(datetime.UTC).isoformat()
        if entry['license']=='lov2':entry['licence_link']=LIC
        print(tag,entry.get('publisher'),entry.get('license'))
        report.append(entry)
        time.sleep(.65)
    DATA.mkdir(parents=True,exist_ok=True)
    (DATA/'catalogue.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')

if __name__=='__main__':run()
