"""Fonds plans archivés, utilisés comme deuxième avis derrière le PCRS actif."""
from __future__ import annotations
from pathlib import Path
import importlib.util
import json
import argparse
import hashlib
import shutil
import requests

ROOT=Path(__file__).resolve().parents[2]
FOLDER=ROOT/'Donnees'/'axes'/'fpc'
SOURCES={
    'fpcbordchaussee':'bords-de-chaussee-et-trottoirs-de-la-metropole-de-lyon',
    'fpcilotdirection':'ilots-directionnels-de-la-metropole-de-lyon',
    'fpcilot':'ilots-de-la-trame-urbaine-de-la-metropole-de-lyon',
    'fpcpont':'ponts-de-la-metropole-de-lyon'
}
BBOX=[817000,6493000,869000,6545000]


def run(online=False):
    spec=importlib.util.spec_from_file_location('voirie_ouverte',ROOT/'Outils'/'voirie'/'acquisition.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.PAGE=3500
    FOLDER.mkdir(parents=True,exist_ok=True)
    records=[]
    for layer,slug in SOURCES.items():
        name=layer+'.metadata.json'
        notice=ROOT/'Donnees'/'voirie'/name
        dst=FOLDER/name
        api='https://www.data.gouv.fr/api/1/datasets/'+slug+'/'
        if not dst.is_file():
            if notice.is_file():
                shutil.copyfile(notice,dst)
            elif online:
                r=requests.get(api,timeout=(8,30))
                r.raise_for_status()
                module.save(dst,r.content)
            else:
                raise FileNotFoundError(dst)
        meta=json.loads(dst.read_bytes())
        if meta['license']!='lov2' or meta['slug']!=slug:
            raise RuntimeError('Notice à vérifier')
        if shutil.disk_usage(FOLDER).free<3*2**30:
            raise RuntimeError('Espace disponible insuffisant')
        data=module.fetch(layer,BBOX,FOLDER,online)
        row=dict(layer=layer,title=meta['title'],source=api,archive=meta.get('archived'),
                 license=meta['license'],revision=meta['last_modified'],features=data['features'],
                 notice_sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),data_sha256=data['sha256'])
        records.append(row)
        print(layer,data['features'],meta['license'],meta.get('archived'),flush=True)
    module.save(FOLDER/'index.json',json.dumps(records,ensure_ascii=False,indent=2).encode())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true')
    run(parser.parse_args().fetch)

