"""Cache PCRS Arbre, Métropole de Lyon (Licence Ouverte 2.0), for tree-survey.py."""
import argparse
import json
import runpy
from xml.etree import ElementTree


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--offline', action='store_true')
    mode.add_argument('--refresh', action='store_true')
    args = parser.parse_args()
    wfs = runpy.run_path('scripts/fetch-pcrs.py')
    np = wfs['np']
    cache = wfs['CACHE']
    cache.mkdir(exist_ok=True)
    layer = 'arbrepcrs'
    catalogue = cache / 'lyon-wfs.xml'
    if catalogue.exists():
        names = {node.text for node in ElementTree.parse(catalogue).iterfind('.//{*}FeatureType/{*}Name')}
        if 'metropole-de-lyon:pub_pcrs.' + layer not in names:
            raise ValueError(f'No PCRS tree layer in {catalogue}')
    url = wfs['WFS'].format(layer=layer, fields=',reference,dateleve')
    report = dict(source=wfs['SOURCE'] + 'arbre', producer='Métropole de Lyon',
                  licence='Licence Ouverte 2.0', crs='EPSG:2154', url=url, pages=[])
    start, total, last = 0, None, -1
    xyz, dates, types, ids = [], [], [], []
    while total is None or start < total:
        page, digest = wfs['read_page'](start, args, 'pcrs-trees', url)
        if total is None:
            total = int(page['numberMatched'])
        if total != int(page['numberMatched']):
            raise ValueError('PCRS changed during paging. Retry with --refresh.')
        for feature in page['features']:
            prefix, key = feature['id'].rsplit('.', 1)
            if prefix != 'pub_pcrs.' + layer or int(key) <= last:
                raise ValueError('Wrong layer or unsorted PCRS trees. Retry with --refresh.')
            last = int(key)
            g = feature['geometry']
            if g['type'] not in ('Point', 'MultiPoint') or not g['coordinates']:
                raise ValueError(f'Unexpected tree geometry at {key}')
            for point in (g['coordinates'] if g['type'] == 'MultiPoint' else [g['coordinates']]):
                xyz.append(point if len(point) == 3 else [*point, 0])
                ids.append(last)
                dates.append(feature['properties']['dateleve'] or '')
                types.append(feature['properties']['reference'] or '')
        report['pages'].append(dict(start=start, timeStamp=page['timeStamp'], sha256=digest))
        start += len(page['features'])
        print(start, '/', total, flush=True)
    coords = np.asarray(xyz, dtype='<f8')
    if coords.shape != (len(ids), 3) or not np.isfinite(coords).all():
        raise ValueError('Invalid PCRS tree coordinates')
    report['features'] = total
    report['points'] = len(ids)
    tmp = cache / 'pcrs-trees.tmp.npz'
    np.savez_compressed(tmp, coords=coords, ids=ids, dates=dates, types=types)
    tmp.replace(cache / 'pcrs-trees.npz')
    (cache / 'pcrs-trees-report.json').write_text(json.dumps(report, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
