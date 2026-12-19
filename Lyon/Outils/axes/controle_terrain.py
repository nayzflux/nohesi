"""Vérifie l'aire et les attributs des terrains découpés, de la Guillotière à Givors."""
from __future__ import annotations
from terrain_axes import *
import traceback


def main():
    dataset = json.loads((ROOT/'Cache/terrain/index.json').read_bytes())['tiles']
    dataset.sort(key=lambda t:sum((.5*(t['bbox'][i]+t['bbox'][i+2])-o)**2 for i,o in enumerate([843000,6519000])))
    rows=[]
    failed=[]
    start=time.monotonic()
    def report():
        dst=AX/'controle-terrain.json'
        tmp=dst.with_suffix('.partial')
        tmp.write_text(json.dumps(dict(count=len(rows),duration=round(time.monotonic()-start,3),
                                      incomplete=failed,tiles=rows),ensure_ascii=False),encoding='utf-8')
        tmp.replace(dst)
    for i,rec in enumerate(dataset,1):
        try:
            row=test_one(rec['id'])
            row['step_m']=rec['step_m']
            row['masks']=sum((AX/'masques'/(key+'.geojson')).exists() for key in owned(rec['bbox']))
            if row['area_error_m2']>.0002 or row['overlap_centers_m2']>.0005:
                failed.append([rec['id'],'écart à contrôler'])
            rows.append(row)
        except Exception as exc:
            failed.append([rec['id'],str(exc)])
            traceback.print_exc()
        if i%20==1:
            report()
    report()
    print(f'{len(rows)} dalles, {len(failed)} alertes, durée {time.monotonic()-start:.1f} s',flush=True)
    if failed:
        raise SystemExit(1)


if __name__=='__main__':
    main()

