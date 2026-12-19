"""Cotes complémentaires de bord de chaussée pour les ouvrages à vérifier."""
from collecte import D,save,WFS,METRO,bboxstr
from pathlib import Path
import argparse,json
PCRS='metropole-de-lyon:pub_pcrs.limitevoiriepcrs'
INFO='https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-limite-de-voirie'
FPC='metropole-de-lyon:fpc_fond_plan_communaut.fpcpointcotesol'
FPC_INFO='https://www.data.gouv.fr/datasets/points-cotes-au-sol-3d-de-la-metropole-de-lyon'
PERRACHE=(841730,6518080,842550,6518520)

def reperes(fetch=False):
    wfs=WFS(fetch)
    for k,t,info in [('pcrs',PCRS,INFO),('fpc',FPC,FPC_INFO)]:
        data=wfs.query(k+'_perrache',METRO,info,typeNames=t,bbox=bboxstr(PERRACHE),sortBy='gid',count=16000)
        if int(data['numberMatched'])!=int(data['numberReturned']):raise ValueError('Découper le secteur')
    # L'inventaire des secteurs reste lié à la campagne de contrôle, pas à l'état de la sortie.
    points={tuple(x) for x in json.loads(Path(__file__).with_name('secteurs-pcrs.json').read_bytes())}
    index=D/'index_pcrs.json'
    if len(points)>150:raise RuntimeError('Revoir la liste des points à vérifier')
    keys=['pcrs_perrache']
    for x,y in sorted(points):
        key=f'pcrs_{x}_{y}'
        data=wfs.query(key,METRO,INFO,typeNames=PCRS,bbox=bboxstr((x-100,y-100,x+500,y+500)),sortBy='gid',count=16000)
        if int(data['numberMatched'])!=int(data['numberReturned']):raise ValueError('Découper le secteur')
        keys.append(key)
    save(index,dict(source=INFO,cells=sorted(points),keys=keys))
    print(len(keys),'secteurs PCRS',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    reperes(parser.parse_args().fetch)

