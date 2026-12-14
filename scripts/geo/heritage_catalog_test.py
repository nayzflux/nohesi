"""Run with python -X utf8 scripts/geo/heritage_catalog_test.py [--atlas] [--osm]."""
from collections import Counter
import gzip
import json
import sys
import unittest

import shapely as geo
from heritage_catalog import catalogue, dedicated, sources_for
from heritage_sources import CACHE, DEST, inventory, project

ATLAS='--atlas' in sys.argv
OSM='--osm' in sys.argv
for flag in ('--atlas','--osm'):
    if flag in sys.argv:
        sys.argv.remove(flag)


class Catalogue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=list(dedicated())
        cls.links,cls.aliases=sources_for(cls.rows)

    def test_sites_and_anchors(self):
        groups=Counter(row[1] for row in self.rows)
        self.assertEqual(groups,{'Monument':72,'Gare':3,'La Doua':23,'Équipement':1,'Place':3,
                                 'Jardin et vestiges':5,'Ouvrage':3,'Parc':1,'Sport':3,'Lugdunum':3})
        self.assertEqual(len(self.rows),len(self.links))
        for title,_,x,z,uid in self.rows:
            self.assertTrue(title and -5760<=x<=7200 and -5760<=z<=7680,uid)
        self.assertEqual(self.aliases['campus:10987/10464066'],'campus:cpe')
        self.assertEqual(self.aliases['campus:9989/city-1'],'campus:atrium')
        self.assertEqual(self.links['campus:halle-solaire']['owners'],[])
        self.assertIn('Chartreux Saint-Just · prépa CPE',[row[0] for row in self.rows])

    @unittest.skipUnless(OSM,'optional cached OSM extract from heritage_sources.py')
    def test_independent_osm_anchors(self):
        digest=json.loads(gzip.decompress(DEST.read_bytes()))['sha256']['lyon.osm.pbf']
        path=CACHE/f'osm2-{digest[:16]}.json.gz'
        anchors={self.links[uid]['external']:geo.Point(x,z) for _,_,x,z,uid in self.rows
                 if 'external' in self.links[uid]}
        self.assertEqual(len(anchors),31)
        with gzip.open(path,'rt',encoding='utf8') as fp:
            for line in fp:
                key,_,raw=json.loads(line)
                pt=anchors.pop('osm:'+key,None)
                if pt is None:
                    continue
                actual=project(geo.from_wkb(raw) if isinstance(raw,str) else geo.Point(*raw))
                self.assertLess(pt.distance(actual),8,key)
        self.assertFalse(anchors)

    @unittest.skipUnless(ATLAS,'requires generated heritage-match.json')
    def test_both_directions_and_priorities(self):
        result=catalogue([])
        models=result['modelSources']
        sites={row[15]:row for row in result['sites']}
        self.assertEqual(len(sites),1705)
        self.assertEqual(list(sites),[q['id'] for q in inventory()])
        self.assertEqual(len(set(row[3] for row in sites.values())),10)
        for key,source in models.items():
            self.assertTrue(source['sites'] or source.get('external'),key)
            for ref in source['sites']:
                self.assertIn(key,sites[ref][11])
        for ref,row in sites.items():
            for uid in row[11]:
                self.assertIn(ref,models[uid]['sites'])
        self.assertIn('station:saint-paul',sites['garefer:300'][11])
        self.assertIn('landmark:128',sites['garefer:300'][11])
        self.assertIn('sports:astroballe',sites['osm:way/85200814'][11])
        self.assertIn('sports:gerland',sites['osm:way/4585967'][11])
        self.assertIn('garden:voraces',sites['ac1:AC1-172014607-1907198763-1'][11])
        self.assertIn('lugdunum:museum',sites['osm:way/88526510'][11])
        self.assertNotIn('landmark:1424',sites['osm:node/2078750072'][11])
        self.assertEqual(len({p['area'] for p in result['priorities']}),10)
        for p in result['priorities']:
            row=result['sites'][p['index']]
            self.assertEqual(p['id'],row[15])
            self.assertTrue(p['reason'] and p['sources'])
            self.assertFalse(row[11])


if __name__=='__main__':
    unittest.main()
